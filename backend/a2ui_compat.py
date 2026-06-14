"""
A2UI compat shim — bridges a2a-sdk 1.0 (proto-based) to a2ui-agent-sdk 0.2.4 (expects 0.3 dataclass API).

a2a-sdk 1.0 ships the legacy v0.3 protocol under `a2a.compat.v0_3.types`.
a2ui-agent-sdk 0.2.4 does `from a2a.types import DataPart, Part, TextPart` — that fails on 1.0.
We alias the v0.3 types onto `a2a.types` so a2ui-agent-sdk imports succeed.

Why we need this:
- a2a-sdk 0.3.x requires google-adk>=2.3.0 which is not on PyPI
- a2a-sdk 1.0.x is the only viable version, but uses proto-based types
- This shim is the official 0.3 compat path recommended by a2aproject/A2A README

Import this module BEFORE any a2ui-agent-sdk imports.
"""
import a2a.types as _a2a_types_mod
from a2a.compat.v0_3 import types as _v03_types

# Alias v0.3 dataclass types onto a2a.types namespace
_a2a_types_mod.DataPart = _v03_types.DataPart
_a2a_types_mod.Part = _v03_types.Part
_a2a_types_mod.TextPart = _v03_types.TextPart
_a2a_types_mod.FilePart = _v03_types.FilePart
_a2a_types_mod.Message = _v03_types.Message
_a2a_types_mod.Task = _v03_types.Task
_a2a_types_mod.TaskState = _v03_types.TaskState
_a2a_types_mod.TaskStatus = _v03_types.TaskStatus
_a2a_types_mod.Artifact = _v03_types.Artifact
_a2a_types_mod.AgentCard = _v03_types.AgentCard
_a2a_types_mod.AgentCapabilities = _v03_types.AgentCapabilities
_a2a_types_mod.AgentSkill = _v03_types.AgentSkill
_a2a_types_mod.Role = _v03_types.Role

# Module-level re-export so callers can do `from backend.a2ui_compat import DataPart`
DataPart = _v03_types.DataPart
Part = _v03_types.Part
TextPart = _v03_types.TextPart
FilePart = _v03_types.FilePart
Message = _v03_types.Message
Task = _v03_types.Task
TaskState = _v03_types.TaskState

# Export `a2a.utils` and `a2a.server.*` shims too — a2ui-agent-sdk imports these
try:
    from a2a.compat.v0_3 import utils as _v03_utils
    import a2a.utils as _a2a_utils_mod
    _a2a_utils_mod.new_agent_text_message = _v03_utils.new_agent_text_message
    _a2a_utils_mod.new_agent_parts_message = _v03_utils.new_agent_parts_message
    _a2a_utils_mod.new_task = _v03_utils.new_task
    _a2a_utils_mod.errors = _v03_utils.errors if hasattr(_v03_utils, 'errors') else None
except ImportError:
    pass  # utils not in compat, fall back to whatever a2a.types has

__all__ = [
    "DataPart", "Part", "TextPart", "FilePart", "Message",
    "Task", "TaskState", "TaskStatus", "Artifact", "AgentCard",
    "AgentCapabilities", "AgentSkill", "Role",
]
