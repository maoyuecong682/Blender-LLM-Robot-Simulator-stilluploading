"""Read and execute the project's single unified Behavior JSON command."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_COMMAND_PATH = PROJECT_ROOT / "runtime/behavior_command.json"


class BehaviorCommandReceiver:
    """Execute each changed, valid Behavior document at most once per process."""

    def __init__(self, executor, command_path: Path = DEFAULT_COMMAND_PATH) -> None:
        self.executor = executor
        self.command_path = Path(command_path)
        self._last_revision: tuple[str, int] | None = None

    def poll(self) -> bool:
        """Apply a changed command and return whether it was executed."""
        content = self.command_path.read_bytes()
        revision = (hashlib.sha256(content).hexdigest(), self.command_path.stat().st_mtime_ns)
        if revision == self._last_revision:
            return False
        try:
            command = json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Invalid Behavior command JSON: {error}") from error
        self.executor.apply_command(command)
        self._last_revision = revision
        return True

    def register_timer(self, timer_register: Callable, *, interval: float = 0.1) -> None:
        """Poll from Blender's main thread without blocking its UI."""
        if interval <= 0:
            raise ValueError("Polling interval must be positive")

        def tick():
            try:
                self.poll()
            except FileNotFoundError:
                pass
            except Exception as error:
                print(f"[BehaviorCommand] {error}")
            return interval

        timer_register(tick, first_interval=interval)
