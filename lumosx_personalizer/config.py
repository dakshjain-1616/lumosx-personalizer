"""Configuration management for LumosX-Personalizer."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


# ─────────────────────────────────────────────────────────────────
# Available OpenRouter models (budget → premium order)
# All accessible via a single OpenRouter API key.
# ─────────────────────────────────────────────────────────────────

AVAILABLE_MODELS: list = [
    # Budget — best value
    "google/gemini-2.5-flash",
    "google/gemini-2.5-flash-lite",
    "google/gemini-2.5-flash-lite-preview-09-2025",
    "google/gemini-3-flash-preview",
    "google/gemini-3.1-flash-lite-preview",
    "xiaomi/mimo-v2-pro",
    "x-ai/grok-4-fast",
    "x-ai/grok-4.1-fast",
    # Premium — highest quality
    "google/gemini-3.1-pro-preview",
    "google/gemini-3.1-pro-preview-customtools",
    "openai/gpt-5.4",
    "openai/gpt-5.4-pro",
    "x-ai/grok-4.20-beta",
    "x-ai/grok-4.20-multi-agent-beta",
]

DEFAULT_MODEL = "google/gemini-2.5-flash"


class Config:
    # LumosX
    LUMOSX_API_KEY: str = os.getenv("LUMOSX_API_KEY", "")
    LUMOSX_API_BASE_URL: str = os.getenv("LUMOSX_API_BASE_URL", "https://api.lumosx.ai/v1")

    # OpenRouter
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
    OPENROUTER_MODEL: str = os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    OPENROUTER_BASE_URL: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

    # Script generation settings
    SCRIPT_MAX_TOKENS: int = int(os.getenv("SCRIPT_MAX_TOKENS", "200"))
    SCRIPT_TEMPERATURE: float = float(os.getenv("SCRIPT_TEMPERATURE", "0.8"))
    SCRIPT_MAX_VARIANTS: int = int(os.getenv("SCRIPT_MAX_VARIANTS", "3"))

    # Retry / resilience
    RETRY_MAX_ATTEMPTS: int = int(os.getenv("RETRY_MAX_ATTEMPTS", "2"))
    RETRY_DELAY: float = float(os.getenv("RETRY_DELAY", "1.0"))

    # Video settings
    VIDEO_OUTPUT_DIR: Path = Path(os.getenv("VIDEO_OUTPUT_DIR", "./outputs"))
    VIDEO_RESOLUTION: str = os.getenv("VIDEO_RESOLUTION", "1280x720")
    VIDEO_DURATION: int = int(os.getenv("VIDEO_DURATION", "10"))
    VIDEO_FPS: int = int(os.getenv("VIDEO_FPS", "30"))

    # History
    HISTORY_MAX_ENTRIES: int = int(os.getenv("HISTORY_MAX_ENTRIES", "50"))

    # LumosX template
    LUMOSX_TEMPLATE_ID: str = os.getenv("LUMOSX_TEMPLATE_ID", "intro_v1")

    # Gradio
    GRADIO_SERVER_PORT: int = int(os.getenv("GRADIO_SERVER_PORT", "7860"))
    GRADIO_SERVER_NAME: str = os.getenv("GRADIO_SERVER_NAME", "0.0.0.0")
    GRADIO_SHARE: bool = os.getenv("GRADIO_SHARE", "false").lower() == "true"

    # Mock mode — auto-enabled when no real keys are present
    _mock_env: str = os.getenv("MOCK_MODE", "false")
    MOCK_MODE: bool = (
        _mock_env.lower() == "true"
        or (not LUMOSX_API_KEY and not OPENROUTER_API_KEY)
    )

    @classmethod
    def video_width(cls) -> int:
        """Return the video width parsed from VIDEO_RESOLUTION (e.g. '1280x720' → 1280)."""
        return int(cls.VIDEO_RESOLUTION.split("x")[0])

    @classmethod
    def video_height(cls) -> int:
        """Return the video height parsed from VIDEO_RESOLUTION (e.g. '1280x720' → 720)."""
        return int(cls.VIDEO_RESOLUTION.split("x")[1])

    @classmethod
    def ensure_output_dir(cls) -> Path:
        """Create and return the video output directory, creating it if it doesn't exist."""
        cls.VIDEO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        return cls.VIDEO_OUTPUT_DIR

    @classmethod
    def history_file(cls) -> Path:
        """Return the path to the generation history JSON file."""
        return cls.ensure_output_dir() / "history.json"
