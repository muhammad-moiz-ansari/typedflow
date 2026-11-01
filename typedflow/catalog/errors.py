"""Tool-level exceptions (also raised by the fault injector)."""


class ToolError(Exception):
    """Generic tool failure (also used for persistent_error faults)."""


class ToolTimeout(ToolError):
    """The tool call timed out."""


class ToolUnavailable(ToolError):
    """The tool is unavailable."""
