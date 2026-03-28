"""
P6 Viewer — Main Window
Layout matches Oracle Primavera P6:
  - Top tabs: Activities | WBS | Projects
  - Layout/Filter bar
  - Left: Unified Activity/WBS table (WBS as expandable group rows)
  - Right: Gantt chart (synced row-by-row with table)
  - Bottom: Detail panel with tabs (General, Status, Codes, Relationships, etc.)
  - Status bar: Data Date, Baseline, DB info
"""

import sys
import os
from PySide6.QtWidgets import (
    QMainWindow, QApplication, QSplitter, QTreeView, QTableView,
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QToolBar,
    QStatusBar, QFileDialog, QMessageBox,
    QHeaderView, QAbstractItemView,
    QTabWidget, QComboBox, QPushButton, QGroupBox,
    QFormLayout, QCheckBox, QLineEdit, QGridLayout,
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QAction, QFont, QDragEnterEvent, QDropEvent

from ui.theme import P6Colors, P6Fonts, get_stylesheet
from ui.activity_tree_model import ActivityTreeModel, WBSColorDelegate, format_date
from ui.group_sort_dialog import GroupAndSortDialog
from core.xer_loader import XERLoader
from core.data_model import ProjectData, Activity
from core.group_sort_config import GroupSortConfig, create_default_config, extend_config_to_depth


class TopViewTabs(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 0)
        layout.setSpacing(0)
        self.btn_activities = self._make_tab("Activities", True)
        self.btn_wbs = self._make_tab("WBS")
        self.btn_projects = self._make_tab("Projects")
        layout.addWidget(self.btn_activities)
        layout.addWidget(self.btn_wbs)
        layout.addWidget(self.btn_projects)
        layout.addStretch()
        self._buttons = [self.btn_activities, self.btn_wbs, self.btn_projects]
        self.btn_activities.clicked.connect(lambda: self._select(0))
        self.btn_wbs.clicked.connect(lambda: self._select(1))
        self.btn_projects.clicked.connect(lambda: self._select(2))

    def _make_tab(self, text, selected=False):
        btn = QPushButton(text)
        btn.setCheckable(True)
        btn.setChecked(selected)
        btn.setFlat(True)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._style(btn, selected)
        return btn

    def _style(self, btn, sel):
        btn.setStyleSheet(f"""QPushButton {{
            font-family:"{P6Fonts.FAMILY}"; font-size:{P6Fonts.SIZE_HEADER}pt;
            font-weight:{'bold' if sel else 'normal'};
            color:{P6Colors.TITLE_BAR_BG if sel else '#666'}; background:transparent;
            border:none; padding:4px 12px; margin-right:4px;
        }} QPushButton:hover {{ color:{P6Colors.ACCENT_BLUE}; }}""")

    def _select(self, idx):
        for i, b in enumerate(self._buttons):
            b.setChecked(i == idx)
            self._style(b, i == idx)


class LayoutFilterBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(26)
        self.setStyleSheet(f"background:{P6Colors.TOOLBAR_BG}; border-bottom:1px solid {P6Colors.PANEL_BORDER};")
        lo = QHBoxLayout(self)
        lo.setContentsMargins(8, 2, 8, 2)
        lo.setSpacing(12)
        s = f'font-family:"{P6Fonts.FAMILY}"; font-size:{P6Fonts.SIZE_SMALL}pt;'
        lbl1 = QLabel("Layout:")
        lbl1.setStyleSheet(f"{s} color:{P6Colors.TABLE_TEXT}; background:transparent; border:none;")
        self.combo_layout = QComboBox()
        self.combo_layout.addItem("Default")
        self.combo_layout.setFixedWidth(200)
        self.combo_layout.setStyleSheet(s)
        lbl2 = QLabel("Filter:")
        lbl2.setStyleSheet(f"{s} color:{P6Colors.TABLE_TEXT}; background:transparent; border:none;")
        self.combo_filter = QComboBox()
        self.combo_filter.addItem("All Activities")
        self.combo_filter.setFixedWidth(200)
        self.combo_filter.setStyleSheet(s)
        lo.addWidget(lbl1); lo.addWidget(self.combo_layout)
        lo.addSpacing(20)
        lo.addWidget(lbl2); lo.addWidget(self.combo_filter)
        lo.addStretch()


class ActivityTablePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.tree = QTreeView()
        self.tree.setRootIsDecorated(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setSortingEnabled(False)
        self.tree.setAnimated(True)
        self.tree.setIndentation(18)
        self.tree.setUniformRowHeights(True)
        h = self.tree.header()
        h.setStretchLastSection(True)
        h.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        h.setSectionsMovable(True)
        lo.addWidget(self.tree)


class GanttPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        hdr = QWidget()
        hdr.setFixedHeight(38)
        hdr.setStyleSheet(f"background:{P6Colors.TABLE_HEADER_BG}; border-bottom:1px solid {P6Colors.PANEL_BORDER};")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(0, 0, 0, 0)
        for y in ["2023", "2024", "2025", "2026", "2027", "2028"]:
            l = QLabel(y)
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l.setStyleSheet(f'font-family:"{P6Fonts.FAMILY}"; font-size:{P6Fonts.SIZE_SMALL}pt; font-weight:bold; color:{P6Colors.TABLE_HEADER_TEXT}; border-right:1px solid {P6Colors.PANEL_BORDER}; background:transparent;')
            hl.addWidget(l)
        lo.addWidget(hdr)
        area = QWidget()
        area.setStyleSheet(f"background:{P6Colors.GANTT_BG};")
        p = QLabel("Gantt chart — Module 1.4")
        p.setAlignment(Qt.AlignmentFlag.AlignCenter)
        p.setStyleSheet(f'color:{P6Colors.TOOLBAR_BORDER}; font-family:"{P6Fonts.FAMILY}"; font-size:{P6Fonts.SIZE_NORMAL}pt; font-style:italic;')
        al = QVBoxLayout(area)
        al.addWidget(p)
        lo.addWidget(area)


class DetailPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(f"""
            QTabWidget::pane {{ border:1px solid {P6Colors.PANEL_BORDER}; background:{P6Colors.PANEL_BG}; }}
            QTabBar::tab {{ font-family:"{P6Fonts.FAMILY}"; font-size:{P6Fonts.SIZE_SMALL}pt; padding:4px 10px; margin-right:1px; background:{P6Colors.TOOLBAR_BG}; border:1px solid {P6Colors.PANEL_BORDER}; border-bottom:none; border-top-left-radius:2px; border-top-right-radius:2px; }}
            QTabBar::tab:selected {{ background:{P6Colors.PANEL_BG}; font-weight:bold; }}
        """)

        # Relationships
        self.tab_rel = self._make_rel_tab()
        self.tabs.addTab(self.tab_rel, "Relationships")

        # Status
        self.tab_status = self._make_status_tab()
        self.tabs.addTab(self.tab_status, "Status")

        # Codes
        self.tab_codes = self._make_codes_tab()
        self.tabs.addTab(self.tab_codes, "Codes")

        for n in ["General", "Resources", "Notebook", "Steps", "Feedback", "WPs & Docs", "Risks", "Expenses", "Summary"]:
            self.tabs.addTab(QWidget(), n)
        lo.addWidget(self.tabs)

    def _make_rel_tab(self):
        w = QWidget()
        ml = QVBoxLayout(w)
        ml.setContentsMargins(4, 4, 4, 4)
        tb = QHBoxLayout()
        tb.addWidget(QLabel("Activity"))
        self.rel_id = QLineEdit(); self.rel_id.setReadOnly(True); self.rel_id.setFixedWidth(80)
        tb.addWidget(self.rel_id)
        self.rel_name = QLineEdit(); self.rel_name.setReadOnly(True)
        tb.addWidget(self.rel_name)
        tb.addStretch()
        tb.addWidget(QLabel("Project"))
        self.rel_proj = QLineEdit(); self.rel_proj.setReadOnly(True); self.rel_proj.setFixedWidth(180)
        tb.addWidget(self.rel_proj)
        ml.addLayout(tb)
        sp = QHBoxLayout()
        pg = QGroupBox("Predecessors")
        pl = QVBoxLayout(pg)
        self.pred_table = QTableView()
        self.pred_table.setAlternatingRowColors(True)
        self.pred_table.verticalHeader().setVisible(False)
        self.pred_table.verticalHeader().setDefaultSectionSize(20)
        self.pred_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        pl.addWidget(self.pred_table)
        sp.addWidget(pg)
        sg = QGroupBox("Successors")
        sl = QVBoxLayout(sg)
        self.succ_table = QTableView()
        self.succ_table.setAlternatingRowColors(True)
        self.succ_table.verticalHeader().setVisible(False)
        self.succ_table.verticalHeader().setDefaultSectionSize(20)
        self.succ_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        sl.addWidget(self.succ_table)
        sp.addWidget(sg)
        ml.addLayout(sp)
        return w

    def _make_status_tab(self):
        w = QWidget()
        ml = QHBoxLayout(w)
        ml.setContentsMargins(8, 8, 8, 8)
        ml.setSpacing(12)
        dg = QGroupBox("Duration")
        df = QFormLayout(dg)
        self.dur_orig = QLineEdit(); self.dur_orig.setReadOnly(True)
        self.dur_act = QLineEdit(); self.dur_act.setReadOnly(True)
        self.dur_rem = QLineEdit(); self.dur_rem.setReadOnly(True)
        self.dur_atc = QLineEdit(); self.dur_atc.setReadOnly(True)
        self.tf = QLineEdit(); self.tf.setReadOnly(True)
        self.ff = QLineEdit(); self.ff.setReadOnly(True)
        df.addRow("Original", self.dur_orig)
        df.addRow("Actual", self.dur_act)
        df.addRow("Remaining", self.dur_rem)
        df.addRow("At Complete", self.dur_atc)
        df.addRow("", QWidget())
        df.addRow("Total Float", self.tf)
        df.addRow("Free Float", self.ff)
        ml.addWidget(dg)
        sg = QGroupBox("Status")
        sf = QFormLayout(sg)
        self.chk_s = QCheckBox("Started"); self.chk_s.setEnabled(False)
        self.chk_f = QCheckBox("Finished"); self.chk_f.setEnabled(False)
        self.st_start = QLineEdit(); self.st_start.setReadOnly(True)
        self.st_finish = QLineEdit(); self.st_finish.setReadOnly(True)
        self.st_pct = QLineEdit(); self.st_pct.setReadOnly(True)
        sf.addRow(self.chk_s, self.st_start)
        sf.addRow(self.chk_f, self.st_finish)
        sf.addRow("Duration %", self.st_pct)
        ml.addWidget(sg)
        cg = QGroupBox("Constraints")
        cf = QGridLayout(cg)
        cf.addWidget(QLabel("Primary"), 0, 0)
        self.cstr_type = QLineEdit(); self.cstr_type.setReadOnly(True)
        cf.addWidget(self.cstr_type, 0, 1)
        cf.addWidget(QLabel("Date"), 1, 0)
        self.cstr_date = QLineEdit(); self.cstr_date.setReadOnly(True)
        cf.addWidget(self.cstr_date, 1, 1)
        ml.addWidget(cg)
        return w

    def _make_codes_tab(self):
        w = QWidget()
        lo = QVBoxLayout(w)
        lo.setContentsMargins(4, 4, 4, 4)
        self.codes_table = QTableView()
        self.codes_table.setAlternatingRowColors(True)
        self.codes_table.verticalHeader().setVisible(False)
        self.codes_table.verticalHeader().setDefaultSectionSize(20)
        self.codes_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.codes_table.horizontalHeader().setStretchLastSection(True)
        lo.addWidget(self.codes_table)
        return w

    def update_for_activity(self, act, proj_name=""):
        if not act:
            return
        self.rel_id.setText(act.task_code)
        self.rel_name.setText(act.task_name)
        self.rel_proj.setText(proj_name)
        self.dur_orig.setText(f"{act.original_duration:.0f}d")
        self.dur_act.setText(f"{act.actual_duration:.1f}d")
        self.dur_rem.setText(f"{act.remaining_duration:.1f}d")
        self.dur_atc.setText(f"{act.at_complete_duration:.1f}d")
        self.tf.setText(f"{act.total_float:.1f}d" if act.total_float is not None else "")
        self.ff.setText(f"{act.free_float:.1f}d" if act.free_float is not None else "")
        self.chk_s.setChecked(act.status in ("Active", "Complete"))
        self.chk_f.setChecked(act.status == "Complete")
        self.st_start.setText(format_date(act.actual_start or act.start_date))
        self.st_finish.setText(format_date(act.actual_finish or act.finish_date))
        self.st_pct.setText(f"{act.duration_pct:.0f}%")
        self.cstr_type.setText(act.constraint_type or "< None >")
        self.cstr_date.setText(format_date(act.constraint_date))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("P6 Schedule Viewer")
        self.setMinimumSize(1200, 700)
        self.resize(1400, 850)
        self.setAcceptDrops(True)
        self._current_file = None
        self._project_data = None
        self._tree_model = ActivityTreeModel()
        self._loader = XERLoader()
        # Group & Sort config persists for the entire session
        self._group_sort_config: GroupSortConfig = create_default_config()
        self._create_menus()
        self._create_toolbar()
        self._create_central_layout()
        self._create_status_bar()

    def _create_menus(self):
        mb = self.menuBar()
        fm = mb.addMenu("&File")
        self.act_open = QAction("&Open XER...", self)
        self.act_open.setShortcut("Ctrl+O")
        self.act_open.triggered.connect(self._on_open)
        fm.addAction(self.act_open)
        self.act_bl = QAction("Open &Baseline XER...", self)
        self.act_bl.setShortcut("Ctrl+B")
        self.act_bl.setEnabled(False)
        fm.addAction(self.act_bl)
        fm.addSeparator()
        ae = QAction("E&xit", self)
        ae.setShortcut("Ctrl+Q")
        ae.triggered.connect(self.close)
        fm.addAction(ae)
        vm = mb.addMenu("&View")
        self.act_cols = QAction("&Columns...", self)
        self.act_cols.setEnabled(False)
        vm.addAction(self.act_cols)
        self.act_group_sort = QAction("&Group and Sort...", self)
        self.act_group_sort.setShortcut("Ctrl+G")
        self.act_group_sort.triggered.connect(self._on_group_sort)
        vm.addAction(self.act_group_sort)
        vm.addSeparator()
        self.act_zi = QAction("Zoom &In", self); self.act_zi.setShortcut("Ctrl++"); self.act_zi.setEnabled(False)
        self.act_zo = QAction("Zoom &Out", self); self.act_zo.setShortcut("Ctrl+-"); self.act_zo.setEnabled(False)
        self.act_zf = QAction("Zoom to &Fit", self); self.act_zf.setShortcut("Ctrl+0"); self.act_zf.setEnabled(False)
        vm.addAction(self.act_zi); vm.addAction(self.act_zo); vm.addAction(self.act_zf)
        tm = mb.addMenu("&Tools")
        self.act_pl = QAction("&Progress Line", self); self.act_pl.setCheckable(True); self.act_pl.setEnabled(False)
        tm.addAction(self.act_pl)
        hm = mb.addMenu("&Help")
        aa = QAction("&About", self)
        aa.triggered.connect(self._on_about)
        hm.addAction(aa)

    def _create_toolbar(self):
        tb = QToolBar("Main")
        tb.setMovable(False)
        tb.setIconSize(QSize(20, 20))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(tb)
        tb.addAction(self.act_open)
        tb.addSeparator()
        tb.addAction(self.act_zi); tb.addAction(self.act_zo); tb.addAction(self.act_zf)
        tb.addSeparator()
        tb.addAction(self.act_bl)
        tb.addSeparator()
        tb.addAction(self.act_cols)
        tb.addAction(self.act_group_sort)

    def _create_central_layout(self):
        c = QWidget()
        ml = QVBoxLayout(c)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(0)
        self.view_tabs = TopViewTabs()
        ml.addWidget(self.view_tabs)
        self.layout_bar = LayoutFilterBar()
        ml.addWidget(self.layout_bar)
        self.act_panel = ActivityTablePanel()
        self.gantt_panel = GanttPanel()
        self.detail_panel = DetailPanel()
        self.act_panel.tree.setModel(self._tree_model)
        # WBSColorDelegate: paints WBS band row backgrounds from BackgroundRole.
        # Must be installed AFTER setModel(). Alternating row colors must be OFF
        # so Qt doesn't paint its own alternate-background-color over our bands.
        self.act_panel.tree.setAlternatingRowColors(False)
        self._wbs_delegate = WBSColorDelegate(self.act_panel.tree)
        self.act_panel.tree.setItemDelegate(self._wbs_delegate)
        sel = self.act_panel.tree.selectionModel()
        sel.currentChanged.connect(self._on_sel)
        hs = QSplitter(Qt.Orientation.Horizontal)
        hs.addWidget(self.act_panel)
        hs.addWidget(self.gantt_panel)
        hs.setSizes([500, 700])
        hs.setChildrenCollapsible(False)
        vs = QSplitter(Qt.Orientation.Vertical)
        vs.addWidget(hs)
        vs.addWidget(self.detail_panel)
        vs.setSizes([500, 200])
        vs.setChildrenCollapsible(False)
        ml.addWidget(vs, 1)
        self.setCentralWidget(c)

    def _create_status_bar(self):
        sb = QStatusBar()
        self.setStatusBar(sb)
        ss = "color:#999; background:transparent; border:none;"
        self.st_port = QLabel("Portfolio: All Projects"); sb.addWidget(self.st_port)
        sb.addWidget(QLabel("|")); sb.findChildren(QLabel)[-1].setStyleSheet(ss)
        self.st_acc = QLabel("Access Mode: Read Only"); sb.addWidget(self.st_acc)
        s2 = QLabel("|"); s2.setStyleSheet(ss); sb.addWidget(s2)
        self.st_dd = QLabel("Data Date: —")
        self.st_dd.setStyleSheet("font-weight:bold; background:transparent; border:none;")
        sb.addWidget(self.st_dd)
        s3 = QLabel("|"); s3.setStyleSheet(ss); sb.addWidget(s3)
        self.st_bl = QLabel("Baseline: —"); sb.addWidget(self.st_bl)
        self.st_cnt = QLabel(""); sb.addPermanentWidget(self.st_cnt)

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            for u in e.mimeData().urls():
                if u.toLocalFile().lower().endswith('.xer'):
                    e.acceptProposedAction(); return
        e.ignore()

    def dropEvent(self, e: QDropEvent):
        for u in e.mimeData().urls():
            fp = u.toLocalFile()
            if fp.lower().endswith('.xer'):
                self._load(fp); return

    def _on_open(self):
        fp, _ = QFileDialog.getOpenFileName(self, "Open XER", "", "XER Files (*.xer);;All (*)")
        if fp:
            self._load(fp)

    def _on_group_sort(self):
        """Open the Group & Sort dialog. Apply/OK updates the tree; Cancel reverts."""
        # Determine actual WBS depth from loaded project (or default to 8)
        max_depth = 8
        if self._project_data and self._project_data.wbs_nodes:
            depths = [n.level for n in self._project_data.wbs_nodes if n.level]
            if depths:
                max_depth = max(depths)

        # Ensure config has entries for every depth we know about
        extend_config_to_depth(self._group_sort_config, max_depth)

        dlg = GroupAndSortDialog(self._group_sort_config, max_depth, self)

        # Apply immediately when user clicks Apply (or OK)
        dlg.config_applied.connect(self._apply_group_sort_config)

        dlg.exec()
        # If the user cancelled, the dialog emits the original config via
        # config_applied so the tree is also reverted automatically.

    def _apply_group_sort_config(self, config: GroupSortConfig):
        """Receive a config from the dialog and push it to the tree model."""
        self._group_sort_config = config
        self._tree_model.set_config(config)

    def _load(self, fp):
        fn = os.path.basename(fp)
        self._current_file = fp
        self.setWindowTitle(f"P6 Schedule Viewer — {fn}")
        self.statusBar().showMessage("Loading...", 0)
        QApplication.processEvents()
        try:
            self._project_data = self._loader.load(fp)
            p = self._project_data

            # Determine actual WBS depth in this file
            max_depth = 8
            if p.wbs_nodes:
                depths = [n.level for n in p.wbs_nodes if n.level]
                if depths:
                    max_depth = max(depths)

            # Extend the session config if this file is deeper than before
            # (never shrinks — preserves user's custom colours for shallow levels)
            extend_config_to_depth(self._group_sort_config, max_depth)

            # Load project and immediately apply the current Group & Sort config
            self._tree_model.set_project(p)
            self._tree_model.set_config(self._group_sort_config)

            t = self.act_panel.tree
            cols = self._tree_model.get_columns()
            for i, c in enumerate(cols):
                t.setColumnWidth(i, c.width)
            ri = self._tree_model.index(0, 0)
            if ri.isValid():
                t.expand(ri)
                for i in range(self._tree_model.rowCount(ri)):
                    ci = self._tree_model.index(i, 0, ri)
                    if ci.isValid():
                        t.expand(ci)
            dd = format_date(p.data_date) if p.data_date else "—"
            self.st_dd.setText(f"Data Date: {dd}")
            self.st_bl.setText(f"Baseline: {p.baseline_name[:60]}" if p.baseline_name else "Baseline: —")
            self.st_cnt.setText(f"{len(p.activities)} activities | {len(p.wbs_nodes)} WBS")
            self.act_bl.setEnabled(True)
            self.act_cols.setEnabled(True)
            self.statusBar().showMessage(f"Loaded {fn}: {len(p.activities)} activities", 5000)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load {fn}:\n\n{e}")
            self.statusBar().showMessage(f"Error: {e}", 5000)

    def _on_sel(self, cur, prev):
        if not cur.isValid():
            return
        a = self._tree_model.get_activity_at(cur)
        if a and self._project_data:
            self.detail_panel.update_for_activity(a, self._project_data.project_name)

    def _on_about(self):
        QMessageBox.about(self, "About", "<h3>P6 Schedule Viewer</h3><p>v0.2.0</p><p>Read-only viewer for P6 XER files.</p>")


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont(P6Fonts.FAMILY, P6Fonts.SIZE_NORMAL))
    app.setStyleSheet(get_stylesheet())
    w = MainWindow()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
