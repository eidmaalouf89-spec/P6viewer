"""
P6 Viewer — Activity Tree Model
QAbstractItemModel for the unified WBS/Activity tree-table.

WBS level colors reverse-engineered from Oracle Primavera P6 Professional:
  Level 0 (Project root): Dark navy blue bg (#000080), white text, 12pt Arial Bold
  Level 1 (top WBS):      Cyan/turquoise (#00cccc), black text, 11pt Arial Bold
  Level 2:                 Lighter cyan (#66cccc), black text, 10pt Arial Bold (custom may vary)
  Level 3:                 Orange/amber (#ffaa00), black text, 9pt Arial Bold
  Level 4:                 White — no band, black text, 9pt Arial
  Level 5:                 Light blue (#99ccff), black text, 8pt Arial Bold
  Level 6:                 Medium blue (#3399ff), black text, 8pt Arial
  Level 7+:                Pink/magenta (#ff99cc), black text, 8pt Arial Bold

P6's default Group and Sort uses Arial font with decreasing sizes per level.
Activities (leaf rows) have white background with normal text.
"""

from PySide6.QtCore import Qt, QAbstractItemModel, QModelIndex
from PySide6.QtGui import QFont, QColor, QBrush, QPen, QPainter
from PySide6.QtWidgets import QStyledItemDelegate, QStyle, QStyleOptionViewItem
from core.data_model import ProjectData, Activity, WBSNode, ActivityCode
from ui.theme import P6Colors, P6Fonts
from datetime import datetime
from typing import Optional

# GroupSortConfig import is deferred to avoid a circular import at startup.
# The type is only needed at runtime inside set_config().
_GroupSortConfig = None

def _get_config_type():
    global _GroupSortConfig
    if _GroupSortConfig is None:
        from core.group_sort_config import GroupSortConfig
        _GroupSortConfig = GroupSortConfig
    return _GroupSortConfig


# ═══════════════════════════════════════════════════════════════════════════
#  P6 WBS LEVEL COLORS — reverse-engineered from P6 Professional
# ═══════════════════════════════════════════════════════════════════════════

# Format: (bg_hex, text_hex, font_size_pt, is_bold)
# These match P6's default "Group and Sort" Font & Color settings

WBS_LEVEL_STYLES = {
    #       bg          text        size  bold
    0:  ("#000080", "#ffffff",  12, True),   # Navy blue — Project root
    1:  ("#00cccc", "#000000",  11, True),   # Cyan/turquoise — top WBS children
    2:  ("#66cccc", "#000000",  10, True),   # Lighter cyan
    3:  ("#ffaa00", "#000000",   9, True),   # Orange/amber
    4:  ("#ffffff", "#000000",   9, False),  # White — no visible band
    5:  ("#99ccff", "#000000",   8, True),   # Light blue
    6:  ("#3399ff", "#000000",   8, False),  # Medium blue
    7:  ("#ff99cc", "#000000",   8, True),   # Pink/magenta
}

# For levels deeper than 7, cycle through the last few
_DEEP_STYLE = ("#e8e8e8", "#000000", 8, False)  # Light grey fallback


def _get_wbs_style(level: int):
    """Get the (bg, text, size, bold) for a WBS level."""
    return WBS_LEVEL_STYLES.get(level, _DEEP_STYLE)


# ═══════════════════════════════════════════════════════════════════════════
#  TREE NODE WRAPPER
# ═══════════════════════════════════════════════════════════════════════════

class TreeNode:
    """Wraps a WBSNode or Activity for the tree model."""

    __slots__ = ('_data', '_parent', '_children', '_row')

    def __init__(self, data, parent=None):
        self._data = data
        self._parent = parent
        self._children = []
        self._row = 0

    @property
    def is_wbs(self):
        return isinstance(self._data, WBSNode)

    @property
    def is_activity(self):
        return isinstance(self._data, Activity)

    @property
    def wbs(self):
        return self._data if self.is_wbs else None

    @property
    def activity(self):
        return self._data if self.is_activity else None

    def child_count(self):
        return len(self._children)

    def child(self, row):
        return self._children[row] if 0 <= row < len(self._children) else None

    def parent(self):
        return self._parent

    def row(self):
        return self._row

    def add_child(self, node):
        node._row = len(self._children)
        node._parent = self
        self._children.append(node)


# ═══════════════════════════════════════════════════════════════════════════
#  COLUMN DEFINITIONS
# ═══════════════════════════════════════════════════════════════════════════

class ColumnDef:
    """Definition of one column in the table."""

    def __init__(self, key, header, width=100,
                 alignment=Qt.AlignmentFlag.AlignLeft, category="General"):
        self.key = key
        self.header = header
        self.width = width
        self.alignment = alignment
        self.category = category


# Default columns matching P6: #, Activity ID, Tache (Activity Name), Durées, Début, Fin
DEFAULT_COLUMNS = [
    ColumnDef("row_number",        "#",              45,  Qt.AlignmentFlag.AlignRight,  "General"),
    ColumnDef("task_code",         "Activity ID",    90,  Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("task_name",         "Activity Name",  300, Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("original_duration", "Duration",       65,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("start_date",        "Start",          95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("finish_date",       "Finish",         95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
]

# Full list of available columns (for column chooser)
ALL_COLUMNS = [
    ColumnDef("row_number",         "#",                 45,  Qt.AlignmentFlag.AlignRight,  "General"),
    ColumnDef("task_code",          "Activity ID",       90,  Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("task_name",          "Activity Name",     300, Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("task_type",          "Activity Type",     110, Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("status",             "Status",            90,  Qt.AlignmentFlag.AlignLeft,   "General"),
    ColumnDef("start_date",         "Start",             95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("finish_date",        "Finish",            95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("early_start",        "Early Start",       95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("early_finish",       "Early Finish",      95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("late_start",         "Late Start",        95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("late_finish",        "Late Finish",       95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("actual_start",       "Actual Start",      95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("actual_finish",      "Actual Finish",     95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("target_start",       "Planned Start",     95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("target_finish",      "Planned Finish",    95,  Qt.AlignmentFlag.AlignCenter, "Dates"),
    ColumnDef("original_duration",  "Duration",          65,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("actual_duration",    "Actual Duration",   80,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("remaining_duration", "Remaining Duration",80,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("at_complete_duration","At Compl. Duration",80,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("total_float",        "Total Float",       75,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("free_float",         "Free Float",        75,  Qt.AlignmentFlag.AlignRight,  "Durations"),
    ColumnDef("physical_pct",       "Physical %",        70,  Qt.AlignmentFlag.AlignRight,  "Percent Completes"),
    ColumnDef("duration_pct",       "Duration %",        70,  Qt.AlignmentFlag.AlignRight,  "Percent Completes"),
    ColumnDef("bl_start",           "BL Start",          95,  Qt.AlignmentFlag.AlignCenter, "Baseline"),
    ColumnDef("bl_finish",          "BL Finish",         95,  Qt.AlignmentFlag.AlignCenter, "Baseline"),
    ColumnDef("bl_duration",        "BL Duration",       65,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
    ColumnDef("start_variance",     "Start Variance",    80,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
    ColumnDef("finish_variance",    "Finish Variance",   80,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
    ColumnDef("duration_variance",  "Duration Variance", 80,  Qt.AlignmentFlag.AlignRight,  "Baseline"),
]


def get_column_def(key):
    """Find a column definition by key."""
    for col in ALL_COLUMNS:
        if col.key == key:
            return col
    return None


# ═══════════════════════════════════════════════════════════════════════════
#  DATE FORMATTING — matches P6's French format
# ═══════════════════════════════════════════════════════════════════════════

DATE_FORMAT = "%d/%m/%y"


def format_date(dt):
    """Format datetime for display."""
    if dt is None:
        return ""
    return dt.strftime(DATE_FORMAT)


def format_date_with_actual(dt, has_actual=False):
    """
    Format date with 'A' suffix ONLY for actual dates.
    P6 shows '23/01/26 A' when the date is an actual (not planned/remaining).
    """
    if dt is None:
        return ""
    base = dt.strftime(DATE_FORMAT)
    if has_actual:
        return f"{base} A"
    return base


# ═══════════════════════════════════════════════════════════════════════════
#  WBS COLOR DELEGATE
#  Qt's QSS engine overrides BackgroundRole when QTreeView::item is styled.
#  This delegate bypasses QSS for WBS band rows by drawing them entirely
#  itself — background, text, grid line — without calling super().paint().
#  Activity (leaf) rows are left to the default QStyledItemDelegate.
# ═══════════════════════════════════════════════════════════════════════════

class WBSColorDelegate(QStyledItemDelegate):
    """
    Paints WBS band rows with the colors supplied by the model's BackgroundRole.

    For WBS rows:  draws background + text + grid line ourselves (no QSS).
    For activity rows: delegates to QStyledItemDelegate (QSS-driven).
    """

    # Matches P6Colors.TREE_SELECTED — semi-transparent so band colour shows
    _SEL_COLOR = QColor("#b8cfe5")
    _SEL_ALPHA = 150
    _HOVER_ALPHA = 18           # very light darkening on hover
    _GRID_COLOR = QColor("#d0d8e0")   # P6Colors.TABLE_GRID_LINE

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        bg_brush = index.data(Qt.ItemDataRole.BackgroundRole)

        if bg_brush is None:
            # ── Activity row — standard QSS-driven painting ──
            super().paint(painter, option, index)
            return

        # ── WBS band row — draw entirely ourselves ──
        painter.save()

        rect = option.rect

        # 1. Background fill
        painter.fillRect(rect, bg_brush)

        # 2. Selection / hover overlay
        if option.state & QStyle.StateFlag.State_Selected:
            sel = QColor(self._SEL_COLOR)
            sel.setAlpha(self._SEL_ALPHA)
            painter.fillRect(rect, QBrush(sel))
        elif option.state & QStyle.StateFlag.State_MouseOver:
            hover = QColor("#000000")
            hover.setAlpha(self._HOVER_ALPHA)
            painter.fillRect(rect, QBrush(hover))

        # 3. Text
        fg_brush = index.data(Qt.ItemDataRole.ForegroundRole)
        fg_color = fg_brush.color() if fg_brush else QColor("#000000")

        font = index.data(Qt.ItemDataRole.FontRole)
        if font:
            painter.setFont(font)

        painter.setPen(QPen(fg_color))

        text = index.data(Qt.ItemDataRole.DisplayRole)
        if text:
            raw_align = index.data(Qt.ItemDataRole.TextAlignmentRole)
            if raw_align is None:
                align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            else:
                align = Qt.AlignmentFlag(int(raw_align))
            painter.drawText(rect.adjusted(4, 0, -4, 0), align, str(text))

        # 4. Bottom grid line — mirrors QTreeView::item border-bottom in QSS
        painter.setPen(QPen(self._GRID_COLOR, 1))
        painter.drawLine(rect.left(), rect.bottom(), rect.right(), rect.bottom())

        painter.restore()


# ═══════════════════════════════════════════════════════════════════════════
#  ACTIVITY TREE MODEL
# ═══════════════════════════════════════════════════════════════════════════

class ActivityTreeModel(QAbstractItemModel):
    """
    Qt model for the unified WBS/Activity tree-table.
    WBS nodes show as colored band rows (expand/collapse).
    Activities show as white leaf rows underneath.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._root_node = TreeNode(None)
        self._columns = list(DEFAULT_COLUMNS)
        self._project = None
        self._group_sort_config = None   # set via set_config(); None = use WBS_LEVEL_STYLES

        # Pre-build font and brush caches for each WBS level
        self._wbs_fonts = {}
        self._wbs_bg = {}
        self._wbs_fg = {}

        self._rebuild_style_caches()

        # Activity styling
        self._font_activity = QFont("Arial", 8)
        self._brush_text_normal = QBrush(QColor("#000000"))
        self._brush_text_critical = QBrush(QColor("#cc0000"))
        self._brush_text_complete = QBrush(QColor("#808080"))

    # ── Style Cache ───────────────────────────────────────────────────────

    def _rebuild_style_caches(self):
        """
        Rebuild _wbs_fonts / _wbs_bg / _wbs_fg from the active config.
        If no config is set, fall back to the hardcoded WBS_LEVEL_STYLES.
        """
        self._wbs_fonts = {}
        self._wbs_bg    = {}
        self._wbs_fg    = {}

        if self._group_sort_config and self._group_sort_config.group_levels:
            # Build from GroupSortConfig — one entry per level_index
            for gl in self._group_sort_config.group_levels:
                idx = gl.level_index
                font = QFont(gl.font_family, gl.font_size)
                font.setBold(gl.font_bold)
                self._wbs_fonts[idx] = font
                self._wbs_bg[idx]    = QBrush(QColor(gl.bg_color))
                self._wbs_fg[idx]    = QBrush(QColor(gl.text_color))
        else:
            # Factory default
            for level, (bg_hex, fg_hex, size, bold) in WBS_LEVEL_STYLES.items():
                font = QFont("Arial", size)
                font.setBold(bold)
                self._wbs_fonts[level] = font
                self._wbs_bg[level]    = QBrush(QColor(bg_hex))
                self._wbs_fg[level]    = QBrush(QColor(fg_hex))

        # Deep level fallback (level 8+)
        deep_font = QFont("Arial", _DEEP_STYLE[2])
        deep_font.setBold(_DEEP_STYLE[3])
        self._deep_font = deep_font
        self._deep_bg   = QBrush(QColor(_DEEP_STYLE[0]))
        self._deep_fg   = QBrush(QColor(_DEEP_STYLE[1]))

    # ── Group & Sort Configuration ────────────────────────────────────────

    def set_config(self, config):
        """
        Apply a new Group & Sort configuration.
        Rebuilds font/color caches and re-sorts activities within each WBS bucket.
        Triggers a full model reset so the view refreshes atomically.

        Args:
            config: GroupSortConfig instance from core.group_sort_config
        """
        self._group_sort_config = config
        self._rebuild_style_caches()

        # Rebuild the tree with new sort order (if project already loaded)
        if self._project is not None:
            self.beginResetModel()
            self._root_node = TreeNode(None)
            if self._project.wbs_root:
                self._build_tree(self._project.wbs_root, self._root_node)
            else:
                for act in self._project.activities:
                    self._root_node.add_child(TreeNode(act))
            self.endResetModel()
        else:
            # No project yet — just refresh the style caches (colours may appear
            # in the empty tree header, etc.)
            self.beginResetModel()
            self.endResetModel()

    # ── Data Loading ──────────────────────────────────────────────────────

    def set_project(self, project):
        """Load a project into the model. Respects the current GroupSortConfig."""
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
        """
        Recursively build the tree from WBS structure.
        Rule: group first, then sort — never sort the flat list then group.
        Activity sort order is driven by the current GroupSortConfig.sort_fields.
        """
        wbs_tree_node = TreeNode(wbs_node)
        parent_tree_node.add_child(wbs_tree_node)

        # Sort activities within this WBS bucket
        activities = list(wbs_node.activities)
        sort_fields = (
            self._group_sort_config.sort_fields
            if self._group_sort_config and self._group_sort_config.sort_fields
            else None
        )

        if sort_fields:
            # Apply sort fields in reverse order so the first field dominates
            # (Python sort is stable, so reversing gives correct multi-key sort)
            for sf in reversed(sort_fields):
                reverse = sf.direction.lower() == "desc"
                # Missing/None values always sort last (regardless of asc/desc)
                _NONE_HIGH = "\xff\xff\xff" if not reverse else ""
                _NONE_LOW  = "" if not reverse else "\xff\xff\xff"

                def _key(a, fname=sf.field_name, rev=reverse, nh=_NONE_HIGH):
                    val = getattr(a, fname, None)
                    if val is None:
                        return nh          # sort nulls last
                    if isinstance(val, (int, float)):
                        return val
                    return str(val)

                activities.sort(key=_key, reverse=reverse)
        else:
            # Default: task_code ascending (stable, deterministic)
            activities.sort(key=lambda a: a.task_code)

        for act in activities:
            wbs_tree_node.add_child(TreeNode(act))

        # Child WBS nodes (already sorted by seq_num in loader)
        for child_wbs in wbs_node.children:
            self._build_tree(child_wbs, wbs_tree_node)

    # ── Column Management ─────────────────────────────────────────────────

    def set_columns(self, column_keys):
        self.beginResetModel()
        self._columns = [c for k in column_keys if (c := get_column_def(k))]
        self.endResetModel()

    def get_columns(self):
        return list(self._columns)

    # ── Qt Model Interface ────────────────────────────────────────────────

    def index(self, row, column, parent=QModelIndex()):
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        parent_node = self._node_from_index(parent)
        child = parent_node.child(row)
        return self.createIndex(row, column, child) if child else QModelIndex()

    def parent(self, index):
        if not index.isValid():
            return QModelIndex()
        node = index.internalPointer()
        parent_node = node.parent()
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
            return self._display_value(node, col)

        elif role == Qt.ItemDataRole.FontRole:
            if node.is_wbs:
                level = node.wbs.level
                return self._wbs_fonts.get(level, self._deep_font)
            return self._font_activity

        elif role == Qt.ItemDataRole.ForegroundRole:
            if node.is_wbs:
                level = node.wbs.level
                return self._wbs_fg.get(level, self._deep_fg)
            # Activity text color
            act = node.activity
            if act.is_critical:
                return self._brush_text_critical
            if act.status == "Complete":
                return self._brush_text_complete
            return self._brush_text_normal

        elif role == Qt.ItemDataRole.BackgroundRole:
            if node.is_wbs:
                level = node.wbs.level
                return self._wbs_bg.get(level, self._deep_bg)
            return None  # White (default) for activities

        elif role == Qt.ItemDataRole.TextAlignmentRole:
            return col.alignment

        return None

    # ── Display Value Logic ───────────────────────────────────────────────

    def _display_value(self, node, col):
        """Get the display string for a cell."""
        key = col.key

        if node.is_wbs:
            return self._wbs_value(node.wbs, key)
        return self._activity_value(node.activity, key)

    def _wbs_value(self, wbs, key):
        """Display value for a WBS band row."""
        if key == "task_name":
            return wbs.wbs_name
        if key == "task_code":
            return wbs.wbs_short_name
        if key == "row_number":
            return str(wbs.seq_num)
        if key == "original_duration":
            return str(int(wbs.duration_days)) if wbs.duration_days else ""
        if key == "start_date":
            return format_date_with_actual(wbs.start_date, True) if wbs.start_date else ""
        if key == "finish_date":
            return format_date_with_actual(wbs.finish_date, True) if wbs.finish_date else ""
        if key == "task_type":
            return "WBS"
        return ""

    def _activity_value(self, act, key):
        """Display value for an activity row."""
        if key == "row_number":
            return str(act.row_number)
        if key == "task_code":
            return act.task_code
        if key == "task_name":
            return act.task_name
        if key == "task_type":
            return act.task_type
        if key == "status":
            return act.status

        # Durations
        if key == "original_duration":
            return str(int(act.original_duration)) if act.original_duration else "0"
        if key == "actual_duration":
            return str(round(act.actual_duration, 1))
        if key == "remaining_duration":
            return str(round(act.remaining_duration, 1))
        if key == "at_complete_duration":
            return str(round(act.at_complete_duration, 1))

        # Float
        if key == "total_float":
            return str(round(act.total_float, 1)) if act.total_float is not None else ""
        if key == "free_float":
            return str(round(act.free_float, 1)) if act.free_float is not None else ""

        # Percent complete
        if key == "physical_pct":
            return f"{act.physical_pct:.0f}%"
        if key == "duration_pct":
            return f"{act.duration_pct:.0f}%"

        # Start/Finish with 'A' suffix for actual dates
        if key == "start_date":
            return format_date_with_actual(act.start_date, act.actual_start is not None)
        if key == "finish_date":
            return format_date_with_actual(act.finish_date, act.actual_finish is not None)

        # Other date fields
        if key in ("early_start", "early_finish", "late_start", "late_finish",
                    "actual_start", "actual_finish", "target_start", "target_finish",
                    "bl_start", "bl_finish"):
            return format_date(getattr(act, key, None))

        # Baseline variances
        if key in ("start_variance", "finish_variance", "duration_variance"):
            val = getattr(act, key, None)
            return f"{val:+.0f}d" if val is not None else ""
        if key == "bl_duration":
            val = getattr(act, key, None)
            return str(round(val, 1)) if val is not None else ""

        # Activity codes (dynamic columns)
        if key.startswith("code:"):
            code_type = key[5:]
            for ac in act.activity_codes:
                if ac.code_type_name == code_type:
                    return ac.code_value_name
            return ""

        return ""

    # ── Helpers ───────────────────────────────────────────────────────────

    def _node_from_index(self, index):
        return index.internalPointer() if index.isValid() else self._root_node

    def get_node_at(self, index):
        return index.internalPointer() if index.isValid() else None

    def get_activity_at(self, index):
        node = self.get_node_at(index)
        return node.activity if node and node.is_activity else None

    def get_wbs_at(self, index):
        node = self.get_node_at(index)
        return node.wbs if node and node.is_wbs else None

    def add_activity_code_column(self, code_type_name):
        """Add a dynamic column for an activity code type."""
        key = f"code:{code_type_name}"
        if any(c.key == key for c in self._columns):
            return
        self.beginResetModel()
        self._columns.append(ColumnDef(
            key=key, header=code_type_name, width=120,
            alignment=Qt.AlignmentFlag.AlignLeft, category="Activity Codes"
        ))
        self.endResetModel()
