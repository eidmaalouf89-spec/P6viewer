"""
P6 Viewer — Group & Sort Configuration
Data classes that describe how the activity tree is grouped and sorted.

Design rules (mirrors P6 Professional behaviour):
  - Group first, then sort — never sort the flat list then group
  - Deterministic: same input + same config = same output
  - Missing values → "(Blank)" bucket, always last  (V2)
  - Stable sort (Python's sort is always stable)
  - No CPM, no calculations — display only
"""

from dataclasses import dataclass, field
from typing import List


# ═══════════════════════════════════════════════════════════════════════════
#  DEFAULT WBS LEVEL STYLES
#  Must stay in sync with WBS_LEVEL_STYLES in ui/activity_tree_model.py
# ═══════════════════════════════════════════════════════════════════════════

# Format: level_index → (bg_hex, text_hex, font_size_pt, is_bold)
_DEFAULT_WBS_STYLES = {
    0: ("#000080", "#ffffff", 12, True),   # Navy blue — Project root
    1: ("#00cccc", "#000000", 11, True),   # Cyan/turquoise — top WBS children
    2: ("#66cccc", "#000000", 10, True),   # Lighter cyan
    3: ("#ffaa00", "#000000",  9, True),   # Orange/amber
    4: ("#ffffff", "#000000",  9, False),  # White — no visible band
    5: ("#99ccff", "#000000",  8, True),   # Light blue
    6: ("#3399ff", "#000000",  8, False),  # Medium blue
    7: ("#ff99cc", "#000000",  8, True),   # Pink/magenta
}
_DEFAULT_DEEP_STYLE = ("#e8e8e8", "#000000", 8, False)  # fallback for level 8+


def _default_style_for_level(level_index: int):
    """Return (bg, text, size, bold) for a given WBS level index."""
    return _DEFAULT_WBS_STYLES.get(level_index, _DEFAULT_DEEP_STYLE)


# ═══════════════════════════════════════════════════════════════════════════
#  DATA CLASSES
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class GroupLevel:
    """
    One grouping level in the tree (e.g. 'WBS level 1').
    V1 supports only field_kind='wbs'.  'activity_code' and 'udf' are V2.
    """
    field_kind: str = "wbs"         # "wbs" | "activity_code" | "udf" (V2)
    field_name: str = "WBS"         # label shown in the "Group By" column
    level_index: int = 1            # which WBS depth level this row controls (1-based)
    indent: bool = True             # whether to indent children under this band
    to_level: str = "All"           # "All" or e.g. "3" (used in V2 date-based grouping)
    font_family: str = "Arial"
    font_size: int = 11
    font_bold: bool = True
    text_color: str = "#000000"     # hex, e.g. "#000000"
    bg_color: str = "#00cccc"       # hex, e.g. "#00cccc"
    show_title: bool = False        # show field name on the band
    show_id_code: bool = False      # show WBS ID/Code value
    show_name: bool = True          # show WBS Name/Description
    page_break: bool = False        # insert page break before this group band


@dataclass
class SortField:
    """One sort criterion applied within each group bucket."""
    field_name: str = "start_date"  # activity attribute name
    direction: str = "asc"          # "asc" | "desc"


@dataclass
class GroupSortConfig:
    """
    Complete Group & Sort configuration.
    Passed to ActivityTreeModel.set_config() to rebuild the tree display.
    """
    group_levels: List[GroupLevel] = field(default_factory=list)
    sort_fields: List[SortField] = field(default_factory=list)
    show_group_totals: bool = True
    show_grand_totals: bool = False
    show_summaries_only: bool = False
    hide_if_empty: bool = True
    sort_bands_alphabetically: bool = False

    def copy(self) -> "GroupSortConfig":
        """Return a deep copy — used by the dialog to implement Cancel."""
        import copy
        return copy.deepcopy(self)


# ═══════════════════════════════════════════════════════════════════════════
#  DEFAULT CONFIG FACTORY
# ═══════════════════════════════════════════════════════════════════════════

def create_default_config(max_wbs_depth: int = 8) -> GroupSortConfig:
    """
    Build the standard P6 default Group & Sort configuration.

    Creates one GroupLevel per WBS depth, from level 1 up to max_wbs_depth,
    using the reverse-engineered P6 Professional default colors.

    Args:
        max_wbs_depth:  How many WBS levels to generate.  Pass the actual
                        deepest level found in the loaded XER so the dialog
                        shows exactly as many rows as are meaningful.
                        Defaults to 8 (shown when no file is loaded).
    """
    # Level 0 is the project root band — always use a fixed style but it is
    # NOT shown as a user-editable row in the dialog (it can't be reordered
    # or deleted; it's controlled by the project name row).
    levels = []
    for i in range(1, max(1, max_wbs_depth) + 1):
        bg, text, size, bold = _default_style_for_level(i)
        levels.append(GroupLevel(
            field_kind="wbs",
            field_name="WBS",
            level_index=i,
            indent=True,
            to_level="All",
            font_family="Arial",
            font_size=size,
            font_bold=bold,
            text_color=text,
            bg_color=bg,
            show_title=False,
            show_id_code=False,
            show_name=True,
            page_break=False,
        ))

    return GroupSortConfig(
        group_levels=levels,
        sort_fields=[
            SortField("start_date", "asc"),
            SortField("task_code",  "asc"),
        ],
        show_group_totals=True,
        show_grand_totals=False,
        show_summaries_only=False,
        hide_if_empty=True,
        sort_bands_alphabetically=False,
    )


def extend_config_to_depth(config: GroupSortConfig, max_wbs_depth: int) -> GroupSortConfig:
    """
    Ensure the config has at least max_wbs_depth GroupLevel entries.
    Appends default-styled levels for any missing depths.
    Called when a new XER is loaded with deeper WBS than the stored config.
    """
    existing_indices = {gl.level_index for gl in config.group_levels}
    for i in range(1, max_wbs_depth + 1):
        if i not in existing_indices:
            bg, text, size, bold = _default_style_for_level(i)
            config.group_levels.append(GroupLevel(
                field_kind="wbs",
                field_name="WBS",
                level_index=i,
                indent=True,
                to_level="All",
                font_family="Arial",
                font_size=size,
                font_bold=bold,
                text_color=text,
                bg_color=bg,
                show_title=False,
                show_id_code=False,
                show_name=True,
                page_break=False,
            ))
    # Re-sort by level_index so the tree model gets them in order
    config.group_levels.sort(key=lambda gl: gl.level_index)
    return config
