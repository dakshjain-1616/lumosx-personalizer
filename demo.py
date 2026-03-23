"""
demo.py — Runnable demo for LumosX-Personalizer.

Runs in mock mode (no API keys required). Generates three personalized video
intros locally using FFmpeg/Pillow and prints the results to stdout.

Usage:
    python demo.py
"""
import os
import sys

# Force mock mode so the demo always works without real credentials.
os.environ.setdefault("MOCK_MODE", "true")

from lumosx_personalizer.personalizer import create_personalized_intro


DEMO_CASES = [
    {"name": "John",  "interest": "Artificial Intelligence", "style": "energetic"},
    {"name": "Sarah", "interest": "Music Production",        "style": "friendly"},
    {"name": "Alex",  "interest": "Photography",             "style": "professional"},
]


def run_demo() -> int:
    """Run the demo and return the number of errors."""
    print("=" * 60)
    print("  LumosX-Personalizer — Demo")
    print("  Running in MOCK mode (local video generation, no API keys needed)")
    print("=" * 60)

    errors = 0
    for idx, case in enumerate(DEMO_CASES, 1):
        print(f"\n[{idx}/{len(DEMO_CASES)}] Generating intro for {case['name']!r} ...")

        messages: list = []

        def progress(msg: str, _store: list = messages) -> None:
            _store.append(msg)
            print(f"    • {msg}")

        try:
            result = create_personalized_intro(
                name=case["name"],
                interest=case["interest"],
                style=case["style"],
                progress_cb=progress,
            )
            print(f"  Script  : {result.script}")
            print(f"  Video   : {result.video_path}")
            print(f"  Tokens  : {result.tokens_used}  |  Time: {result.elapsed_ms:.0f}ms")
            print(f"  Mode    : {'MOCK' if result.mock else 'LIVE'}")
            print(f"  Status  : OK")
        except ValueError as exc:
            errors += 1
            print(f"  ERROR (input): {exc}", file=sys.stderr)
        except Exception as exc:
            errors += 1
            print(f"  ERROR: {exc}", file=sys.stderr)

    print("\n" + "=" * 60)
    if errors == 0:
        print(f"  All {len(DEMO_CASES)} intros generated successfully!")
        print("  Check the ./outputs/ directory for the MP4 files.")
        print("  Demo complete — LumosX-Personalizer is working correctly.")
    else:
        print(f"  {len(DEMO_CASES) - errors}/{len(DEMO_CASES)} intros succeeded, {errors} failed.")
    print("=" * 60)
    return errors


if __name__ == "__main__":
    sys.exit(run_demo())
