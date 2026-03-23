"""02_advanced_usage.py — Script metadata, multiple styles, and variant generation.

Demonstrates:
  - generate_script_with_meta() for rich metadata (tokens, timing, model)
  - generate_variants() for producing N distinct script options
  - Different style tones (professional, friendly, inspiring)
  - Listing available OpenRouter models
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

os.environ.setdefault("MOCK_MODE", "true")

from lumosx_personalizer import (
    generate_script_with_meta,
    generate_variants,
    AVAILABLE_MODELS,
)

# ── Script with full metadata ────────────────────────────────────────────────
print("=== Script with metadata ===")
meta = generate_script_with_meta("Jordan", "Photography", style="professional")
print(f"Script:  {meta.script}")
print(f"Tokens:  {meta.tokens_used}")
print(f"Time:    {meta.elapsed_ms:.0f}ms")
print(f"Model:   {meta.model}")
print(f"Mock:    {meta.mock}")

# ── Multiple style tones ─────────────────────────────────────────────────────
print("\n=== Same interest, different styles ===")
for style in ("energetic", "friendly", "inspiring"):
    m = generate_script_with_meta("Priya", "Space Exploration", style=style)
    print(f"[{style:12s}] {m.script[:80]}...")

# ── Script variants ──────────────────────────────────────────────────────────
print("\n=== 3 script variants for Sarah (Music Production) ===")
variants = generate_variants("Sarah", "Music Production", style="friendly", count=3)
for i, v in enumerate(variants, 1):
    print(f"\nVariant {i}:")
    print(f"  {v.script}")
    print(f"  [{v.tokens_used} tokens | {v.elapsed_ms:.0f}ms]")

# ── Available models ─────────────────────────────────────────────────────────
print(f"\n=== Available models ({len(AVAILABLE_MODELS)} total) ===")
for model in AVAILABLE_MODELS:
    print(f"  {model}")
