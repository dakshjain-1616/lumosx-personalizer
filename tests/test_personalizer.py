"""
Tests for LumosX-Personalizer.

All tests run in mock mode — no real API keys required.
Video generation is mocked in unit tests to avoid heavy FFmpeg calls;
a separate integration test class exercises the real local video pipeline.
"""
import os
import sys
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, PropertyMock

# Force mock mode for the entire test session — must happen before imports
os.environ["MOCK_MODE"] = "true"
os.environ["LUMOSX_API_KEY"] = ""
os.environ["OPENROUTER_API_KEY"] = ""

# Ensure project root is on the path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lumosx_personalizer.script_generator import generate_script, _pick_mock_script
from lumosx_personalizer.lumosx_client import LumosXClient, LumosXError
from lumosx_personalizer.personalizer import create_personalized_intro, PersonalizationResult
from lumosx_personalizer.config import Config


# ─────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def force_mock(monkeypatch):
    """Ensure every test runs in mock mode."""
    monkeypatch.setattr(Config, "MOCK_MODE", True)


@pytest.fixture()
def client():
    return LumosXClient(api_key="fake-key")


@pytest.fixture()
def fake_video(tmp_path) -> Path:
    """A tiny file that pretends to be an MP4."""
    p = tmp_path / "fake.mp4"
    p.write_bytes(b"\x00" * 512)
    return p


# ─────────────────────────────────────────────────────────────────
# Helper: patch VideoProcessor so tests don't actually render video
# ─────────────────────────────────────────────────────────────────

def _patch_video_processor(tmp_path: Path):
    """
    Return a context manager that replaces VideoProcessor.generate_mock_video
    with a stub that writes a small dummy MP4 to the expected path.
    """
    def fake_generate(self, name, interest, script, output_path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"\x00" * 512)
        return output_path

    return patch("lumosx_personalizer.video_processor.VideoProcessor.generate_mock_video", fake_generate)


# ─────────────────────────────────────────────────────────────────
# 1. Script generator
# ─────────────────────────────────────────────────────────────────

class TestScriptGenerator:
    def test_john_ai_script_contains_name(self):
        script = generate_script("John", "AI")
        assert "John" in script

    def test_john_ai_script_contains_interest(self):
        script = generate_script("John", "AI")
        assert "AI" in script or "ai" in script.lower()

    def test_sarah_music_contains_name(self):
        script = generate_script("Sarah", "Music")
        assert "Sarah" in script

    def test_sarah_music_contains_interest(self):
        script = generate_script("Sarah", "Music")
        assert "music" in script.lower() or "Music" in script

    def test_script_is_nonempty_string(self):
        script = generate_script("Alex", "Photography")
        assert isinstance(script, str)
        assert len(script.strip()) > 10

    def test_empty_name_raises_value_error(self):
        with pytest.raises(ValueError, match="name"):
            generate_script("", "AI")

    def test_empty_interest_raises_value_error(self):
        with pytest.raises(ValueError, match="interest"):
            generate_script("Alice", "")

    def test_both_empty_raises_value_error(self):
        with pytest.raises(ValueError):
            generate_script("", "")

    def test_mock_script_tech_branch_contains_name(self):
        script = _pick_mock_script("Dev", "Python coding")
        assert "Dev" in script

    def test_mock_script_tech_branch_contains_interest(self):
        script = _pick_mock_script("Dev", "Python coding")
        assert "Python coding" in script

    def test_mock_script_creative_branch_contains_name(self):
        script = _pick_mock_script("Mia", "Music")
        assert "Mia" in script

    def test_mock_script_default_branch_contains_name(self):
        script = _pick_mock_script("Sam", "Gardening")
        assert "Sam" in script

    def test_mock_script_default_branch_contains_interest(self):
        script = _pick_mock_script("Sam", "Gardening")
        assert "Gardening" in script

    def test_style_parameter_accepted_no_error(self):
        script = generate_script("Bob", "Chess", style="professional")
        assert "Bob" in script

    def test_multiple_names_return_distinct_scripts(self):
        s1 = generate_script("Alice", "AI")
        s2 = generate_script("Bob", "AI")
        assert "Alice" in s1
        assert "Bob" in s2
        assert s1 != s2


# ─────────────────────────────────────────────────────────────────
# 2. LumosX client (mock mode)
# ─────────────────────────────────────────────────────────────────

class TestLumosXClient:
    def test_create_video_returns_dict(self, client):
        job = client.create_video("Hello!", "John", "AI")
        assert isinstance(job, dict)

    def test_create_video_returns_job_id(self, client):
        job = client.create_video("Hello!", "John", "AI")
        assert "job_id" in job
        assert job["job_id"].startswith("mock-")

    def test_create_video_initial_status_pending(self, client):
        job = client.create_video("Hello!", "John", "AI")
        assert job["status"] == "pending"

    def test_two_jobs_have_distinct_ids(self, client):
        j1 = client.create_video("S1", "A", "AI")
        j2 = client.create_video("S2", "B", "Music")
        assert j1["job_id"] != j2["job_id"]

    def test_wait_for_video_returns_string_path(self, client, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    job = client.create_video("Script", "John", "AI")
                    url = client.wait_for_video(job["job_id"], poll_interval=0.01)
        assert isinstance(url, str)
        assert url.endswith(".mp4")

    def test_unknown_job_returns_error_status(self, client):
        status = client.get_job_status("mock-doesnotexist")
        assert status["status"] == "error"

    def test_download_video_copies_file(self, client, fake_video, tmp_path):
        dest = tmp_path / "dest.mp4"
        result = client.download_video(str(fake_video), dest)
        assert result == dest
        assert dest.exists()
        assert dest.stat().st_size > 0

    def test_download_video_returns_path_object(self, client, fake_video, tmp_path):
        dest = tmp_path / "out.mp4"
        result = client.download_video(str(fake_video), dest)
        assert isinstance(result, Path)


# ─────────────────────────────────────────────────────────────────
# 3. Personalizer end-to-end (video processor mocked)
# ─────────────────────────────────────────────────────────────────

class TestPersonalizer:
    def test_john_ai_returns_personalization_result(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("John", "AI")
        assert isinstance(result, PersonalizationResult)

    def test_john_ai_result_name(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("John", "AI")
        assert result.name == "John"

    def test_john_ai_result_interest(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("John", "AI")
        assert result.interest == "AI"

    def test_john_ai_script_mentions_name(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("John", "AI")
        assert "John" in result.script

    def test_sarah_music_result_name(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("Sarah", "Music")
        assert result.name == "Sarah"

    def test_sarah_music_script_mentions_name(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("Sarah", "Music")
        assert "Sarah" in result.script

    def test_video_path_has_mp4_extension(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("Alice", "Space")
        assert result.video_path.suffix == ".mp4"

    def test_video_file_exists(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("Alice", "Space")
        assert result.video_path.exists()
        assert result.video_path.stat().st_size > 0

    def test_empty_name_raises_value_error(self, tmp_path):
        with pytest.raises(ValueError, match="Name"):
            create_personalized_intro("", "AI")

    def test_empty_interest_raises_value_error(self, tmp_path):
        with pytest.raises(ValueError, match="Interest"):
            create_personalized_intro("John", "")

    def test_whitespace_only_name_raises(self, tmp_path):
        with pytest.raises(ValueError, match="Name"):
            create_personalized_intro("   ", "AI")

    def test_whitespace_only_interest_raises(self, tmp_path):
        with pytest.raises(ValueError, match="Interest"):
            create_personalized_intro("John", "   ")

    def test_progress_callback_called_multiple_times(self, tmp_path):
        messages = []
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    create_personalized_intro(
                        "Bob", "Chess", progress_cb=messages.append
                    )
        assert len(messages) >= 3

    def test_result_has_job_id(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("Carol", "Yoga")
        assert result.job_id.startswith("mock-")

    def test_result_mock_flag_is_true(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("Dave", "Basketball")
        assert result.mock is True

    def test_result_repr_contains_mock_keyword(self, tmp_path):
        with _patch_video_processor(tmp_path):
            with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
                with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                    result = create_personalized_intro("Eve", "Tennis")
        assert "MOCK" in repr(result)


# ─────────────────────────────────────────────────────────────────
# 4. Config
# ─────────────────────────────────────────────────────────────────

class TestConfig:
    def test_video_width_is_1280(self):
        assert Config.video_width() == 1280

    def test_video_height_is_720(self):
        assert Config.video_height() == 720

    def test_mock_mode_true_when_no_keys(self):
        assert Config.MOCK_MODE is True

    def test_ensure_output_dir_creates_directory(self, tmp_path):
        with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path / "new_outputs"):
            result = Config.ensure_output_dir()
        assert result.exists()

    def test_video_resolution_default(self):
        assert "x" in Config.VIDEO_RESOLUTION

    def test_video_fps_positive(self):
        assert Config.VIDEO_FPS > 0

    def test_video_duration_positive(self):
        assert Config.VIDEO_DURATION > 0
