"""
LumosX-Personalizer — enhanced Gradio application.

Tabbed interface:
  • Single Intro  — streaming generation with live progress + stats
  • Script Variants — generate N distinct script options to choose from
  • Batch Generate — process a CSV of users in one click
  • History        — browse past generations
"""
import time
import uuid
import gradio as gr
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from lumosx_personalizer.config import Config, AVAILABLE_MODELS
from lumosx_personalizer.personalizer import PersonalizationResult
from lumosx_personalizer.script_generator import generate_script_with_meta, generate_variants as gen_variants
from lumosx_personalizer.batch_processor import process_csv
from lumosx_personalizer.history_tracker import HistoryTracker
from lumosx_personalizer.lumosx_client import LumosXClient


# ─────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────

STYLE_CHOICES = [
    "⚡ Energetic — high-energy and motivating",
    "💼 Professional — polished and authoritative",
    "😊 Friendly — warm and conversational",
    "✨ Inspiring — uplifting and visionary",
    "😄 Humorous — witty and light-hearted",
]

STYLE_MAP = {
    "⚡ Energetic — high-energy and motivating": "energetic",
    "💼 Professional — polished and authoritative": "professional",
    "😊 Friendly — warm and conversational": "friendly",
    "✨ Inspiring — uplifting and visionary": "inspiring",
    "😄 Humorous — witty and light-hearted": "humorous",
}

SCENARIOS = [
    {"label": "⚙️ AI Explorer",    "name": "Alex",   "interest": "Artificial Intelligence", "style": "⚡ Energetic — high-energy and motivating"},
    {"label": "🎵 Music Creator",  "name": "Sarah",  "interest": "Music Production",        "style": "😊 Friendly — warm and conversational"},
    {"label": "🚀 Space Nerd",     "name": "Priya",  "interest": "Space Exploration",       "style": "✨ Inspiring — uplifting and visionary"},
    {"label": "📸 Photographer",   "name": "Jordan", "interest": "Photography",             "style": "💼 Professional — polished and authoritative"},
    {"label": "🎮 Game Dev",       "name": "Kim",    "interest": "Game Development",        "style": "⚡ Energetic — high-energy and motivating"},
]

BATCH_CSV_DEFAULT = (
    "name,interest,style\n"
    "John,Artificial Intelligence,energetic\n"
    "Sarah,Music Production,friendly\n"
    "Alex,Photography,professional\n"
    "Priya,Space Exploration,inspiring"
)

_mode_badge = "🔴 Mock Mode (local — no API keys)" if Config.MOCK_MODE else "🟢 Live Mode (OpenRouter API)"

CSS = """
    .status-box  { font-size: 0.88rem; color: #555; }
    .stats-box   { font-size: 0.85rem; font-family: monospace;
                   background: #f4f4f8; padding: 10px; border-radius: 6px; }
    .log-box     { font-size: 0.82rem; color: #444; font-family: monospace; }
    .neo-header  { border-bottom: 1px solid #e0e0e8; margin-bottom: 12px; padding-bottom: 8px; }
    footer       { visibility: hidden }
"""


# ─────────────────────────────────────────────────────────────────
# Tab 1: Single Intro — streaming generator
# ─────────────────────────────────────────────────────────────────

def generate_intro_stream(name: str, interest: str, style_label: str, model: str):
    """
    Generator-based Gradio handler for the Single Intro tab.

    Yields (video, script, log, stats) tuples so the UI updates live while
    the script is generated and the video is rendered.
    """
    name = (name or "").strip()
    interest = (interest or "").strip()
    style = STYLE_MAP.get(style_label, "energetic")
    log: list = []

    def push(msg: str) -> str:
        log.append(msg)
        return "\n".join(log)

    if not name:
        yield None, "", push("❌ Name is required."), ""
        return
    if not interest:
        yield None, "", push("❌ Interest is required."), ""
        return

    active_model = model if model else Config.OPENROUTER_MODEL

    # ── Step 1: Generate script ──────────────────────────────────
    yield None, "", push("• Generating personalized script..."), "Working..."
    try:
        script_meta = generate_script_with_meta(
            name=name, interest=interest, style=style,
            model=None if active_model == Config.OPENROUTER_MODEL else active_model,
        )
    except Exception as exc:
        yield None, "", push(f"❌ Script generation failed: {exc}"), f"Error: {exc}"
        return

    yield (
        None,
        script_meta.script,
        push(f"• Script ready — {script_meta.tokens_used} tokens, {script_meta.elapsed_ms:.0f}ms"),
        "Submitting video job...",
    )

    # ── Step 2: Submit video job ─────────────────────────────────
    pipeline_start = time.perf_counter()
    try:
        client = LumosXClient()
        job = client.create_video(
            script=script_meta.script,
            name=name,
            interest=interest,
            template_id=Config.LUMOSX_TEMPLATE_ID,
            resolution=Config.VIDEO_RESOLUTION,
            duration=Config.VIDEO_DURATION,
        )
        job_id: str = job["job_id"]
    except Exception as exc:
        yield None, script_meta.script, push(f"❌ Job submission failed: {exc}"), f"Error: {exc}"
        return

    yield None, script_meta.script, push(f"• Job {job_id} submitted — rendering..."), "Rendering..."

    # ── Step 3: Wait + download ──────────────────────────────────
    try:
        video_url = client.wait_for_video(job_id)
        output_dir = Config.ensure_output_dir()
        safe_name = name.lower().replace(" ", "_")
        output_path = output_dir / f"{safe_name}_{uuid.uuid4().hex[:6]}.mp4"
        client.download_video(video_url, output_path)
    except Exception as exc:
        yield None, script_meta.script, push(f"❌ Video failed: {exc}"), f"Error: {exc}"
        return

    total_ms = (time.perf_counter() - pipeline_start) * 1000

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

    # Best-effort history save
    try:
        HistoryTracker().add_entry(result)
    except Exception:
        pass

    mode_note = " (Mock)" if result.mock else ""
    yield (
        str(output_path),
        result.script,
        push(f"✅ Done!  Total: {total_ms / 1000:.1f}s"),
        f"Generated successfully{mode_note}\n\n{result.stats_summary()}",
    )


# ─────────────────────────────────────────────────────────────────
# Tab 2: Script Variants
# ─────────────────────────────────────────────────────────────────

def generate_script_variants(
    name: str, interest: str, style_label: str, count: int, model: str
) -> tuple:
    """Generate N script variants and return them as formatted text + stats."""
    name = (name or "").strip()
    interest = (interest or "").strip()
    style = STYLE_MAP.get(style_label, "energetic")

    if not name:
        return "❌ Name is required.", ""
    if not interest:
        return "❌ Interest is required.", ""

    try:
        count = int(count)
        variants = gen_variants(
            name=name, interest=interest, style=style, count=count,
            model=None if model == Config.OPENROUTER_MODEL else model,
        )
    except Exception as exc:
        return f"❌ Error: {exc}", ""

    sections = []
    stats_lines = []
    for i, v in enumerate(variants, 1):
        sections.append(f"─── Variant {i} ───\n{v.script}")
        stats_lines.append(
            f"Variant {i}: {v.tokens_used} tokens  {v.elapsed_ms:.0f}ms  {v.model}"
        )

    variants_text = "\n\n".join(sections)
    stats_text = "\n".join(stats_lines)
    return variants_text, stats_text


# ─────────────────────────────────────────────────────────────────
# Tab 3: Batch Generate
# ─────────────────────────────────────────────────────────────────

def run_batch(csv_text: str, model: str) -> str:
    """Parse CSV and generate intros for all users; return summary."""
    if not (csv_text or "").strip():
        return "❌ Please enter CSV data."
    try:
        batch_result = process_csv(
            csv_text,
            model=None if model == Config.OPENROUTER_MODEL else model,
        )
        return batch_result.summary()
    except ValueError as exc:
        return f"❌ CSV error: {exc}"
    except Exception as exc:
        return f"❌ Batch failed: {exc}"


# ─────────────────────────────────────────────────────────────────
# Tab 4: History
# ─────────────────────────────────────────────────────────────────

def load_history() -> str:
    """Load and format the generation history for display."""
    try:
        return HistoryTracker().format_history_table()
    except Exception as exc:
        return f"Error loading history: {exc}"


def clear_history_fn() -> tuple:
    """Clear all history entries and return status + updated history display."""
    try:
        n = HistoryTracker().clear_history()
        return f"Cleared {n} entries.", load_history()
    except Exception as exc:
        return f"Error: {exc}", load_history()


# ─────────────────────────────────────────────────────────────────
# UI layout
# ─────────────────────────────────────────────────────────────────

with gr.Blocks(
    title="LumosX-Personalizer",
    theme=gr.themes.Soft(primary_hue="blue", secondary_hue="cyan"),
    css=CSS,
) as demo:

    # ── Header ───────────────────────────────────────────────────
    with gr.Row(elem_classes=["neo-header"]):
        gr.Markdown(
            "# ✨ LumosX-Personalizer\n"
            "**Generate hyper-personalized video intros in seconds** — powered by "
            "[LumosX](https://lumosx.ai) and OpenRouter LLMs.\n\n"
            f"**Status:** {_mode_badge} &nbsp;|&nbsp; "
            "Built autonomously by **[NEO](https://heyneo.so)** — your autonomous AI Agent"
        )

    with gr.Tabs():

        # ══════════════════════════════════════════════════════════
        # Tab 1 — Single Intro
        # ══════════════════════════════════════════════════════════
        with gr.TabItem("🎬 Single Intro"):
            with gr.Row():
                # ── Left panel: inputs ───────────────────────────
                with gr.Column(min_width=280):
                    t1_name = gr.Textbox(
                        label="Your Name", placeholder="e.g. Alex", max_lines=1
                    )
                    t1_interest = gr.Textbox(
                        label="Your Interest / Topic",
                        placeholder="e.g. Artificial Intelligence",
                        max_lines=1,
                    )

                    with gr.Accordion("Script Style", open=True):
                        t1_style = gr.Radio(
                            label="",
                            choices=STYLE_CHOICES,
                            value=STYLE_CHOICES[0],
                        )

                    with gr.Accordion("AI Model", open=False):
                        t1_model = gr.Dropdown(
                            label="",
                            choices=AVAILABLE_MODELS,
                            value=Config.OPENROUTER_MODEL,
                            info="All models require an OpenRouter API key in live mode.",
                        )

                    t1_btn = gr.Button("🚀 Generate My Intro", variant="primary")

                    with gr.Accordion("Quick Scenario Cards", open=True):
                        with gr.Row():
                            for s in SCENARIOS[:3]:
                                _s = s
                                btn = gr.Button(_s["label"], size="sm")
                                btn.click(
                                    fn=lambda c=_s: (c["name"], c["interest"], c["style"]),
                                    outputs=[t1_name, t1_interest, t1_style],
                                )
                        with gr.Row():
                            for s in SCENARIOS[3:]:
                                _s = s
                                btn = gr.Button(_s["label"], size="sm")
                                btn.click(
                                    fn=lambda c=_s: (c["name"], c["interest"], c["style"]),
                                    outputs=[t1_name, t1_interest, t1_style],
                                )

                # ── Right panel: outputs ─────────────────────────
                with gr.Column():
                    t1_video = gr.Video(label="Your Personalized Intro", height=320)
                    t1_script = gr.Textbox(
                        label="Generated Script", lines=3, interactive=False
                    )
                    with gr.Row():
                        t1_log = gr.Textbox(
                            label="Live Progress",
                            lines=4,
                            interactive=False,
                            elem_classes=["log-box"],
                        )
                        t1_stats = gr.Textbox(
                            label="Generation Stats",
                            lines=4,
                            interactive=False,
                            elem_classes=["stats-box"],
                        )

            t1_btn.click(
                fn=generate_intro_stream,
                inputs=[t1_name, t1_interest, t1_style, t1_model],
                outputs=[t1_video, t1_script, t1_log, t1_stats],
                show_progress=True,
            )

        # ══════════════════════════════════════════════════════════
        # Tab 2 — Script Variants
        # ══════════════════════════════════════════════════════════
        with gr.TabItem("📝 Script Variants"):
            gr.Markdown(
                "### Generate multiple distinct script options\n"
                "Pick the one you like best before committing to a full video render."
            )
            with gr.Row():
                with gr.Column(min_width=280):
                    t2_name = gr.Textbox(
                        label="Name", placeholder="e.g. Jordan", max_lines=1
                    )
                    t2_interest = gr.Textbox(
                        label="Interest", placeholder="e.g. Photography", max_lines=1
                    )
                    with gr.Accordion("Script Style", open=True):
                        t2_style = gr.Radio(
                            label="",
                            choices=STYLE_CHOICES,
                            value=STYLE_CHOICES[0],
                        )
                    t2_count = gr.Slider(
                        label="Number of Variants",
                        minimum=1, maximum=5, step=1, value=3,
                    )
                    with gr.Accordion("AI Model", open=False):
                        t2_model = gr.Dropdown(
                            label="",
                            choices=AVAILABLE_MODELS,
                            value=Config.OPENROUTER_MODEL,
                        )
                    t2_btn = gr.Button("📝 Generate Variants", variant="primary")

                with gr.Column():
                    t2_variants = gr.Textbox(
                        label="Script Variants",
                        lines=14,
                        interactive=False,
                        elem_classes=["stats-box"],
                    )
                    t2_stats = gr.Textbox(
                        label="Stats (tokens / time / model per variant)",
                        lines=5,
                        interactive=False,
                        elem_classes=["stats-box"],
                    )

            t2_btn.click(
                fn=generate_script_variants,
                inputs=[t2_name, t2_interest, t2_style, t2_count, t2_model],
                outputs=[t2_variants, t2_stats],
            )

        # ══════════════════════════════════════════════════════════
        # Tab 3 — Batch Generate
        # ══════════════════════════════════════════════════════════
        with gr.TabItem("⚡ Batch Generate"):
            gr.Markdown(
                "### Generate intros for multiple people at once\n"
                "Paste or edit the CSV below. Columns: `name, interest, style` "
                "(style is optional)."
            )
            with gr.Row():
                with gr.Column(min_width=280):
                    t3_csv = gr.Textbox(
                        label="CSV Input",
                        value=BATCH_CSV_DEFAULT,
                        lines=10,
                    )
                    with gr.Accordion("AI Model", open=False):
                        t3_model = gr.Dropdown(
                            label="",
                            choices=AVAILABLE_MODELS,
                            value=Config.OPENROUTER_MODEL,
                        )
                    t3_btn = gr.Button("⚡ Run Batch", variant="primary")

                with gr.Column():
                    t3_output = gr.Textbox(
                        label="Batch Results",
                        lines=16,
                        interactive=False,
                        elem_classes=["stats-box"],
                    )

            t3_btn.click(
                fn=run_batch,
                inputs=[t3_csv, t3_model],
                outputs=[t3_output],
            )

        # ══════════════════════════════════════════════════════════
        # Tab 4 — History
        # ══════════════════════════════════════════════════════════
        with gr.TabItem("📜 History"):
            gr.Markdown(
                "### Generation History\n"
                "Every successful intro is saved automatically. "
                "Newest entries appear at the top."
            )
            with gr.Row():
                t4_refresh = gr.Button("🔄 Refresh", variant="secondary")
                t4_clear = gr.Button("🗑️ Clear All", variant="stop")
            t4_status = gr.Textbox(
                label="Status", lines=1, interactive=False, elem_classes=["status-box"]
            )
            t4_history = gr.Textbox(
                label="History Log",
                value=load_history,
                lines=20,
                interactive=False,
                elem_classes=["stats-box"],
            )

            t4_refresh.click(fn=load_history, outputs=[t4_history])
            t4_clear.click(fn=clear_history_fn, outputs=[t4_status, t4_history])

    gr.Markdown(
        "---\n"
        "Built autonomously by **[NEO](https://heyneo.so)** — your autonomous AI Agent"
    )


# ─────────────────────────────────────────────────────────────────
# Launch
# ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    demo.launch(
        server_name=Config.GRADIO_SERVER_NAME,
        server_port=Config.GRADIO_SERVER_PORT,
        share=Config.GRADIO_SHARE,
    )
