"""Personal capabilities with controller-owned settings and side effects."""
from __future__ import annotations

from .registry import Action, ActionError, Context, Registry, Result


def _memory(operation: str):
    def handler(args: dict, ctx: Context) -> Result:
        if ctx.memory_command is None:
            raise ActionError("Long-term memory is not available.")
        return Result(True, ctx.memory_command(operation, args))
    return handler


def _project(args: dict, ctx: Context) -> Result:
    if ctx.project_check is None:
        raise ActionError("Project assistant is not available.")
    return Result(True, ctx.project_check())


def _briefing(args: dict, ctx: Context) -> Result:
    if ctx.daily_briefing is None:
        raise ActionError("Daily briefing is not available.")
    return Result(True, ctx.daily_briefing())


def register(registry: Registry) -> None:
    registry.register(Action(
        "remember", "Store a durable user fact, preference, idea or open task locally. Never store secrets.",
        {"text": "user-provided information", "category": "fact, preference, idea or task (default fact)"},
        _memory("add"), argument_types={"text": str, "category": str}))
    registry.register(Action(
        "list_memories", "List long-term memories with IDs; optionally filter by category.",
        {"category": "optional fact/preference/idea/task"}, _memory("list"), argument_types={"category": str}))
    registry.register(Action(
        "forget_memory", "Delete exactly one long-term memory by its displayed numeric ID.",
        {"id": "memory ID"}, _memory("delete"), argument_types={"id": (int, str)}))
    registry.register(Action(
        "clear_memories", "Delete all local long-term memories, only when explicitly requested.", {},
        _memory("clear"), sensitive=True,
        confirm_text=lambda _: "Delete all long-term JARVIS memories? This cannot be undone."))
    registry.register(Action(
        "complete_task", "Mark one remembered task complete by deleting its numeric ID from open tasks.",
        {"id": "task memory ID"}, _memory("complete"), argument_types={"id": (int, str)}))
    registry.register(Action(
        "project_check", "Scan the project folder selected in Settings, run pytest and explain failures. Tests execute project code.",
        {}, _project, needs_pc=True, sensitive=True,
        confirm_text=lambda _: "Run python -m pytest in the project selected in Settings? Tests execute project code. "
                               "A bounded failure report and source excerpts may be sent to your selected AI for explanation."))
    registry.register(Action(
        "daily_briefing", "Show a read-only daily report: important inbox headers, system, changed project files and open tasks.",
        {}, _briefing))
