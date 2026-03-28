"""
P6 Viewer — Group and Sort Dialog
Matches Oracle Primavera P6 Professional's "Group and Sort" dialog.

Two dialogs:
  GroupAndSortDialog  — main dialog (Group By table + options)
  FontColorDialog     — sub-dialog for editing one level's font & colors

Design rules:
  - Cancel reverts to the config that was passed in (deep-copy saved on open)
  - Apply immediately re-renders the tree (signal emitted)
  - OK applies + closes
  - Default resets all levels to P6 factory colors
"""

import copy
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QCheckBox, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QSizePolicy,
    QWidget, QComboBox, QSpinBox, QColorDialog, QFrame, QToolButton,
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont, QColor, QPainter, QBrush, QPen

from ui.theme import P6Colors, P6Fonts
from core.group_sort_config import (
    GroupSortConfig, GroupLevel, SortField,
    create_default_config, _default_style_for_level,
)


# ─────────────────────────────────────────────────────────────────────────
#  COLOR SWATCH — small colored rectangle painted in the table cell
# ─────────────────────────────────────────────────────────────────────────

class ColorSwatchWidget(QWidget):
    """
    Paints a colored rectangle showing bg_color, text_color, font info.
    Used as the cell widget in the Font & Color column.
    """

    def __init__(self, level: GroupLevel, parent=None):
        super().__init__(parent)
        self.level = level
        self.setMinimumSize(80, 18)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Double-click to edit font and colors")

    def refresh(self, level: GroupLevel):
        self.level = level
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        r = self.rect().adjusted(1, 1, -1, -1)

        # Background fill
        p.fillRect(r, QColor(self.level.bg_color))

        # Border
        p.setPen(QPen(QColor("#888888"), 1))
        p.drawRect(r)

        # Text label: "12pt Arial" style
        style_str = f"{self.level.font_size}pt {self.level.font_family}"
        font = QFont(self.level.font_family, max(7, self.level.font_size - 1))
        font.setBold(self.level.font_bold)
        p.setFont(font)
        p.setPen(QPen(QColor(self.level.text_color)))
        p.drawText(r.adjusted(3, 0, -2, 0), Qt.AlignmentFlag.AlignVCenter, style_str)
        p.end()


# ─────────────────────────────────────────────────────────────────────────
#  FONT & COLOR SUB-DIALOG
# ─────────────────────────────────────────────────────────────────────────

class FontColorDialog(QDialog):
    """
    Sub-dialog for editing a single WBS level's font and color settings.
    Returns a modified GroupLevel via .result_level after accept().
    """

    FONT_FAMILIES = [
        "Arial", "Segoe UI", "Tahoma", "Verdana",
        "Calibri", "Times New Roman", "Courier New",
    ]

    def __init__(self, level: GroupLevel, level_label: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Font & Color — {level_label}")
        self.setFixedSize(360, 320)
        self.setModal(True)

        # Work on a copy so Cancel is free
        self._level = copy.deepcopy(level)
        self.result_level = None

        self._build_ui()
        self._load_values()
        self._update_preview()

    # ── UI construction ───────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(12, 12, 12, 12)

        form = QGridLayout()
        form.setColumnStretch(1, 1)
        form.setSpacing(6)

        lbl = lambda t: QLabel(t)

        # Font family
        form.addWidget(lbl("Font family:"), 0, 0)
        self.cmb_family = QComboBox()
        self.cmb_family.addItems(self.FONT_FAMILIES)
        form.addWidget(self.cmb_family, 0, 1)

        # Font size
        form.addWidget(lbl("Font size:"), 1, 0)
        self.spn_size = QSpinBox()
        self.spn_size.setRange(6, 18)
        self.spn_size.setSuffix(" pt")
        self.spn_size.setFixedWidth(80)
        form.addWidget(self.spn_size, 1, 1)

        # Bold
        form.addWidget(lbl("Style:"), 2, 0)
        self.chk_bold = QCheckBox("Bold")
        form.addWidget(self.chk_bold, 2, 1)

        # Text color
        form.addWidget(lbl("Text color:"), 3, 0)
        tc_row = QHBoxLayout()
        self.lbl_text_color = QLabel()
        self.lbl_text_color.setFixedSize(24, 20)
        self.lbl_text_color.setAutoFillBackground(True)
        self.btn_text_color = QPushButton("Pick…")
        self.btn_text_color.setFixedWidth(60)
        tc_row.addWidget(self.lbl_text_color)
        tc_row.addWidget(self.btn_text_color)
        tc_row.addStretch()
        form.addLayout(tc_row, 3, 1)

        # Background color
        form.addWidget(lbl("Background:"), 4, 0)
        bg_row = QHBoxLayout()
        self.lbl_bg_color = QLabel()
        self.lbl_bg_color.setFixedSize(24, 20)
        self.lbl_bg_color.setAutoFillBackground(True)
        self.btn_bg_color = QPushButton("Pick…")
        self.btn_bg_color.setFixedWidth(60)
        bg_row.addWidget(self.lbl_bg_color)
        bg_row.addWidget(self.btn_bg_color)
        bg_row.addStretch()
        form.addLayout(bg_row, 4, 1)

        root.addLayout(form)

        # Preview
        root.addWidget(QLabel("Preview:"))
        self.preview = QLabel()
        self.preview.setFixedHeight(34)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setFrameShape(QFrame.Shape.StyledPanel)
        self.preview.setText("Sample Label — WBS Band")
        root.addWidget(self.preview)

        root.addStretch()

        # OK / Cancel
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._on_ok)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

        # Connections for live preview
        self.cmb_family.currentTextChanged.connect(self._on_change)
        self.spn_size.valueChanged.connect(self._on_change)
        self.chk_bold.toggled.connect(self._on_change)
        self.btn_text_color.clicked.connect(self._pick_text_color)
        self.btn_bg_color.clicked.connect(self._pick_bg_color)

    def _load_values(self):
        lv = self._level
        idx = self.cmb_family.findText(lv.font_family)
        self.cmb_family.setCurrentIndex(idx if idx >= 0 else 0)
        self.spn_size.setValue(lv.font_size)
        self.chk_bold.setChecked(lv.font_bold)
        self._set_color_swatch(self.lbl_text_color, lv.text_color)
        self._set_color_swatch(self.lbl_bg_color, lv.bg_color)

    def _set_color_swatch(self, lbl: QLabel, hex_color: str):
        p = lbl.palette()
        p.setColor(lbl.backgroundRole(), QColor(hex_color))
        lbl.setPalette(p)
        lbl.setToolTip(hex_color)

    # ── Signal handlers ───────────────────────────────────────────────────

    def _on_change(self):
        self._level.font_family = self.cmb_family.currentText()
        self._level.font_size = self.spn_size.value()
        self._level.font_bold = self.chk_bold.isChecked()
        self._update_preview()

    def _pick_text_color(self):
        c = QColorDialog.getColor(QColor(self._level.text_color), self, "Text Color")
        if c.isValid():
            self._level.text_color = c.name()
            self._set_color_swatch(self.lbl_text_color, self._level.text_color)
            self._update_preview()

    def _pick_bg_color(self):
        c = QColorDialog.getColor(QColor(self._level.bg_color), self, "Background Color")
        if c.isValid():
            self._level.bg_color = c.name()
            self._set_color_swatch(self.lbl_bg_color, self._level.bg_color)
            self._update_preview()

    def _update_preview(self):
        lv = self._level
        font = QFont(lv.font_family, lv.font_size)
        font.setBold(lv.font_bold)
        self.preview.setFont(font)
        style = (
            f"background-color:{lv.bg_color}; "
            f"color:{lv.text_color}; "
            f"padding:4px 8px;"
        )
        self.preview.setStyleSheet(style)

    def _on_ok(self):
        self._on_change()
        self.result_level = copy.deepcopy(self._level)
        self.accept()


# ─────────────────────────────────────────────────────────────────────────
#  MAIN GROUP & SORT DIALOG
# ─────────────────────────────────────────────────────────────────────────

class GroupAndSortDialog(QDialog):
    """
    Replicates P6 Professional's "Group and Sort" dialog.

    Usage:
        dlg = GroupAndSortDialog(current_config, max_wbs_depth, parent)
        if dlg.exec():
            new_config = dlg.get_config()

    The `config_applied` signal is emitted on Apply and on OK so the
    main window can update the tree model immediately.
    """

    config_applied = Signal(object)  # emits GroupSortConfig

    # Columns in the Group By table
    _COL_GROUPBY   = 0
    _COL_INDENT    = 1
    _COL_TOLEVEL   = 2
    _COL_INTERVAL  = 3   # disabled — V2
    _COL_PAGEBREAK = 4
    _COL_FONTCOLOR = 5

    def __init__(self, config: GroupSortConfig, max_wbs_depth: int = 8, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Group and Sort")
        self.setMinimumSize(720, 520)
        self.setModal(True)

        # Snapshot for Cancel
        self._original_config = config.copy()
        self._config = config.copy()
        self._max_depth = max(1, max_wbs_depth)

        self._build_ui()
        self._populate_table()

    # ── UI construction ───────────────────────────────────────────────────

    def _build_ui(self):
        # Main horizontal split: left content + right button column
        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)

        left = QVBoxLayout()
        left.setSpacing(6)
        outer.addLayout(left, stretch=1)

        # ── Display Options ────────────────────────────────────────────
        disp_box = QGroupBox("Display Options")
        disp_layout = QVBoxLayout(disp_box)
        disp_layout.setSpacing(3)

        self.chk_group_totals = QCheckBox("Show Group Totals")
        self.chk_group_totals.setChecked(self._config.show_group_totals)

        grand_row = QHBoxLayout()
        grand_row.setContentsMargins(20, 0, 0, 0)
        self.chk_grand_totals = QCheckBox("Show Grand Totals")
        self.chk_grand_totals.setChecked(self._config.show_grand_totals)
        grand_row.addWidget(self.chk_grand_totals)
        grand_row.addStretch()

        self.chk_summaries_only = QCheckBox("Show Summaries Only")
        self.chk_summaries_only.setChecked(self._config.show_summaries_only)

        self.chk_shrink = QCheckBox("Shrink vertical grouping bands")
        self.chk_shrink.setChecked(False)
        self.chk_shrink.setEnabled(False)  # V2

        disp_layout.addWidget(self.chk_group_totals)
        disp_layout.addLayout(grand_row)
        disp_layout.addWidget(self.chk_summaries_only)
        disp_layout.addWidget(self.chk_shrink)

        # Indent Grand Totals underneath Group Totals checkbox
        self.chk_group_totals.toggled.connect(self.chk_grand_totals.setEnabled)
        self.chk_grand_totals.setEnabled(self._config.show_group_totals)

        left.addWidget(disp_box)

        # ── Group By table ─────────────────────────────────────────────
        gb_label = QLabel("Group By")
        gb_label.setStyleSheet("font-weight:bold;")
        left.addWidget(gb_label)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Group By", "Indent", "To Level", "Group Interval", "Page Break", "Font & Color"
        ])
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(1, 52)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(2, 72)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(3, 100)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(4, 72)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed);   self.table.setColumnWidth(5, 110)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(180)
        # Double-click on Font & Color column → open sub-dialog
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        left.addWidget(self.table, stretch=1)

        # Up / Down arrows under the table
        arrow_row = QHBoxLayout()
        self.btn_up = QToolButton(); self.btn_up.setText("▲"); self.btn_up.setToolTip("Move level up")
        self.btn_dn = QToolButton(); self.btn_dn.setText("▼"); self.btn_dn.setToolTip("Move level down")
        self.btn_up.clicked.connect(self._move_up)
        self.btn_dn.clicked.connect(self._move_down)
        arrow_row.addWidget(self.btn_up)
        arrow_row.addWidget(self.btn_dn)
        arrow_row.addStretch()
        left.addLayout(arrow_row)

        # ── Group By Options ───────────────────────────────────────────
        opts_box = QGroupBox("Group By Options")
        opts_layout = QVBoxLayout(opts_box)
        opts_layout.setSpacing(3)

        row1 = QHBoxLayout()
        self.chk_hide_empty = QCheckBox("Hide if empty")
        self.chk_hide_empty.setChecked(self._config.hide_if_empty)
        self.chk_sort_alpha = QCheckBox("Sort bands alphabetically")
        self.chk_sort_alpha.setChecked(self._config.sort_bands_alphabetically)
        row1.addWidget(self.chk_hide_empty)
        row1.addSpacing(20)
        row1.addWidget(self.chk_sort_alpha)
        row1.addStretch()

        row2 = QHBoxLayout()
        show_lbl = QLabel("Show:")
        self.chk_show_title = QCheckBox("Title")
        self.chk_show_id = QCheckBox("ID/Code")
        self.chk_show_name = QCheckBox("Name/Description")
        # Default show_name=True; read from first level if present
        if self._config.group_levels:
            first = self._config.group_levels[0]
            self.chk_show_title.setChecked(first.show_title)
            self.chk_show_id.setChecked(first.show_id_code)
            self.chk_show_name.setChecked(first.show_name)
        else:
            self.chk_show_name.setChecked(True)
        row2.addWidget(show_lbl)
        row2.addWidget(self.chk_show_title)
        row2.addWidget(self.chk_show_id)
        row2.addWidget(self.chk_show_name)
        row2.addStretch()

        opts_layout.addLayout(row1)
        opts_layout.addLayout(row2)
        left.addWidget(opts_box)

        # ── Right-side buttons ─────────────────────────────────────────
        btn_col = QVBoxLayout()
        btn_col.setSpacing(6)

        self.btn_ok = QPushButton("OK")
        self.btn_ok.setDefault(True)
        self.btn_ok.setFixedWidth(80)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setFixedWidth(80)
        self.btn_apply = QPushButton("Apply")
        self.btn_apply.setFixedWidth(80)
        self.btn_delete = QPushButton("Delete")
        self.btn_delete.setFixedWidth(80)
        self.btn_sort = QPushButton("Sort…")
        self.btn_sort.setFixedWidth(80)
        self.btn_sort.setEnabled(False)
        self.btn_sort.setToolTip("Coming soon")
        self.btn_default = QPushButton("Default")
        self.btn_default.setFixedWidth(80)

        btn_col.addWidget(self.btn_ok)
        btn_col.addWidget(self.btn_cancel)
        btn_col.addWidget(self.btn_apply)
        btn_col.addWidget(self.btn_delete)
        btn_col.addWidget(self.btn_sort)
        btn_col.addStretch()
        btn_col.addWidget(self.btn_default)

        outer.addLayout(btn_col)

        # ── Connections ────────────────────────────────────────────────
        self.btn_ok.clicked.connect(self._on_ok)
        self.btn_cancel.clicked.connect(self._on_cancel)
        self.btn_apply.clicked.connect(self._on_apply)
        self.btn_delete.clicked.connect(self._on_delete)
        self.btn_default.clicked.connect(self._on_default)

    # ── Table population ──────────────────────────────────────────────────

    def _populate_table(self):
        """Fill the Group By table from self._config.group_levels."""
        levels = self._config.group_levels
        self.table.setRowCount(len(levels))

        for row, lv in enumerate(levels):
            self._set_row(row, lv)

    def _set_row(self, row: int, lv: GroupLevel):
        """Write one row into the table widget."""
        # Group By label
        label = f"WBS level {lv.level_index}" if lv.field_kind == "wbs" else lv.field_name
        item = QTableWidgetItem(label)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.table.setItem(row, self._COL_GROUPBY, item)

        # Indent checkbox (centred)
        self.table.setCellWidget(row, self._COL_INDENT, self._make_check_cell(lv.indent))

        # To Level — static text
        tl_item = QTableWidgetItem(lv.to_level)
        tl_item.setFlags(tl_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        tl_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table.setItem(row, self._COL_TOLEVEL, tl_item)

        # Group Interval — disabled (V2)
        gi_item = QTableWidgetItem("—")
        gi_item.setFlags(Qt.ItemFlag.NoItemFlags)
        gi_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        gi_item.setForeground(QColor("#aaaaaa"))
        self.table.setItem(row, self._COL_INTERVAL, gi_item)

        # Page Break checkbox (centred)
        self.table.setCellWidget(row, self._COL_PAGEBREAK, self._make_check_cell(lv.page_break))

        # Font & Color swatch
        swatch = ColorSwatchWidget(lv)
        self.table.setCellWidget(row, self._COL_FONTCOLOR, swatch)

        self.table.setRowHeight(row, 22)

    def _make_check_cell(self, checked: bool) -> QWidget:
        """Return a centered QCheckBox wrapped in a QWidget for a table cell."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cb = QCheckBox()
        cb.setChecked(checked)
        cb.setEnabled(True)
        lay.addWidget(cb)
        return w

    def _get_check_state(self, row: int, col: int) -> bool:
        """Read a check cell's value back out."""
        w = self.table.cellWidget(row, col)
        if w:
            cb = w.findChild(QCheckBox)
            if cb:
                return cb.isChecked()
        return False

    # ── Sync config ← table ───────────────────────────────────────────────

    def _read_table_into_config(self):
        """Write current table widget state back into self._config."""
        show_title = self.chk_show_title.isChecked()
        show_id    = self.chk_show_id.isChecked()
        show_name  = self.chk_show_name.isChecked()

        for row, lv in enumerate(self._config.group_levels):
            lv.indent     = self._get_check_state(row, self._COL_INDENT)
            lv.page_break = self._get_check_state(row, self._COL_PAGEBREAK)
            lv.show_title   = show_title
            lv.show_id_code = show_id
            lv.show_name    = show_name

        self._config.show_group_totals      = self.chk_group_totals.isChecked()
        self._config.show_grand_totals      = self.chk_grand_totals.isChecked()
        self._config.show_summaries_only    = self.chk_summaries_only.isChecked()
        self._config.hide_if_empty          = self.chk_hide_empty.isChecked()
        self._config.sort_bands_alphabetically = self.chk_sort_alpha.isChecked()

    # ── Button handlers ───────────────────────────────────────────────────

    def _on_ok(self):
        self._read_table_into_config()
        self.config_applied.emit(self._config.copy())
        self.accept()

    def _on_cancel(self):
        # Restore original so any Apply side-effects are undone by the caller
        self.config_applied.emit(self._original_config.copy())
        self.reject()

    def _on_apply(self):
        self._read_table_into_config()
        self.config_applied.emit(self._config.copy())

    def _on_delete(self):
        row = self.table.currentRow()
        if row < 0 or len(self._config.group_levels) <= 1:
            return
        self._config.group_levels.pop(row)
        self._populate_table()

    def _on_default(self):
        """Reset all levels to P6 factory colors."""
        default = create_default_config(self._max_depth)
        self._config.group_levels = default.group_levels
        self._populate_table()

    def _move_up(self):
        row = self.table.currentRow()
        if row <= 0:
            return
        lvs = self._config.group_levels
        lvs[row - 1], lvs[row] = lvs[row], lvs[row - 1]
        self._populate_table()
        self.table.selectRow(row - 1)

    def _move_down(self):
        row = self.table.currentRow()
        lvs = self._config.group_levels
        if row < 0 or row >= len(lvs) - 1:
            return
        lvs[row], lvs[row + 1] = lvs[row + 1], lvs[row]
        self._populate_table()
        self.table.selectRow(row + 1)

    def _on_cell_double_clicked(self, row: int, col: int):
        """Open FontColorDialog when the Font & Color cell is double-clicked."""
        if col != self._COL_FONTCOLOR:
            return
        if row < 0 or row >= len(self._config.group_levels):
            return
        lv = self._config.group_levels[row]
        label = f"WBS level {lv.level_index}"
        dlg = FontColorDialog(lv, label, self)
        if dlg.exec() and dlg.result_level:
            # Apply back — preserve non-style fields
            new_lv = dlg.result_level
            lv.font_family = new_lv.font_family
            lv.font_size   = new_lv.font_size
            lv.font_bold   = new_lv.font_bold
            lv.text_color  = new_lv.text_color
            lv.bg_color    = new_lv.bg_color
            # Refresh just that swatch
            swatch = self.table.cellWidget(row, self._COL_FONTCOLOR)
            if isinstance(swatch, ColorSwatchWidget):
                swatch.refresh(lv)

    # ── Public API ────────────────────────────────────────────────────────

    def get_config(self) -> GroupSortConfig:
        """Return the current config (after OK has been accepted)."""
        return self._config.copy()
