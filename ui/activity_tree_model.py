"""
P6 Viewer — Activity Tree Model
QAbstractItemModel for the unified WBS/Activity tree-table.

WBS nodes have background colors by level matching P6:
  Level 0 (Project root): Dark blue bg, white text, 12pt bold
  Level 1: Teal/green bg, white text, 11pt bold
  Level 2: Orange/yellow bg, dark text, 10pt bold
  Level 3: Light blue bg, dark text, 9pt bold
  Level 4: Pink bg, dark text, 9pt bold
  Level 5+: Light grey bg, dark text, 8pt
  Activities: White bg, normal text
"""

from PySide6.QtCore import Qt, QAbstractItemModel, QModelIndex
from PySide6.QtGui import QFont, QColor, QBrush
from core.data_model import ProjectData, Activity, WBSNode, ActivityCode
from ui.theme import P6Colors, P6Fonts
from datetime import datetime
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════
#  WBS LEVEL COLORS (matching P6 Group & Sort dialog)
# ═══════════════════════════════════════════════════════════════════════════

WBS_LEVEL_STYLES = {
    # level: (bg_color, text_color, font_size, bold)
    0: ("#003399",  "#ffffff", 12, True),    # Dark blue — Project root
    1: ("#009999",  "#ffffff", 11, True),    # Teal green — Level 1
    2: ("#ff9900",  "#000000", 10, True),    # Orange — Level 2
    3: ("#66ccff",  "#000000",  9, True),    # Light blue — Level 3
    4: ("#ff99cc",  "#000000",  9, True),    # Pink — Level 4
    5: ("#dddddd",  "#000000",  8, True),    # Light grey — Level 5
    6: ("#eeeeee",  "#333333",  8, False),   # Very light grey — Level 6+
}

def _get_wbs_style(level: int):
    """Get the (bg, text, font_size, bold) for a WBS level."""
    if level in WBS_LEVEL_STYLES:
        return WBS_LEVEL_STYLES[level]
    return WBS_LEVEL_STYLES[6]  # Default for deep levels


# ═══════════════════════════════════════════════════════════════════════════
#  TREE NODE WRAPPER
# ═══════════════════════════════════════════════════════════════════════════

class TreeNode:
    def __init__(self, data, parent=None):
        self._data = data
        self._parent = parent
        self._children = []
        self._row = 0

    @property
    def is_wbs(self): return isinstance(self._data, WBSNode)
    @property
    def is_activity(self): return isinstance(self._data, Activity)
    @property
    def wbs(self): return self._data if self.is_wbs else None
    @property
    def activity(self): return self._data if self.is_activity else None

    def child_count(self): return len(self._children)
    def child(self, row):
        return self._children[row] if 0 <= row < len(self._children) else None
    def parent(self): return self._parent
    def row(self): return self._row

    def add_child(self, node):
        node._row = len(self._children)
        node._parent = self
        self._children.append(node)


# ═══════════════════════════════════════════════════════════════════════════
#  COLUMN DEFINITIONS
# ═══════════════════════════════════════════════════════════════════════════

class ColumnDef:
    def __init__(self, key, header, width=100,
                 alignment=Qt.AlignmentFlag.AlignLeft, category="General"):
        self.key = key
        self.header = header
        self.width = width
        self.alignment = alignment
        self.category = category


DEFAULT_COLUMNS = [
    ColumnDef("row_number",        "#",              45,  Qt.AlignmentFlag.AlignRight,  "General"),
    ColumnDef("task_code",         "Activity ID",    90,  Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("task_name",         "Activity Name",  300, Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("original_duration", "Duration",       65,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("start_date",        "Start",          90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("finish_date",       "Finish",         90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
]

ALL_COLUMNS = [
    ColumnDef("row_number",         "#",                 45,  Qt.AlignmentFlag.AlignRight,  "General"),
    ColumnDef("task_code",          "Activity ID",       90,  Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("task_name",          "Activity Name",     300, Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("task_type",          "Activity Type",     110, Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("status",             "Status",            90,  Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("start_date",         "Start",             90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("finish_date",        "Finish",            90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("early_start",        "Early Start",       90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("early_finish",       "Early Finish",      90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("late_start",         "Late Start",        90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("late_finish",        "Late Finish",       90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("actual_start",       "Actual Start",      90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("actual_finish",      "Actual Finish",     90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("target_start",       "Planned Start",     90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("target_finish",      "Planned Finish",    90,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("original_duration",  "Duration",          65,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("actual_duration",    "Actual Duration",   65,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("remaining_duration", "Remaining Duration",65,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("at_complete_duration","At Compl. Duration",65,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("total_float",        "Total Float",       75,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("free_float",         "Free Float",        75,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("physical_pct",       "Physical %",        70,  Qt.AlignmentFlag.AlignRight,  "Percent Completes"),
    ColumnDef("duration_pct",       "Duration %",        70,  Qt.AlignmentFlag.AlignRight,  "Percent Completes"),
    ColumnDef("bl_start",           "BL Start",          90,  Qt.AlignmentFlag.AlignCenter, "Baseline"),
    ColumnDef("bl_finish",          "BL Finish",         90,  Qt.AlignmentFlag.AlignCenter, "Baseline"),
    ColumnDef("bl_duration",        "BL Duration",       65,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
    ColumnDef("start_variance",     "Start Variance",    80,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
    ColumnDef("finish_variance",    "Finish Variance",   80,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
    ColumnDef("duration_variance",  "Duration Variance", 80,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
]

def get_column_def(key):
    for col in ALL_COLUMNS:
        if col.key == key:
            return col
    return None


DATE_FORMAT = "%d/%m/%y"

def format_date(dt):
    if dt is None:
        return ""
    return dt.strftime(DATE_FORMAT)

def format_date_with_a(dt, is_actual=False):
    """Format date with 'A' suffix for actual dates (like P6)."""
    if dt is None:
        return ""
    base = dt.strftime(DATE_FORMAT)
    if is_actual:
        return f"{base} A"
    return base


# ═══════════════════════════════════════════════════════════════════════════
#  ACTIVITY TREE MODEL
# ═══════════════════════════════════════════════════════════════════════════

class ActivityTreeModel(QAbstractItemModel):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._root_node = TreeNode(None)
        self._columns = list(DEFAULT_COLUMNS)
        self._project = None

        # Cache fonts and brushes for WBS levels
        self._wbs_fonts = {}
        self._wbs_bg_brushes = {}
        self._wbs_fg_brushes = {}
        for level, (bg, fg, size, bold) in WBS_LEVEL_STYLES.items():
            font = QFont(P6Fonts.FAMILY, size)
            font.setBold(bold)
            self._wbs_fonts[level] = font
            self._wbs_bg_brushes[level] = QBrush(QColor(bg))
            self._wbs_fg_brushes[level] = QBrush(QColor(fg))

        # Activity fonts/colors
        self._font_normal = QFont(P6Fonts.FAMILY, P6Fonts.SIZE_TABLE)
        self._color_critical = QBrush(QColor(P6Colors.ACCENT_RED))
        self._color_complete = QBrush(QColor("#666666"))
        self._color_normal = QBrush(QColor(P6Colors.TABLE_TEXT))

    def set_project(self, project):
        self.beginResetModel()
        self._project = project
        self._root_node = TreeNode(None)
        if project.wbs_root:
            self._build_tree(project.wbs_root, self._root_node)
        else:
            for act in project.activities:
                self._root_node.add_child(TreeNode(act))
        self.endResetModel()

    def _build_tree(self, wbs_node, parent_tree_node):
        wbs_tree_node = TreeNode(wbs_node)
        parent_tree_node.add_child(wbs_tree_node)

        # Add activities sorted by task_code
        sorted_acts = sorted(wbs_node.activities, key=lambda a: a.task_code)
        for act in sorted_acts:
            wbs_tree_node.add_child(TreeNode(act))

        # Recurse children (already sorted by seq_num in loader)
        for child_wbs in wbs_node.children:
            self._build_tree(child_wbs, wbs_tree_node)

    def set_columns(self, column_keys):
        self.beginResetModel()
        self._columns = []
        for key in column_keys:
            col_def = get_column_def(key)
            if col_def:
                self._columns.append(col_def)
        self.endResetModel()

    def get_columns(self):
        return list(self._columns)

    # ── Qt Model Interface ────────────────────────────────────────────────

    def index(self, row, column, parent=QModelIndex()):
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        parent_node = self._node_from_index(parent)
        child_node = parent_node.child(row)
        if child_node:
            return self.createIndex(row, column, child_node)
        return QModelIndex()

    def parent(self, index):
        if not index.isValid():
            return QModelIndex()
        child_node = index.internalPointer()
        parent_node = child_node.parent()
        if parent_node is None or parent_node is self._root_node:
            return QModelIndex()
        return self.createIndex(parent_node.row(), 0, parent_node)

    def rowCount(self, parent=QModelIndex()):
        return self._node_from_index(parent).child_count()

    def columnCount(self, parent=QModelIndex()):
        return len(self._columns)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if 0 <= section < len(self._columns):
                return self._columns[section].header
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        node = index.internalPointer()
        col = self._columns[index.column()]

        if role == Qt.ItemDataRole.DisplayRole:
            return self._get_display_value(node, col)

        elif role == Qt.ItemDataRole.FontRole:
            if node.is_wbs:
                level = node.wbs.level
                if level in self._wbs_fonts:
                    return self._wbs_fonts[level]
                return self._wbs_fonts[6]
            return self._font_normal

        elif role == Qt.ItemDataRole.ForegroundRole:
            if node.is_wbs:
                level = node.wbs.level
                if level in self._wbs_fg_brushes:
                    return self._wbs_fg_brushes[level]
                return self._wbs_fg_brushes[6]
            return self._get_activity_foreground(node.activity)

        elif role == Qt.ItemDataRole.BackgroundRole:
            if node.is_wbs:
                level = node.wbs.level
                if level in self._wbs_bg_brushes:
                    return self._wbs_bg_brushes[level]
                return self._wbs_bg_brushes[6]
            return None

        elif role == Qt.ItemDataRole.TextAlignmentRole:
            return col.alignment

        return None

    # ── Data Extraction ───────────────────────────────────────────────────

    def _get_display_value(self, node, col):
        key = col.key
        if node.is_wbs:
            return self._get_wbs_value(node.wbs, key)
        else:
            return self._get_activity_value(node.activity, key)

    def _get_wbs_value(self, wbs, key):
        if key == "task_name":
            return wbs.wbs_name
        elif key == "task_code":
            return wbs.wbs_short_name
        elif key == "row_number":
            return str(wbs.seq_num)
        elif key == "original_duration":
            return str(int(wbs.duration_days)) if wbs.duration_days else ""
        elif key == "start_date":
            if wbs.start_date:
                # Add 'A' suffix if date is in the past (actual)
                return format_date_with_a(wbs.start_date, True)
            return ""
        elif key == "finish_date":
            if wbs.finish_date:
                return format_date_with_a(wbs.finish_date, True)
            return ""
        elif key == "status":
            return ""
        elif key == "task_type":
            return "WBS"
        return ""

    def _get_activity_value(self, act, key):
        if key == "row_number":
            return str(act.row_number)
        elif key == "task_code":
            return act.task_code
        elif key == "task_name":
            return act.task_name
        elif key == "task_type":
            return act.task_type
        elif key == "status":
            return act.status
        elif key == "original_duration":
            return str(int(act.original_duration)) if act.original_duration else "0"
        elif key == "actual_duration":
            return str(round(act.actual_duration, 1))
        elif key == "remaining_duration":
            return str(round(act.remaining_duration, 1))
        elif key == "at_complete_duration":
            return str(round(act.at_complete_duration, 1))
        elif key == "total_float":
            return str(round(act.total_float, 1)) if act.total_float is not None else ""
        elif key == "free_float":
            return str(round(act.free_float, 1)) if act.free_float is not None else ""
        elif key == "physical_pct":
            return f"{act.physical_pct:.0f}%"
        elif key == "duration_pct":
            return f"{act.duration_pct:.0f}%"
        elif key in ("start_date", "finish_date"):
            val = getattr(act, key, None)
            # Show 'A' suffix for actual dates
            is_actual = False
            if key == "start_date" and act.actual_start:
                is_actual = True
            elif key == "finish_date" and act.actual_finish:
                is_actual = True
            return format_date_with_a(val, is_actual)
        elif key in ("early_start", "early_finish", "late_start", "late_finish",
                      "actual_start", "actual_finish", "target_start", "target_finish",
                      "bl_start", "bl_finish"):
            val = getattr(act, key, None)
            return format_date(val)
        elif key in ("start_variance", "finish_variance", "duration_variance"):
            val = getattr(act, key, None)
            if val is not None:
                return f"{val:+.0f}d"
            return ""
        elif key == "bl_duration":
            val = getattr(act, key, None)
            return str(round(val, 1)) if val is not None else ""
        elif key.startswith("code:"):
            code_type = key[5:]
            for ac in act.activity_codes:
                if ac.code_type_name == code_type:
                    return ac.code_value_name
            return ""
        return ""

    def _get_activity_foreground(self, act):
        if act.is_critical:
            return self._color_critical
        elif act.status == "Complete":
            return self._color_complete
        return self._color_normal

    # ── Helpers ───────────────────────────────────────────────────────────

    def _node_from_index(self, index):
        if index.isValid():
            return index.internalPointer()
        return self._root_node

    def get_node_at(self, index):
        if index.isValid():
            return index.internalPointer()
        return None

    def get_activity_at(self, index):
        node = self.get_node_at(index)
        if node and node.is_activity:
            return node.activity
        return None

    def get_wbs_at(self, index):
        node = self.get_node_at(index)
        if node and node.is_wbs:
            return node.wbs
        return None

    def add_activity_code_column(self, code_type_name):
        key = f"code:{code_type_name}"
        for col in self._columns:
            if col.key == key:
                return
        new_col = ColumnDef(key=key, header=code_type_name, width=120,
                            alignment=Qt.AlignmentFlag.AlignLeft, category="Activity Codes")
        self.beginResetModel()
        self._columns.append(new_col)
        self.endResetModel()
