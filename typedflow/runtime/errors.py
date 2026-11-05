"""Execution errors shared by the compiler and runtime."""


class RuntimeFailure(RuntimeError):
    """A classified execution failure; the agent converts it to a run result."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.transition_id: str | None = None
        self.failure_record = None
