"""Session history tracker — persists generation runs to a local JSON file."""
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

from .config import Config


class HistoryTracker:
    """Loads and saves generation history to a JSON file.

    History is stored as a list of entry dicts (newest appended last).
    ``get_history()`` returns entries newest-first.
    """

    def __init__(self, history_file: Optional[Path] = None):
        self._file: Path = history_file or Config.history_file()

    # ------------------------------------------------------------------ #
    #  Private I/O                                                         #
    # ------------------------------------------------------------------ #

    def _load(self) -> List[Dict[str, Any]]:
        if not self._file.exists():
            return []
        try:
            return json.loads(self._file.read_text(encoding="utf-8"))
        except Exception:
            return []

    def _save(self, entries: List[Dict[str, Any]]) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        self._file.write_text(
            json.dumps(entries, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def add_entry(self, result) -> None:
        """Append a PersonalizationResult to history.

        Silently trims to ``Config.HISTORY_MAX_ENTRIES`` most recent entries.
        """
        entries = self._load()
        entries.append({
            "timestamp": result.timestamp,
            "name": result.name,
            "interest": result.interest,
            "script": result.script,
            "video_path": str(result.video_path),
            "job_id": result.job_id,
            "mock": result.mock,
            "elapsed_ms": round(result.elapsed_ms, 1),
            "tokens_used": result.tokens_used,
            "model": result.model,
        })
        entries = entries[-Config.HISTORY_MAX_ENTRIES:]
        self._save(entries)

    def get_history(self) -> List[Dict[str, Any]]:
        """Return all history entries, newest first."""
        return list(reversed(self._load()))

    def clear_history(self) -> int:
        """Delete all history entries.

        Returns:
            Number of entries that were cleared.
        """
        entries = self._load()
        count = len(entries)
        self._save([])
        return count

    def format_history_table(self) -> str:
        """Return a monospace-formatted table of history entries."""
        entries = self.get_history()
        if not entries:
            return "No history yet. Generate some intros first!"

        header = (
            f"{'#':<4} {'Name':<14} {'Interest':<20} "
            f"{'Tokens':>6} {'Time':>7}  {'Mode':<6}  Model"
        )
        sep = "-" * 90
        lines = [header, sep]
        for i, e in enumerate(entries, 1):
            model = e.get("model", "") or "N/A"
            # Trim long model strings
            model_display = model if len(model) <= 30 else "…" + model[-29:]
            lines.append(
                f"{i:<4} {e.get('name', ''):<14} {e.get('interest', ''):<20} "
                f"{e.get('tokens_used', 0):>6} "
                f"{e.get('elapsed_ms', 0) / 1000:>6.1f}s  "
                f"{'Mock' if e.get('mock') else 'Live':<6}  {model_display}"
            )
        return "\n".join(lines)
