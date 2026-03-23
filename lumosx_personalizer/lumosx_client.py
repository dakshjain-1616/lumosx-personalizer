"""LumosX API client with mock fallback for video generation."""
import time
import uuid
import json
import requests
from pathlib import Path
from typing import Optional, Dict, Any
from .config import Config


class LumosXError(Exception):
    """Raised when the LumosX API returns an error."""


class LumosXClient:
    """
    Client for the LumosX video generation API.

    When MOCK_MODE is enabled (or no API key is set), all methods
    return mock responses so the app runs without real credentials.
    """

    BASE_URL: str = Config.LUMOSX_API_BASE_URL

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or Config.LUMOSX_API_KEY
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
        )

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    def create_video(
        self,
        script: str,
        name: str,
        interest: str,
        template_id: Optional[str] = None,
        resolution: Optional[str] = None,
        duration: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Submit a video generation job to LumosX.

        Returns a job dict with at minimum: {"job_id": str, "status": str}
        """
        if Config.MOCK_MODE:
            return self._mock_create_video(script, name, interest)

        payload = {
            "template_id": template_id or Config.LUMOSX_TEMPLATE_ID,
            "attributes": {
                "name": name,
                "interest": interest,
                "script": script,
            },
            "settings": {
                "resolution": resolution or Config.VIDEO_RESOLUTION,
                "duration": duration if duration is not None else Config.VIDEO_DURATION,
            },
        }
        resp = self.session.post(f"{self.BASE_URL}/videos", json=payload, timeout=30)
        self._raise_for_status(resp)
        return resp.json()

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Poll job status. Returns dict with 'status' and optionally 'video_url'."""
        if Config.MOCK_MODE:
            return self._mock_job_status(job_id)

        resp = self.session.get(f"{self.BASE_URL}/videos/{job_id}", timeout=15)
        self._raise_for_status(resp)
        return resp.json()

    def wait_for_video(
        self,
        job_id: str,
        poll_interval: float = 3.0,
        max_wait: float = 120.0,
    ) -> str:
        """
        Block until the video is ready and return its URL.

        Raises LumosXError on timeout or failure.
        """
        elapsed = 0.0
        while elapsed < max_wait:
            status_data = self.get_job_status(job_id)
            status = status_data.get("status", "")
            if status == "completed":
                url = status_data.get("video_url") or status_data.get("url")
                if not url:
                    raise LumosXError("Job completed but no video_url returned.")
                return url
            if status in ("failed", "error"):
                msg = status_data.get("error", "Unknown error")
                raise LumosXError(f"Video generation failed: {msg}")
            time.sleep(poll_interval)
            elapsed += poll_interval

        raise LumosXError(f"Timed out waiting for job {job_id} after {max_wait}s.")

    def download_video(self, video_url: str, output_path: Path) -> Path:
        """Download a completed video to disk."""
        if Config.MOCK_MODE:
            # In mock mode the 'url' is already a local path
            src = Path(video_url)
            if src.exists() and src != output_path:
                import shutil
                shutil.copy2(src, output_path)
            return output_path

        resp = self.session.get(video_url, stream=True, timeout=60)
        self._raise_for_status(resp)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "wb") as fh:
            for chunk in resp.iter_content(chunk_size=8192):
                fh.write(chunk)
        return output_path

    # ------------------------------------------------------------------ #
    #  Mock helpers                                                        #
    # ------------------------------------------------------------------ #

    def _mock_create_video(
        self, script: str, name: str, interest: str
    ) -> Dict[str, Any]:
        job_id = f"mock-{uuid.uuid4().hex[:8]}"
        # Store enough state so the status poller can build the video lazily
        self._mock_jobs: Dict[str, Any] = getattr(self, "_mock_jobs", {})
        self._mock_jobs[job_id] = {
            "status": "pending",
            "script": script,
            "name": name,
            "interest": interest,
        }
        return {"job_id": job_id, "status": "pending"}

    def _mock_job_status(self, job_id: str) -> Dict[str, Any]:
        from .video_processor import VideoProcessor

        self._mock_jobs = getattr(self, "_mock_jobs", {})
        if job_id not in self._mock_jobs:
            return {"status": "error", "error": f"Unknown mock job: {job_id}"}

        job = self._mock_jobs[job_id]
        if job["status"] == "pending":
            # Generate the video on first poll
            output_dir = Config.ensure_output_dir()
            output_path = output_dir / f"{job_id}.mp4"
            processor = VideoProcessor()
            processor.generate_mock_video(
                name=job["name"],
                interest=job["interest"],
                script=job["script"],
                output_path=output_path,
            )
            job["status"] = "completed"
            job["video_url"] = str(output_path)

        return {
            "status": job["status"],
            "video_url": job.get("video_url", ""),
        }

    # ------------------------------------------------------------------ #
    #  Utilities                                                           #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _raise_for_status(resp: requests.Response) -> None:
        if not resp.ok:
            try:
                detail = resp.json().get("message", resp.text)
            except Exception:
                detail = resp.text
            raise LumosXError(
                f"LumosX API error {resp.status_code}: {detail}"
            )
