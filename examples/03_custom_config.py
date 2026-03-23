"""03_custom_config.py — Customising behaviour via environment variables.

Demonstrates how every aspect of the pipeline can be tuned through
environment variables before importing the package. Settings include:
  - VIDEO_RESOLUTION, VIDEO_DURATION, VIDEO_FPS
  - SCRIPT_MAX_TOKENS, SCRIPT_TEMPERATURE
  - OPENROUTER_MODEL
  - HISTORY_MAX_ENTRIES
  - MOCK_MODE
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# ── Set custom configuration before importing the package ───────────────────
os.environ["MOCK_MODE"] = "true"
os.environ["VIDEO_RESOLUTION"] = "640x360"   # smaller resolution for faster mock render
os.environ["VIDEO_DURATION"] = "5"           # shorter clip
os.environ["SCRIPT_MAX_TOKENS"] = "120"      # tighter script
os.environ["SCRIPT_TEMPERATURE"] = "0.9"     # more creative output
os.environ["HISTORY_MAX_ENTRIES"] = "10"     # keep only 10 history entries

from lumosx_personalizer import Config, create_personalized_intro

# ── Print the active configuration ──────────────────────────────────────────
print("=== Active configuration ===")
print(f"  Mock mode:         {Config.MOCK_MODE}")
print(f"  Resolution:        {Config.VIDEO_RESOLUTION}  "
      f"({Config.video_width()} × {Config.video_height()})")
print(f"  Duration:          {Config.VIDEO_DURATION}s at {Config.VIDEO_FPS} fps")
print(f"  Max script tokens: {Config.SCRIPT_MAX_TOKENS}")
print(f"  Temperature:       {Config.SCRIPT_TEMPERATURE}")
print(f"  Default model:     {Config.OPENROUTER_MODEL}")
print(f"  History limit:     {Config.HISTORY_MAX_ENTRIES} entries")
print(f"  Output directory:  {Config.VIDEO_OUTPUT_DIR}")

# ── Generate with live progress callbacks ───────────────────────────────────
print("\n=== Generating intro with progress tracking ===")
result = create_personalized_intro(
    name="Kim",
    interest="Game Development",
    style="energetic",
    progress_cb=lambda msg: print(f"  • {msg}"),
)

print(f"\n=== Result ===")
print(f"  Script:  {result.script}")
print(f"  Video:   {result.video_path}")
print(result.stats_summary())
