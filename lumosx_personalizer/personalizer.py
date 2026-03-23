"""High-level personalizer: orchestrates script generation + video creation."""
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Callable

from .config import Config
from .script_generator import generate_script_with_meta
from .lumosx_client import LumosXClient, LumosXError


class PersonalizationResult:
    """Returned from a successful personalization run."""

    def __init__(
        self,
        name: str,
        interest: str,
        script: str,
        video_path: Path,
        job_id: str,
        mock: bool,
        elapsed_ms: float = 0.0,
        tokens_used: int = 0,
        model: str = "",
        timestamp: str = "",
    ):
        self.name = name
        self.interest = interest
        self.script = script
        self.video_path = video_path
        self.job_id = job_id
        self.mock = mock
        self.elapsed_ms = elapsed_ms
        self.tokens_used = tokens_used
        self.model = model
        self.timestamp = timestamp or datetime.now(timezone.utc).isoformat()

    def __repr__(self) -> str:
        mode = "MOCK" if self.mock else "LIVE"
        return (
            f"PersonalizationResult({mode}, name={self.name!r}, "
            f"interest={self.interest!r}, video={self.video_path}, "
            f"elapsed={self.elapsed_ms:.0f}ms, tokens={self.tokens_used})"
        )

    def stats_summary(self) -> str:
        """Human-readable stats string for display in the UI."""
        mode = "Mock (local)" if self.mock else "Live (API)"
        return (
            f"Mode:      {mode}\n"
            f"Model:     {self.model or 'N/A'}\n"
            f"Tokens:    {self.tokens_used}\n"
            f"Time:      {self.elapsed_ms / 1000:.1f}s\n"
            f"Job ID:    {self.job_id}\n"
            f"Timestamp: {self.timestamp}"
        )


def create_personalized_intro(
    name: str,
    interest: str,
    style: str = "energetic",
    template_id: Optional[str] = None,
    model: Optional[str] = None,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> PersonalizationResult:
    """
    End-to-end pipeline: generate script → request video → download.

    Args:
        name: Viewer's name (required).
        interest: Viewer's primary interest (required).
        style: Script tone (energetic / professional / friendly / inspiring / humorous).
        template_id: LumosX template identifier.
        model: OpenRouter model ID override.
        progress_cb: Optional callback(message) for status updates.

    Returns:
        PersonalizationResult with video_path pointing to the MP4.

    Raises:
        ValueError: If name or interest is empty.
        LumosXError: If video generation fails.
    """
    name = (name or "").strip()
    interest = (interest or "").strip()

    if not name:
        raise ValueError("Name is required. Please enter your name.")
    if not interest:
        raise ValueError("Interest is required. Please enter an interest or topic.")

    pipeline_start = time.perf_counter()

    def notify(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)

    notify("Generating personalized script...")
    script_meta = generate_script_with_meta(
        name=name, interest=interest, style=style, model=model
    )

    notify(
        f"Script ready ({script_meta.tokens_used} tokens, "
        f"{script_meta.elapsed_ms:.0f}ms)."
    )

    notify("Submitting video generation job...")
    client = LumosXClient()
    job = client.create_video(
        script=script_meta.script,
        name=name,
        interest=interest,
        template_id=template_id or Config.LUMOSX_TEMPLATE_ID,
        resolution=Config.VIDEO_RESOLUTION,
        duration=Config.VIDEO_DURATION,
    )
    job_id: str = job["job_id"]

    notify(f"Job {job_id} submitted. Waiting for video...")
    video_url = client.wait_for_video(job_id)

    output_dir = Config.ensure_output_dir()
    safe_name = name.lower().replace(" ", "_")
    output_path = output_dir / f"{safe_name}_{uuid.uuid4().hex[:6]}.mp4"

    notify("Downloading video...")
    client.download_video(video_url, output_path)

    total_ms = (time.perf_counter() - pipeline_start) * 1000
    notify(f"Done! Total time: {total_ms / 1000:.1f}s")

    result = PersonalizationResult(
        name=name,
        interest=interest,
        script=script_meta.script,
        video_path=output_path,
        job_id=job_id,
        mock=Config.MOCK_MODE,
        elapsed_ms=total_ms,
        tokens_used=script_meta.tokens_used,
        model=script_meta.model,
    )

    # Best-effort history save — never fails the pipeline
    try:
        from .history_tracker import HistoryTracker
        HistoryTracker().add_entry(result)
    except Exception:
        pass

    return result
