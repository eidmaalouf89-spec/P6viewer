"""
P6 Viewer Theme — Colors, fonts, and Qt stylesheet
Replicates the Oracle Primavera P6 look and feel.
"""


# ─── Color Palette (matching P6's blue/grey interface) ───────────────────────

class P6Colors:
    """All colors used in the application, centralised for easy tweaking."""

    # Main window chrome
    TITLE_BAR_BG       = "#1e3a5f"    # Dark navy — top toolbar area
    MENU_BAR_BG        = "#2b4d78"    # Slightly lighter navy — menu bar
    TOOLBAR_BG         = "#e8ecf1"    # Light grey — toolbar background
    TOOLBAR_BORDER     = "#b0b8c4"    # Toolbar separator line

    # Panels
    PANEL_BG            = "#ffffff"   # White — table/tree background
    PANEL_HEADER_BG     = "#d4dce6"   # Blue-grey — panel header bars
    PANEL_HEADER_TEXT    = "#1e3a5f"   # Dark navy text on headers
    PANEL_BORDER        = "#b0b8c4"   # Panel border color

    # Table
    TABLE_HEADER_BG     = "#dce3ed"   # Column header background
    TABLE_HEADER_TEXT   = "#1e3a5f"   # Column header text
    TABLE_ROW_ALT       = "#f4f7fb"   # Alternating row tint
    TABLE_ROW_SELECTED  = "#b8cfe5"   # Selected row highlight
    TABLE_GRID_LINE     = "#d0d8e0"   # Grid lines between cells
    TABLE_TEXT          = "#1a1a1a"   # Cell text

    # Tree (WBS panel)
    TREE_BG             = "#f8f9fb"
    TREE_SELECTED       = "#b8cfe5"
    TREE_TEXT           = "#1a1a1a"

    # Gantt
    GANTT_BG            = "#ffffff"
    GANTT_GRID          = "#e0e4ea"
    GANTT_BAR           = "#3a7abf"   # Standard activity bar blue
    GANTT_BAR_PROGRESS  = "#1e5a9e"   # Darker fill for progress portion
    GANTT_MILESTONE     = "#1e3a5f"   # Milestone diamond
    GANTT_CRITICAL      = "#d32f2f"   # Critical path bars
    GANTT_BASELINE      = "#9e9e9e"   # Baseline bar (grey)
    GANTT_DATA_DATE     = "#d32f2f"   # Red data-date line
    GANTT_RELATIONSHIP  = "#555555"   # Relationship arrows
    GANTT_PROGRESS_LINE = "#ff6f00"   # Orange progress line

    # Status bar
    STATUS_BG           = "#e8ecf1"
    STATUS_TEXT         = "#333333"

    # Accents
    ACCENT_BLUE         = "#1565c0"
    ACCENT_RED          = "#d32f2f"
    ACCENT_GREEN        = "#2e7d32"
    ACCENT_ORANGE       = "#ef6c00"

    # Splitter
    SPLITTER_BG         = "#c8d0da"


# ─── Fonts ───────────────────────────────────────────────────────────────────

class P6Fonts:
    """Font families and sizes matching P6's compact, professional look."""

    FAMILY       = "Segoe UI"       # P6 uses Segoe UI on Windows
    FAMILY_MONO  = "Consolas"       # For any monospace needs
    SIZE_SMALL   = 8
    SIZE_NORMAL  = 9
    SIZE_TABLE   = 9
    SIZE_HEADER  = 10
    SIZE_TITLE   = 11


# ─── Qt Stylesheet ──────────────────────────────────────────────────────────

def get_stylesheet() -> str:
    """Return the complete QSS stylesheet for the application."""
    return f"""

    /* ── Main Window ── */
    QMainWindow {{
        background-color: {P6Colors.TOOLBAR_BG};
    }}

    /* ── Menu Bar ── */
    QMenuBar {{
        background-color: {P6Colors.MENU_BAR_BG};
        color: #ffffff;
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_NORMAL}pt;
        padding: 2px 0px;
        border-bottom: 1px solid {P6Colors.TITLE_BAR_BG};
    }}
    QMenuBar::item {{
        padding: 4px 10px;
        background: transparent;
    }}
    QMenuBar::item:selected {{
        background-color: {P6Colors.ACCENT_BLUE};
        border-radius: 2px;
    }}
    QMenu {{
        background-color: #ffffff;
        color: {P6Colors.TABLE_TEXT};
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_NORMAL}pt;
        border: 1px solid {P6Colors.PANEL_BORDER};
        padding: 4px 0px;
    }}
    QMenu::item {{
        padding: 5px 30px 5px 20px;
    }}
    QMenu::item:selected {{
        background-color: {P6Colors.TABLE_ROW_SELECTED};
    }}
    QMenu::separator {{
        height: 1px;
        background: {P6Colors.TABLE_GRID_LINE};
        margin: 4px 10px;
    }}

    /* ── Toolbar ── */
    QToolBar {{
        background-color: {P6Colors.TOOLBAR_BG};
        border-bottom: 1px solid {P6Colors.TOOLBAR_BORDER};
        spacing: 2px;
        padding: 2px 4px;
    }}
    QToolBar::separator {{
        width: 1px;
        background: {P6Colors.TOOLBAR_BORDER};
        margin: 4px 4px;
    }}
    QToolButton {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 3px;
        padding: 3px 6px;
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_SMALL}pt;
        color: {P6Colors.TABLE_TEXT};
    }}
    QToolButton:hover {{
        background-color: #cdd8e6;
        border: 1px solid {P6Colors.TOOLBAR_BORDER};
    }}
    QToolButton:pressed {{
        background-color: {P6Colors.TABLE_ROW_SELECTED};
    }}

    /* ── Splitter ── */
    QSplitter::handle {{
        background-color: {P6Colors.SPLITTER_BG};
    }}
    QSplitter::handle:horizontal {{
        width: 4px;
    }}
    QSplitter::handle:vertical {{
        height: 4px;
    }}

    /* ── Tree View (WBS) ── */
    QTreeView {{
        background-color: {P6Colors.TREE_BG};
        color: {P6Colors.TREE_TEXT};
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_TABLE}pt;
        border: 1px solid {P6Colors.PANEL_BORDER};
        outline: none;
        show-decoration-selected: 1;
    }}
    QTreeView::item {{
        padding: 3px 4px;
        /* NOTE: No background-color here — WBSColorDelegate controls row backgrounds.
           Setting background-color on ::item in QSS would override the model's
           BackgroundRole and erase all WBS band colours. */
    }}
    QTreeView::item:selected {{
        /* WBS rows: selection handled by WBSColorDelegate (semi-transparent overlay).
           Activity rows: standard Qt selection styling. */
        background-color: {P6Colors.TREE_SELECTED};
        color: {P6Colors.TREE_TEXT};
    }}
    QTreeView::item:hover {{
        /* WBS rows: hover handled by WBSColorDelegate.
           Activity rows: standard hover. */
        background-color: #dfe7f0;
    }}
    QTreeView::branch {{
        /* No background-color — inherit the viewport (TREE_BG).
           Forcing a fixed colour here would make the branch area clash with
           the coloured WBS bands painted by WBSColorDelegate. */
    }}
    QHeaderView::section {{
        background-color: {P6Colors.TABLE_HEADER_BG};
        color: {P6Colors.TABLE_HEADER_TEXT};
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_TABLE}pt;
        font-weight: bold;
        padding: 4px 6px;
        border: none;
        border-right: 1px solid {P6Colors.PANEL_BORDER};
        border-bottom: 1px solid {P6Colors.PANEL_BORDER};
    }}

    /* ── Table View (Activities) ── */
    QTableView {{
        background-color: {P6Colors.PANEL_BG};
        color: {P6Colors.TABLE_TEXT};
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_TABLE}pt;
        gridline-color: {P6Colors.TABLE_GRID_LINE};
        border: 1px solid {P6Colors.PANEL_BORDER};
        selection-background-color: {P6Colors.TABLE_ROW_SELECTED};
        selection-color: {P6Colors.TABLE_TEXT};
        alternate-background-color: {P6Colors.TABLE_ROW_ALT};
        outline: none;
    }}

    /* ── Status Bar ── */
    QStatusBar {{
        background-color: {P6Colors.STATUS_BG};
        color: {P6Colors.STATUS_TEXT};
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_SMALL}pt;
        border-top: 1px solid {P6Colors.TOOLBAR_BORDER};
    }}
    QStatusBar::item {{
        border: none;
    }}

    /* ── Labels for panel headers ── */
    QLabel#panelHeader {{
        background-color: {P6Colors.PANEL_HEADER_BG};
        color: {P6Colors.PANEL_HEADER_TEXT};
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_HEADER}pt;
        font-weight: bold;
        padding: 4px 8px;
        border: 1px solid {P6Colors.PANEL_BORDER};
    }}

    /* ── Scroll Bars (thin, modern) ── */
    QScrollBar:vertical {{
        background: {P6Colors.TOOLBAR_BG};
        width: 12px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {P6Colors.SPLITTER_BG};
        min-height: 30px;
        border-radius: 4px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {P6Colors.TOOLBAR_BORDER};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background: {P6Colors.TOOLBAR_BG};
        height: 12px;
        margin: 0;
    }}
    QScrollBar::handle:horizontal {{
        background: {P6Colors.SPLITTER_BG};
        min-width: 30px;
        border-radius: 4px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {P6Colors.TOOLBAR_BORDER};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}

    /* ── Tab Widget (for future use) ── */
    QTabWidget::pane {{
        border: 1px solid {P6Colors.PANEL_BORDER};
        background: {P6Colors.PANEL_BG};
    }}
    QTabBar::tab {{
        background: {P6Colors.TOOLBAR_BG};
        color: {P6Colors.TABLE_TEXT};
        font-family: "{P6Fonts.FAMILY}";
        font-size: {P6Fonts.SIZE_NORMAL}pt;
        padding: 5px 14px;
        border: 1px solid {P6Colors.PANEL_BORDER};
        border-bottom: none;
        border-top-left-radius: 3px;
        border-top-right-radius: 3px;
        margin-right: 1px;
    }}
    QTabBar::tab:selected {{
        background: {P6Colors.PANEL_BG};
        font-weight: bold;
    }}
    QTabBar::tab:hover {{
        background: #dfe7f0;
    }}
    """
