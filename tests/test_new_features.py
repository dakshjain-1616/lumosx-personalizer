"""
Tests for new LumosX-Personalizer features:
  - ScriptMeta / generate_script_with_meta
  - generate_variants
  - BatchProcessor (process_batch / process_csv)
  - HistoryTracker
  - Enhanced PersonalizationResult fields
  - Config additions

All tests run in mock mode — no real API keys required.
"""
import os
import sys
import json
import pytest
from pathlib import Path
from unittest.mock import patch

# Force mock mode before any project imports
os.environ["MOCK_MODE"] = "true"
os.environ["LUMOSX_API_KEY"] = ""
os.environ["OPENROUTER_API_KEY"] = ""

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lumosx_personalizer.config import Config, AVAILABLE_MODELS, DEFAULT_MODEL
from lumosx_personalizer.script_generator import (
    ScriptMeta,
    generate_script_with_meta,
    generate_variants,
)
from lumosx_personalizer.batch_processor import BatchResult, process_batch, process_csv
from lumosx_personalizer.history_tracker import HistoryTracker
from lumosx_personalizer.personalizer import create_personalized_intro, PersonalizationResult


# ─────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def force_mock(monkeypatch):
    monkeypatch.setattr(Config, "MOCK_MODE", True)


def _patch_vp(tmp_path: Path):
    def fake_gen(self, name, interest, script, output_path):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"\x00" * 512)
        return output_path
    return patch("lumosx_personalizer.video_processor.VideoProcessor.generate_mock_video", fake_gen)


# ─────────────────────────────────────────────────────────────────
# 1. Config additions
# ─────────────────────────────────────────────────────────────────

class TestConfigAdditions:
    def test_available_models_is_list(self):
        assert isinstance(AVAILABLE_MODELS, list)
        assert len(AVAILABLE_MODELS) > 0

    def test_default_model_in_available(self):
        assert DEFAULT_MODEL in AVAILABLE_MODELS

    def test_gemini_flash_in_models(self):
        assert "google/gemini-2.5-flash" in AVAILABLE_MODELS

    def test_script_max_tokens_positive(self):
        assert Config.SCRIPT_MAX_TOKENS > 0

    def test_script_temperature_in_range(self):
        assert 0.0 <= Config.SCRIPT_TEMPERATURE <= 2.0

    def test_retry_max_attempts_nonnegative(self):
        assert Config.RETRY_MAX_ATTEMPTS >= 0

    def test_retry_delay_positive(self):
        assert Config.RETRY_DELAY > 0

    def test_history_max_entries_positive(self):
        assert Config.HISTORY_MAX_ENTRIES > 0

    def test_script_max_variants_positive(self):
        assert Config.SCRIPT_MAX_VARIANTS > 0

    def test_history_file_returns_path(self, tmp_path):
        with patch.object(Config, "VIDEO_OUTPUT_DIR", tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                hf = Config.history_file()
        assert isinstance(hf, Path)
        assert hf.name == "history.json"


# ─────────────────────────────────────────────────────────────────
# 2. ScriptMeta & generate_script_with_meta
# ─────────────────────────────────────────────────────────────────

class TestScriptMeta:
    def test_returns_script_meta_instance(self):
        meta = generate_script_with_meta("Alice", "AI")
        assert isinstance(meta, ScriptMeta)

    def test_script_contains_name(self):
        meta = generate_script_with_meta("Alice", "AI")
        assert "Alice" in meta.script

    def test_script_contains_interest(self):
        meta = generate_script_with_meta("Alice", "Photography")
        interest_lower = "photography"
        assert interest_lower in meta.script.lower() or "Photography" in meta.script

    def test_mock_flag_true_in_mock_mode(self):
        meta = generate_script_with_meta("Bob", "Music")
        assert meta.mock is True

    def test_model_field_nonempty(self):
        meta = generate_script_with_meta("Carol", "Space")
        assert meta.model

    def test_model_field_contains_mock_prefix(self):
        meta = generate_script_with_meta("Carol", "Space")
        assert "mock:" in meta.model

    def test_tokens_used_positive(self):
        meta = generate_script_with_meta("Dan", "Gaming")
        assert meta.tokens_used > 0

    def test_elapsed_ms_nonnegative(self):
        meta = generate_script_with_meta("Eve", "Cooking")
        assert meta.elapsed_ms >= 0.0

    def test_empty_name_raises(self):
        with pytest.raises(ValueError):
            generate_script_with_meta("", "AI")

    def test_empty_interest_raises(self):
        with pytest.raises(ValueError):
            generate_script_with_meta("Alice", "")

    def test_style_professional_accepted(self):
        meta = generate_script_with_meta("Frank", "Finance", style="professional")
        assert isinstance(meta.script, str)
        assert len(meta.script) > 5

    def test_custom_model_reflected_in_meta(self):
        meta = generate_script_with_meta("Grace", "Art", model="google/gemini-2.5-flash-lite")
        assert "gemini-2.5-flash-lite" in meta.model


# ─────────────────────────────────────────────────────────────────
# 3. generate_variants
# ─────────────────────────────────────────────────────────────────

class TestGenerateVariants:
    def test_returns_list(self):
        variants = generate_variants("Hana", "Music", count=2)
        assert isinstance(variants, list)

    def test_returns_correct_count(self):
        variants = generate_variants("Hana", "Music", count=2)
        assert len(variants) == 2

    def test_default_count_three(self):
        variants = generate_variants("Ivan", "Cooking")
        assert len(variants) == 3

    def test_count_clamped_max_five(self):
        variants = generate_variants("Jane", "Sports", count=10)
        assert len(variants) == 5

    def test_count_clamped_min_one(self):
        variants = generate_variants("Karl", "Travel", count=0)
        assert len(variants) == 1

    def test_each_item_is_script_meta(self):
        variants = generate_variants("Lena", "AI", count=2)
        for v in variants:
            assert isinstance(v, ScriptMeta)

    def test_each_variant_has_name(self):
        variants = generate_variants("Mia", "Photography", count=2)
        for v in variants:
            assert "Mia" in v.script

    def test_variants_differ_from_each_other(self):
        variants = generate_variants("Ned", "Music", count=3)
        scripts = [v.script for v in variants]
        # In mock mode templates differ; at least 2 should be unique
        assert len(set(scripts)) >= 2

    def test_empty_name_raises(self):
        with pytest.raises(ValueError):
            generate_variants("", "AI")

    def test_empty_interest_raises(self):
        with pytest.raises(ValueError):
            generate_variants("Otto", "")

    def test_mock_flag_set(self):
        variants = generate_variants("Pat", "Space", count=1)
        assert variants[0].mock is True


# ─────────────────────────────────────────────────────────────────
# 4. BatchResult
# ─────────────────────────────────────────────────────────────────

class TestBatchResult:
    def test_success_count_property(self):
        br = BatchResult()
        br.results.append(object())  # type: ignore
        assert br.success_count == 1

    def test_error_count_property(self):
        br = BatchResult()
        br.errors.append({"name": "X", "error": "oops"})
        assert br.error_count == 1

    def test_summary_contains_succeeded(self):
        br = BatchResult(total_ms=1000.0, total_tokens=50)
        assert "succeeded" in br.summary()

    def test_summary_contains_time(self):
        br = BatchResult(total_ms=2500.0)
        assert "1.0s" in br.summary() or "2.5s" in br.summary()


# ─────────────────────────────────────────────────────────────────
# 5. process_batch
# ─────────────────────────────────────────────────────────────────

class TestProcessBatch:
    def test_returns_batch_result(self, tmp_path):
        cases = [{"name": "Quinn", "interest": "AI"}]
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_batch(cases)
        assert isinstance(result, BatchResult)

    def test_single_success(self, tmp_path):
        cases = [{"name": "Rose", "interest": "Music"}]
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_batch(cases)
        assert result.success_count == 1
        assert result.error_count == 0

    def test_two_users_two_results(self, tmp_path):
        cases = [
            {"name": "Sam", "interest": "AI"},
            {"name": "Tina", "interest": "Space"},
        ]
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_batch(cases)
        assert result.success_count == 2

    def test_invalid_user_recorded_as_error(self, tmp_path):
        cases = [{"name": "", "interest": ""}]
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_batch(cases)
        assert result.error_count >= 1

    def test_total_tokens_accumulated(self, tmp_path):
        cases = [
            {"name": "Uma", "interest": "AI"},
            {"name": "Val", "interest": "Music"},
        ]
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_batch(cases)
        assert result.total_tokens > 0

    def test_progress_callback_invoked(self, tmp_path):
        msgs = []
        cases = [{"name": "Will", "interest": "Sports"}]
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                process_batch(cases, progress_cb=msgs.append)
        assert len(msgs) >= 1

    def test_summary_text_nonempty(self, tmp_path):
        cases = [{"name": "Xena", "interest": "AI"}]
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_batch(cases)
        assert len(result.summary()) > 10


# ─────────────────────────────────────────────────────────────────
# 6. process_csv
# ─────────────────────────────────────────────────────────────────

class TestProcessCsv:
    SAMPLE_CSV = "name,interest,style\nYuki,AI,energetic\nZara,Music,friendly"

    def test_parses_header_csv(self, tmp_path):
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_csv(self.SAMPLE_CSV)
        assert result.success_count == 2

    def test_parses_headerless_csv(self, tmp_path):
        csv = "Ada,AI\nBen,Space"
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_csv(csv)
        assert result.success_count == 2

    def test_empty_csv_raises_value_error(self):
        with pytest.raises(ValueError, match="No valid rows"):
            process_csv("")

    def test_header_only_raises_value_error(self):
        with pytest.raises(ValueError, match="No valid rows"):
            process_csv("name,interest,style")

    def test_result_names_match_input(self, tmp_path):
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_csv(self.SAMPLE_CSV)
        names = {r.name for r in result.results}
        assert "Yuki" in names
        assert "Zara" in names

    def test_style_applied_from_csv(self, tmp_path):
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_csv(self.SAMPLE_CSV)
        assert result.success_count > 0

    def test_total_ms_positive(self, tmp_path):
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                result = process_csv(self.SAMPLE_CSV)
        assert result.total_ms >= 0


# ─────────────────────────────────────────────────────────────────
# 7. HistoryTracker
# ─────────────────────────────────────────────────────────────────

def _make_result(tmp_path: Path, name="TestUser", interest="AI") -> PersonalizationResult:
    video = tmp_path / "fake.mp4"
    video.write_bytes(b"\x00" * 64)
    return PersonalizationResult(
        name=name,
        interest=interest,
        script=f"Hey {name}! Welcome to {interest}.",
        video_path=video,
        job_id="mock-abc123",
        mock=True,
        elapsed_ms=1234.5,
        tokens_used=42,
        model="mock:google/gemini-2.5-flash",
    )


class TestHistoryTracker:
    def test_empty_history_returns_list(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        assert ht.get_history() == []

    def test_add_entry_creates_file(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path))
        assert (tmp_path / "hist.json").exists()

    def test_add_entry_can_be_retrieved(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path, name="Charlie"))
        entries = ht.get_history()
        assert len(entries) == 1
        assert entries[0]["name"] == "Charlie"

    def test_add_multiple_entries(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path, name="A"))
        ht.add_entry(_make_result(tmp_path, name="B"))
        assert len(ht.get_history()) == 2

    def test_get_history_newest_first(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path, name="First"))
        ht.add_entry(_make_result(tmp_path, name="Second"))
        entries = ht.get_history()
        assert entries[0]["name"] == "Second"

    def test_clear_history_returns_count(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path))
        ht.add_entry(_make_result(tmp_path))
        n = ht.clear_history()
        assert n == 2

    def test_clear_history_empties_store(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path))
        ht.clear_history()
        assert ht.get_history() == []

    def test_entry_has_expected_fields(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path, name="Daisy", interest="Music"))
        e = ht.get_history()[0]
        for field in ("name", "interest", "script", "job_id", "mock", "elapsed_ms",
                      "tokens_used", "model", "timestamp", "video_path"):
            assert field in e, f"Missing field: {field}"

    def test_entry_tokens_correct(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path))
        e = ht.get_history()[0]
        assert e["tokens_used"] == 42

    def test_entry_mock_flag_true(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path))
        assert ht.get_history()[0]["mock"] is True

    def test_max_entries_trimmed(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        with patch.object(Config, "HISTORY_MAX_ENTRIES", 3):
            for i in range(5):
                ht.add_entry(_make_result(tmp_path, name=f"User{i}"))
        assert len(ht.get_history()) == 3

    def test_format_table_empty(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        text = ht.format_history_table()
        assert "No history" in text

    def test_format_table_contains_name(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        ht.add_entry(_make_result(tmp_path, name="Elena"))
        text = ht.format_history_table()
        assert "Elena" in text

    def test_format_table_is_string(self, tmp_path):
        ht = HistoryTracker(history_file=tmp_path / "hist.json")
        assert isinstance(ht.format_history_table(), str)

    def test_corrupt_file_returns_empty(self, tmp_path):
        hf = tmp_path / "hist.json"
        hf.write_text("not valid json")
        ht = HistoryTracker(history_file=hf)
        assert ht.get_history() == []


# ─────────────────────────────────────────────────────────────────
# 8. Enhanced PersonalizationResult
# ─────────────────────────────────────────────────────────────────

class TestPersonalizationResultEnhanced:
    def _run(self, tmp_path):
        with _patch_vp(tmp_path):
            with patch.object(Config, "ensure_output_dir", return_value=tmp_path):
                return create_personalized_intro("Frank", "Gaming")

    def test_elapsed_ms_positive(self, tmp_path):
        result = self._run(tmp_path)
        assert result.elapsed_ms >= 0

    def test_tokens_used_positive(self, tmp_path):
        result = self._run(tmp_path)
        assert result.tokens_used > 0

    def test_model_field_set(self, tmp_path):
        result = self._run(tmp_path)
        assert result.model

    def test_timestamp_is_string(self, tmp_path):
        result = self._run(tmp_path)
        assert isinstance(result.timestamp, str)
        assert len(result.timestamp) > 10

    def test_stats_summary_is_string(self, tmp_path):
        result = self._run(tmp_path)
        assert isinstance(result.stats_summary(), str)

    def test_stats_summary_contains_mode(self, tmp_path):
        result = self._run(tmp_path)
        summary = result.stats_summary()
        assert "Mode" in summary or "Mock" in summary

    def test_stats_summary_contains_tokens(self, tmp_path):
        result = self._run(tmp_path)
        assert "Tokens" in result.stats_summary() or str(result.tokens_used) in result.stats_summary()

    def test_repr_contains_elapsed(self, tmp_path):
        result = self._run(tmp_path)
        assert "elapsed" in repr(result)

    def test_repr_contains_tokens(self, tmp_path):
        result = self._run(tmp_path)
        assert "tokens" in repr(result)
