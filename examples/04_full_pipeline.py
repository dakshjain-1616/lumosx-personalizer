"""04_full_pipeline.py — End-to-end workflow demonstrating the full project capability.

Demonstrates:
  1. Single intro with progress tracking
  2. Batch generation from a list of users
  3. CSV batch processing
  4. Script variant generation
  5. History tracking (add, browse, clear)
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

os.environ.setdefault("MOCK_MODE", "true")

from lumosx_personalizer import (
    create_personalized_intro,
    generate_variants,
    process_batch,
    process_csv,
    HistoryTracker,
)

SEP = "=" * 60

# ── 1. Single intro with progress tracking ───────────────────────────────────
print(SEP)
print("  [1/5] Single intro with progress tracking")
print(SEP)
msgs = []
result = create_personalized_intro(
    name="Alex",
    interest="Artificial Intelligence",
    style="energetic",
    progress_cb=msgs.append,
)
for msg in msgs:
    print(f"  • {msg}")
print(f"\n  Script : {result.script}")
print(f"  Video  : {result.video_path}")
print(f"  Stats  : {result.elapsed_ms:.0f}ms | {result.tokens_used} tokens | {result.model}")

# ── 2. Batch generation from a Python list ───────────────────────────────────
print(f"\n{SEP}")
print("  [2/5] Batch generation (3 users)")
print(SEP)
batch = process_batch([
    {"name": "Sarah", "interest": "Music Production",  "style": "friendly"},
    {"name": "Jordan", "interest": "Photography",       "style": "professional"},
    {"name": "Priya",  "interest": "Space Exploration", "style": "inspiring"},
])
print(batch.summary())

# ── 3. CSV batch processing ──────────────────────────────────────────────────
print(f"\n{SEP}")
print("  [3/5] CSV batch processing")
print(SEP)
csv_data = (
    "name,interest,style\n"
    "Kim,Game Development,energetic\n"
    "Lee,Data Science,professional\n"
)
csv_batch = process_csv(csv_data)
print(csv_batch.summary())

# ── 4. Script variants ───────────────────────────────────────────────────────
print(f"\n{SEP}")
print("  [4/5] Script variants (3 options for Lee)")
print(SEP)
variants = generate_variants("Lee", "Data Science", style="professional", count=3)
for i, v in enumerate(variants, 1):
    print(f"  Variant {i}: {v.script}")

# ── 5. History tracking ──────────────────────────────────────────────────────
print(f"\n{SEP}")
print("  [5/5] Generation history")
print(SEP)
ht = HistoryTracker()
history = ht.get_history()
print(f"  Total recorded generations : {len(history)}")
if history:
    print(f"  Latest entry               : {history[0]['name']} / {history[0]['interest']}")
    print()
    print(ht.format_history_table())

print(f"\n{SEP}")
print("  Full pipeline demo complete!")
print(SEP)
