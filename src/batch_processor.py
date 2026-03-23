"""Batch video intro generation for multiple users at once."""
import csv
import io
import time
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Callable

from .personalizer import PersonalizationResult, create_personalized_intro


@dataclass
class BatchResult:
    """Aggregated results of a batch generation run."""

    results: List[PersonalizationResult] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    total_ms: float = 0.0
    total_tokens: int = 0

    @property
    def success_count(self) -> int:
        return len(self.results)

    @property
    def error_count(self) -> int:
        return len(self.errors)

    def summary(self) -> str:
        """Return a human-readable summary of the batch run."""
        lines = [
            f"Batch complete: {self.success_count} succeeded, {self.error_count} failed",
            f"Total time:     {self.total_ms / 1000:.1f}s",
            f"Total tokens:   {self.total_tokens}",
            "",
        ]
        for r in self.results:
            lines.append(f"  ✓  {r.name:<15} ({r.interest}) → {r.video_path.name}")
        for e in self.errors:
            lines.append(f"  ✗  {e.get('name', '?'):<15} — {e.get('error', 'Unknown error')}")
        return "\n".join(lines)


def process_batch(
    cases: List[Dict[str, str]],
    model: Optional[str] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> BatchResult:
    """
    Generate personalized video intros for a list of users.

    Args:
        cases: List of dicts with keys ``name``, ``interest``, and optionally ``style``.
        model: OpenRouter model ID override applied to all items.
        progress_cb: Optional status callback invoked for each step.

    Returns:
        BatchResult with per-user results and aggregate stats.
    """
    batch_result = BatchResult()
    start = time.perf_counter()
    total = len(cases)

    for i, case in enumerate(cases):
        name = case.get("name", "").strip()
        interest = case.get("interest", "").strip()
        style = (case.get("style", "") or "energetic").strip()

        if progress_cb:
            progress_cb(f"[{i + 1}/{total}] Generating intro for {name!r} ({interest})...")

        try:
            result = create_personalized_intro(
                name=name,
                interest=interest,
                style=style,
                model=model,
            )
            batch_result.results.append(result)
            batch_result.total_tokens += result.tokens_used
        except Exception as exc:
            batch_result.errors.append(
                {"name": name, "interest": interest, "error": str(exc)}
            )
            if progress_cb:
                progress_cb(f"  ✗ Error for {name!r}: {exc}")

    batch_result.total_ms = (time.perf_counter() - start) * 1000
    return batch_result


def process_csv(
    csv_text: str,
    model: Optional[str] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> BatchResult:
    """
    Parse a CSV string and run batch generation.

    Expected columns: ``name``, ``interest``, ``style`` (style is optional).
    The first row may be a header row.

    Example::

        name,interest,style
        John,AI,energetic
        Sarah,Music,friendly

    Args:
        csv_text: Raw CSV string.
        model: OpenRouter model ID override.
        progress_cb: Optional status callback.

    Returns:
        BatchResult with all results and aggregate stats.

    Raises:
        ValueError: If no valid rows are found in the CSV.
    """
    cases: List[Dict[str, str]] = []

    # Try DictReader (header-based) first
    try:
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        for row in reader:
            row_lower = {k.lower().strip(): (v or "").strip() for k, v in row.items()}
            name = row_lower.get("name", "")
            interest = row_lower.get("interest", row_lower.get("topic", ""))
            style = row_lower.get("style", "energetic") or "energetic"
            if name and interest:
                cases.append({"name": name, "interest": interest, "style": style})
    except Exception:
        pass

    # Fallback: positional parsing (name, interest[, style])
    if not cases:
        for line in csv_text.strip().splitlines():
            line = line.strip()
            if not line or line.lower().startswith("name"):
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2 and parts[0] and parts[1]:
                cases.append({
                    "name": parts[0],
                    "interest": parts[1],
                    "style": parts[2] if len(parts) > 2 else "energetic",
                })

    if not cases:
        raise ValueError(
            "No valid rows found in CSV. "
            "Expected columns: name, interest[, style]"
        )

    return process_batch(cases, model=model, progress_cb=progress_cb)
