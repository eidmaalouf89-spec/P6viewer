"""
P6 Viewer — XER File Loader
Uses PyP6XER to read .xer files and transforms the data
into our internal data model.

Handles:
- Windows-1252 encoding (French characters)
- Different PyP6XER versions (safe attribute access)
- Windows temp file paths
"""

import os
import tempfile
from datetime import datetime
from typing import Optional
from xerparser.reader import Reader
from core.data_model import (
    ProjectData, Activity, WBSNode, ActivityCode, Relationship
)


STATUS_MAP = {
    "TK_NotStart": "Not Started",
    "TK_Active":   "Active",
    "TK_Complete": "Complete",
}

TASK_TYPE_MAP = {
    "TT_Task":    "Task",
    "TT_Mile":    "Start Milestone",
    "TT_FinMile": "Finish Milestone",
    "TT_WBS":     "WBS Summary",
    "TT_LOE":     "Level of Effort",
    "TT_Rsrc":    "Resource Dependent",
}

REL_TYPE_MAP = {
    "PR_FS": "FS",
    "PR_FF": "FF",
    "PR_SS": "SS",
    "PR_SF": "SF",
}


def _safe_str(obj, attr, default=""):
    """Safely get a string attribute, handling missing attrs and None."""
    val = getattr(obj, attr, None)
    if val is None:
        return default
    return str(val).strip()


def _safe_int(obj, attr, default=None):
    """Safely get an int attribute."""
    val = getattr(obj, attr, None)
    if val is None:
        return default
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


def _safe_float(obj, attr, default=None):
    """Safely get a float attribute."""
    val = getattr(obj, attr, None)
    if val is None or val == '':
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _safe_date(obj, attr):
    """Safely get a datetime attribute."""
    val = getattr(obj, attr, None)
    if val is None:
        return None
    if isinstance(val, datetime):
        return val
    if isinstance(val, str) and val.strip():
        try:
            return datetime.strptime(val.strip(), '%Y-%m-%d %H:%M')
        except ValueError:
            return None
    return None


def _get_parent_wbs_id(wbs_obj):
    """
    Get the parent WBS ID, handling different PyP6XER versions.
    Different versions may use: parent_wbs_id, parent_id, or store it elsewhere.
    """
    # Try common attribute names
    for attr_name in ['parent_wbs_id', 'parent_id', 'parentwbs_id']:
        val = getattr(wbs_obj, attr_name, None)
        if val is not None:
            try:
                return int(val)
            except (ValueError, TypeError):
                pass

    # Try looking in the raw params if available
    if hasattr(wbs_obj, '_params'):
        params = wbs_obj._params
        if isinstance(params, dict):
            for key in ['parent_wbs_id', 'parent_id']:
                if key in params and params[key]:
                    try:
                        return int(params[key])
                    except (ValueError, TypeError):
                        pass

    # Try vars() to find anything with 'parent' in the name
    for attr_name, val in vars(wbs_obj).items():
        if 'parent' in attr_name.lower() and val is not None:
            try:
                return int(val)
            except (ValueError, TypeError):
                pass

    return None


def _read_xer_with_encoding(filepath: str) -> Reader:
    """
    Read an XER file with proper encoding.
    P6 exports are typically Windows-1252. PyP6XER reads UTF-8
    with errors='ignore', which drops accented characters.
    We convert to UTF-8 first via a temp file.
    """
    with open(filepath, 'rb') as f:
        raw = f.read()

    # Try Windows-1252 first, then latin-1, then UTF-8
    for encoding in ['windows-1252', 'latin-1', 'utf-8']:
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode('utf-8', errors='replace')

    # Write temp file in UTF-8
    # Use delete=False on Windows because Reader needs to open it
    tmp_path = None
    try:
        tmp_fd, tmp_path = tempfile.mkstemp(suffix='.xer', prefix='p6v_')
        # Close the fd first (Windows won't let two processes open same file)
        os.close(tmp_fd)
        with open(tmp_path, 'w', encoding='utf-8', newline='') as tmp:
            tmp.write(text)
        xer = Reader(tmp_path)
        return xer
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass  # Windows may still have it locked


class XERLoader:
    def __init__(self, hours_per_day: float = 8.0):
        self.hours_per_day = hours_per_day

    def load(self, filepath: str) -> ProjectData:
        # Step 1: Parse with encoding fix
        xer = _read_xer_with_encoding(filepath)

        # Step 2: Build activity code lookup tables
        code_type_names = {}
        code_value_names = {}

        for at in xer.acttypes:
            tid = _safe_str(at, 'actv_code_type_id')
            name = _safe_str(at, 'actv_code_type', tid)
            code_type_names[tid] = name

        for ac in xer.actvcodes:
            acid = _safe_int(ac, 'actv_code_id')
            if acid is not None:
                code_value_names[acid] = (
                    _safe_str(ac, 'actv_code_name', 'Unknown'),
                    _safe_str(ac, 'short_name', _safe_str(ac, 'actv_code_name', 'Unknown'))
                )

        # Step 3: Build task_id -> activity code assignments
        task_code_assignments = {}
        for ta in xer.activitycodes:
            tid = _safe_int(ta, 'task_id')
            if tid is None:
                continue
            type_id = _safe_str(ta, 'actv_code_type_id')
            type_name = code_type_names.get(type_id, "Unknown")
            acid = _safe_int(ta, 'actv_code_id')
            value_info = code_value_names.get(acid, ("Unknown", "Unknown"))
            if tid not in task_code_assignments:
                task_code_assignments[tid] = []
            task_code_assignments[tid].append(
                ActivityCode(
                    code_type_name=type_name,
                    code_value_name=value_info[0],
                    code_short_name=value_info[1],
                )
            )

        # Step 4: Process first project
        project_data = ProjectData()
        project_data.hours_per_day = self.hours_per_day
        project_data.activity_code_types = sorted(set(code_type_names.values()))

        for p6_project in xer.projects:
            project_data.project_name = _safe_str(p6_project, 'proj_short_name')
            project_data.project_short_name = project_data.project_name
            project_data.project_id = _safe_int(p6_project, 'proj_id', 0)

            project_data.data_date = _safe_date(p6_project, 'last_recalc_date')
            project_data.project_start = _safe_date(p6_project, 'plan_start_date')
            project_data.project_finish = _safe_date(p6_project, 'scd_end_date')

            project_data.baseline_name = _safe_str(p6_project, 'baseline_names_to_export')
            project_data.baseline_project_id = _safe_int(p6_project, 'sum_base_proj_id')

            # Step 5: Load WBS nodes
            for p6_wbs in p6_project.wbss:
                parent_id = _get_parent_wbs_id(p6_wbs)
                wbs = WBSNode(
                    wbs_id=_safe_int(p6_wbs, 'wbs_id', 0),
                    parent_wbs_id=parent_id,
                    wbs_short_name=_safe_str(p6_wbs, 'wbs_short_name'),
                    wbs_name=_safe_str(p6_wbs, 'wbs_name'),
                    seq_num=_safe_str(p6_wbs, 'seq_num', '0'),
                )
                project_data.wbs_nodes.append(wbs)
                project_data.wbs_by_id[wbs.wbs_id] = wbs

            # Step 6: Load activities
            for p6_task in p6_project.activities:
                act = self._convert_activity(p6_task, task_code_assignments)
                project_data.activities.append(act)
                project_data.activity_by_id[act.task_id] = act
                project_data.activity_by_code[act.task_code] = act

                wbs_node = project_data.wbs_by_id.get(act.wbs_id)
                if wbs_node:
                    wbs_node.activities.append(act)

            self._build_wbs_tree(project_data)
            self._compute_wbs_summaries(project_data)
            self._link_relationships(project_data)
            self._assign_row_numbers(project_data)

            break  # first project only

        return project_data

    def _convert_activity(self, p6_task, code_assignments):
        hpd = self.hours_per_day

        raw_type = _safe_str(p6_task, 'task_type', 'TT_Task')
        task_type = TASK_TYPE_MAP.get(raw_type, "Task")
        is_milestone = raw_type in ('TT_Mile', 'TT_FinMile')

        raw_status = _safe_str(p6_task, 'status_code', 'TK_NotStart')
        status = STATUS_MAP.get(raw_status, "Not Started")

        target_dur = _safe_float(p6_task, 'target_drtn_hr_cnt', 0) or 0
        remain_dur = _safe_float(p6_task, 'remain_drtn_hr_cnt', 0) or 0
        original_duration = round(target_dur / hpd, 1) if hpd else 0
        remaining_duration = round(remain_dur / hpd, 1) if hpd else 0
        actual_duration = round(original_duration - remaining_duration, 1)
        at_complete = round(actual_duration + remaining_duration, 1)

        total_float_hr = _safe_float(p6_task, 'total_float_hr_cnt')
        free_float_hr = _safe_float(p6_task, 'free_float_hr_cnt')
        total_float = round(total_float_hr / hpd, 1) if total_float_hr is not None and hpd else None
        free_float = round(free_float_hr / hpd, 1) if free_float_hr is not None and hpd else None

        is_critical = (total_float is not None and total_float <= 0)

        phys_pct = _safe_float(p6_task, 'phys_complete_pct', 0) or 0
        dur_pct = 0.0
        if original_duration > 0:
            dur_pct = round((actual_duration / original_duration) * 100, 1)
        if status == "Complete":
            dur_pct = 100.0

        # Use property-based dates if available, fall back to direct attrs
        start_date = getattr(p6_task, 'start_date', None)
        finish_date = getattr(p6_task, 'end_date', None)

        task_id = _safe_int(p6_task, 'task_id', 0)

        act = Activity(
            task_id=task_id,
            task_code=_safe_str(p6_task, 'task_code'),
            task_name=_safe_str(p6_task, 'task_name'),
            wbs_id=_safe_int(p6_task, 'wbs_id', 0),
            task_type=task_type,
            status=status,
            is_milestone=is_milestone,
            is_critical=is_critical,
            original_duration=original_duration,
            actual_duration=actual_duration,
            remaining_duration=remaining_duration,
            at_complete_duration=at_complete,
            total_float=total_float,
            free_float=free_float,
            physical_pct=phys_pct,
            duration_pct=dur_pct,
            start_date=start_date,
            finish_date=finish_date,
            early_start=_safe_date(p6_task, 'early_start_date'),
            early_finish=_safe_date(p6_task, 'early_end_date'),
            late_start=_safe_date(p6_task, 'late_start_date'),
            late_finish=_safe_date(p6_task, 'late_end_date'),
            actual_start=_safe_date(p6_task, 'act_start_date'),
            actual_finish=_safe_date(p6_task, 'act_end_date'),
            target_start=_safe_date(p6_task, 'target_start_date'),
            target_finish=_safe_date(p6_task, 'target_end_date'),
            constraint_type=_safe_str(p6_task, 'cstr_type'),
            constraint_date=_safe_date(p6_task, 'cstr_date'),
        )

        act.activity_codes = code_assignments.get(task_id, [])

        # Predecessors
        preds = getattr(p6_task, 'predecessors', None)
        if preds:
            for pred in preds:
                rel = Relationship(
                    task_id=_safe_int(pred, 'pred_task_id', 0),
                    rel_type=REL_TYPE_MAP.get(
                        _safe_str(pred, 'pred_type', 'PR_FS'), 'FS'
                    ),
                    lag_days=round(
                        (_safe_float(pred, 'lag_hr_cnt', 0) or 0) / self.hours_per_day, 1
                    ),
                )
                act.predecessors.append(rel)

        return act

    def _build_wbs_tree(self, project):
        all_ids = set(project.wbs_by_id.keys())

        for wbs in project.wbs_nodes:
            if wbs.parent_wbs_id and wbs.parent_wbs_id in all_ids:
                parent = project.wbs_by_id[wbs.parent_wbs_id]
                parent.children.append(wbs)
            else:
                if project.wbs_root is None:
                    project.wbs_root = wbs

        if project.wbs_root:
            self._set_wbs_levels(project.wbs_root, 0)

        for wbs in project.wbs_nodes:
            wbs.children.sort(key=lambda w: (
                int(w.seq_num) if str(w.seq_num).isdigit() else 9999,
                w.wbs_name
            ))

    def _set_wbs_levels(self, node, level):
        node.level = level
        for child in node.children:
            self._set_wbs_levels(child, level + 1)

    def _compute_wbs_summaries(self, project):
        if project.wbs_root:
            self._compute_wbs_node(project.wbs_root)

    def _compute_wbs_node(self, node):
        all_activities = list(node.activities)
        for child in node.children:
            self._compute_wbs_node(child)
            all_activities.extend(self._get_all_activities(child))
        node.total_activities = len(all_activities)
        starts = [a.start_date for a in all_activities if a.start_date]
        finishes = [a.finish_date for a in all_activities if a.finish_date]
        if starts:
            node.start_date = min(starts)
        if finishes:
            node.finish_date = max(finishes)
        if node.start_date and node.finish_date:
            node.duration_days = round((node.finish_date - node.start_date).days, 0)

    def _get_all_activities(self, node):
        result = list(node.activities)
        for child in node.children:
            result.extend(self._get_all_activities(child))
        return result

    def _link_relationships(self, project):
        for act in project.activities:
            for pred_rel in act.predecessors:
                pred_act = project.activity_by_id.get(pred_rel.task_id)
                if pred_act:
                    pred_rel.task_code = pred_act.task_code
                    pred_rel.task_name = pred_act.task_name
                    succ_rel = Relationship(
                        task_id=act.task_id,
                        task_code=act.task_code,
                        task_name=act.task_name,
                        rel_type=pred_rel.rel_type,
                        lag_days=pred_rel.lag_days,
                    )
                    pred_act.successors.append(succ_rel)

    def _assign_row_numbers(self, project):
        if not project.wbs_root:
            for i, act in enumerate(project.activities, 1):
                act.row_number = i
            return
        self._row_counter = 1
        self._walk_tree_for_rows(project.wbs_root)

    def _walk_tree_for_rows(self, node):
        for act in sorted(node.activities, key=lambda a: a.task_code):
            act.row_number = self._row_counter
            self._row_counter += 1
        for child in node.children:
            self._walk_tree_for_rows(child)