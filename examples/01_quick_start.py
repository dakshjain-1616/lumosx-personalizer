"""01_quick_start.py — Minimal working example (no API keys needed).

Generates one personalized video intro in mock/offline mode and prints
the script, video path, and basic stats.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# Force mock mode so the example works without real API credentials.
os.environ.setdefault("MOCK_MODE", "true")

from lumosx_personalizer import create_personalized_intro

result = create_personalized_intro(
    name="Alex",
    interest="Artificial Intelligence",
    style="energetic",
)

print(f"Script:  {result.script}")
print(f"Video:   {result.video_path}")
print(f"Tokens:  {result.tokens_used}")
print(f"Time:    {result.elapsed_ms:.0f}ms")
print(f"Mode:    {'MOCK' if result.mock else 'LIVE'}")
