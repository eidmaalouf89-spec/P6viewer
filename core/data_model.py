"""
P6 Viewer — Internal Data Model
Our own classes representing project data.
These are populated from PyP6XER objects but designed for the UI.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class ActivityCode:
    """A single activity code assignment (e.g., Phase = 'Gros Oeuvres')."""
    code_type_name: str    # e.g., "T17&Co-Phase Exe"
    code_value_name: str   # e.g., "Gros Oeuvres"
    code_short_name: str   # e.g., "GO"


@dataclass
class Relationship:
    """A predecessor or successor link."""
    task_id: int                    # The other activity's internal ID
    task_code: str = ""             # The other activity's code (e.g., "A42720")
    task_name: str = ""             # The other activity's name
    rel_type: str = "FS"            # FS, FF, SS, SF
    lag_days: float = 0.0           # Lag in days
    is_driving: bool = False        # Whether this is on the critical/driving path


@dataclass
class Activity:
    """One activity (task) in the schedule."""

    # Identity
    task_id: int                           # Internal system ID
    task_code: str                         # Short ID like "A42720"
    task_name: str                         # Display name
    wbs_id: int = 0                        # Which WBS this belongs to

    # Type and status
    task_type: str = "Task"                # Task, FinishMilestone, StartMilestone, WBS, LOE
    status: str = "Not Started"            # Not Started, Active, Complete
    is_milestone: bool = False
    is_critical: bool = False

    # Duration (in DAYS, converted from hours)
    original_duration: float = 0.0         # Planned duration
    actual_duration: float = 0.0           # How much has been done
    remaining_duration: float = 0.0        # How much is left
    at_complete_duration: float = 0.0      # Actual + Remaining

    # Float (in DAYS)
    total_float: Optional[float] = None
    free_float: Optional[float] = None

    # Percent complete
    physical_pct: float = 0.0
    duration_pct: float = 0.0

    # Dates
    start_date: Optional[datetime] = None         # Current start (actual or remaining)
    finish_date: Optional[datetime] = None         # Current finish (actual or remaining)
    early_start: Optional[datetime] = None
    early_finish: Optional[datetime] = None
    late_start: Optional[datetime] = None
    late_finish: Optional[datetime] = None
    actual_start: Optional[datetime] = None
    actual_finish: Optional[datetime] = None
    target_start: Optional[datetime] = None        # Planned/baseline start
    target_finish: Optional[datetime] = None       # Planned/baseline finish

    # Baseline comparison (filled when baseline is loaded)
    bl_start: Optional[datetime] = None
    bl_finish: Optional[datetime] = None
    bl_duration: Optional[float] = None
    start_variance: Optional[float] = None         # Days
    finish_variance: Optional[float] = None        # Days
    duration_variance: Optional[float] = None       # Days

    # Constraints
    constraint_type: str = ""
    constraint_date: Optional[datetime] = None

    # Activity codes assigned to this activity
    activity_codes: list = field(default_factory=list)   # List of ActivityCode

    # Relationships
    predecessors: list = field(default_factory=list)      # List of Relationship
    successors: list = field(default_factory=list)         # List of Relationship

    # Row number for display
    row_number: int = 0


@dataclass
class WBSNode:
    """One node in the Work Breakdown Structure."""

    wbs_id: int
    parent_wbs_id: Optional[int]
    wbs_short_name: str                   # Short code like "1" or "7"
    wbs_name: str                         # Full name like "TRAVAUX"
    seq_num: str = "0"

    # Computed from children
    total_activities: int = 0
    start_date: Optional[datetime] = None
    finish_date: Optional[datetime] = None
    duration_days: float = 0.0

    # Tree structure (built after loading)
    children: list = field(default_factory=list)       # List of WBSNode
    activities: list = field(default_factory=list)      # List of Activity (direct children)
    level: int = 0                                      # Depth in tree (0 = root)
    is_expanded: bool = True


@dataclass
class ProjectData:
    """All data for one loaded project."""

    # Project info
    project_name: str = ""
    project_short_name: str = ""
    project_id: int = 0

    # Key dates
    data_date: Optional[datetime] = None
    project_start: Optional[datetime] = None
    project_finish: Optional[datetime] = None

    # Baseline info
    baseline_name: str = ""
    baseline_project_id: Optional[int] = None

    # Data collections
    activities: list = field(default_factory=list)       # List of Activity
    wbs_nodes: list = field(default_factory=list)        # List of WBSNode
    wbs_root: Optional[WBSNode] = None                   # Root of WBS tree

    # Lookup maps (built after loading)
    activity_by_id: dict = field(default_factory=dict)   # task_id -> Activity
    activity_by_code: dict = field(default_factory=dict) # task_code -> Activity
    wbs_by_id: dict = field(default_factory=dict)        # wbs_id -> WBSNode

    # Activity code types available in this project
    activity_code_types: list = field(default_factory=list)  # List of code type names

    # Calendar hours per day (for duration conversion)
    hours_per_day: float = 8.0
