"""Runs a plan step by step with live feedback and confirmation for sensitive actions."""
from __future__ import annotations

import threading
from typing import Callable

from .planner import Plan
from .registry import ActionError, Context, Registry, Result
from ..providers.errors import Cancelled, ProviderError

Log = Callable[[str, str], None]  # (level, text) level: info|ok|warn|error
Confirm = Callable[[str], bool]   # blocks (worker thread) until the user answers


def execute(plan: Plan, reg: Registry, ctx: Context, log: Log, confirm: Confirm,
            cancel: threading.Event | None = None) -> list[Result]:
    results: list[Result] = []
    for i, step in enumerate(plan.steps, 1):
        if cancel and cancel.is_set():
            log("warn", "Cancelled; remaining steps skipped.")
            break
        action = reg.get(step.action)
        if action is None:
            log("error", f"Step {i}: unknown action.")
            continue
        log("info", f"Step {i}/{len(plan.steps)}: {action.description}")
        try:
            if action.needs_pc and not ctx.pc_control():
                raise ActionError("PC control is turned off. Enable 'Allow PC control' in Settings first.")
            args, question = dict(step.args), None
            action.validate_args(args)
            if action.prepare:
                args, question = action.prepare(args, ctx)
            elif action.sensitive:
                question = action.confirm_text(args) if action.confirm_text else f"Allow '{action.name}'?"
            if action.sensitive and question is None:
                question = f"Allow '{action.name}'?"
            if action.sensitive:
                log("warn", f"Waiting for your confirmation: {question}")
                if not confirm(question):
                    log("warn", f"Step {i} declined by you; nothing was changed.")
                    results.append(Result(False, "Declined."))
                    break
            if cancel and cancel.is_set():
                log("warn", "Cancelled; nothing was changed in this step.")
                results.append(Result(False, "Cancelled."))
                break
            if action.needs_pc and not ctx.pc_control():
                raise ActionError("PC control was turned off; this step was not performed.")
            res = action.handler(args, ctx)
            log("ok" if res.ok else "error", res.message)
            results.append(res)
            if not res.ok:
                break
        except Cancelled:
            log("warn", "Cancelled; remaining steps skipped.")
            results.append(Result(False, "Cancelled."))
            break
        except ProviderError as exc:
            log("error", exc.message)
            results.append(Result(False, exc.message))
            break
        except ActionError as exc:
            log("error", str(exc))
            results.append(Result(False, str(exc)))
            break
        except Exception:
            log("error", f"Step {i} failed unexpectedly.")
            results.append(Result(False, "Unexpected failure."))
            break
    return results
