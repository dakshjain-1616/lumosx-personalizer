[![Try NEO in VS Code](https://img.shields.io/badge/VS%20Code-Try%20NEO-007ACC?style=for-the-badge&logo=visualstudiocode&logoColor=white)](https://marketplace.visualstudio.com/items?itemName=NeoResearchInc.heyneo)
[![Built autonomously using NEO](https://img.shields.io/badge/Built%20with-NEO%20Autonomous%20AI-blueviolet?style=flat-square)](https://heyneo.so)
[![Python](https://img.shields.io/badge/Python-3.10+-blue?style=flat-square)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-121%20passing-brightgreen?style=flat-square)](#running-tests)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

# 🌟 LumosX-Personalizer

> Built autonomously using [NEO](https://heyneo.so) — your autonomous AI Agent

**Generate hyper-personalized AI video intros in 3 lines of code.** Mix a name, an interest, and a style — get back a polished MP4. No video editing skills required.

```python
from lumosx_personalizer import generate_intro
video_path = generate_intro(name="Alex", interest="skydiving", style="energetic")
```

---

## Quick Start

No API key needed — runs in mock mode out of the box:

```bash
git clone https://github.com/dakshjain-1616/lumosx-personalizer
cd lumosx-personalizer
pip install -r requirements.txt
python demo.py
```

Launch the Gradio UI:

```bash
python app.py   # opens http://localhost:7860
```

With a real API key:

```bash
OPENROUTER_API_KEY=your_key python app.py
```

---

## Example Output

```
[1/3] Generating intro for 'John' ...
    • Generating personalized script...
    • Script ready (34 tokens, 0ms).
    • Submitting video generation job...
    • Done! Total time: 6.4s

  Script : Welcome, John! Your passion for Artificial Intelligence is what
           makes you unique. This intro was crafted just for you.
  Video  : outputs/john_10d88e.mp4
  Tokens : 34  |  Time: 6441ms
```

---

## Features

| Feature | Description |
|---|---|
| **5 script styles** | Professional, funny, energetic, inspirational, friendly |
| **Mock mode** | Generates real MP4 files locally with no API key using Pillow + FFmpeg |
| **Batch processing** | Generate 1000+ unique variants from a CSV — one command |
| **14 AI models** | Swap models via `OPENROUTER_API_KEY` + `MODEL_ID` env vars |
| **History tracking** | All generations logged with metadata |
| **Gradio UI** | Drag-and-drop web interface, deployable to HuggingFace Spaces |

---

## Usage

### Single intro

```python
from lumosx_personalizer import generate_intro

generate_intro(name="Sam", interest="robotics", style="energetic", output_file="intro.mp4")
```

### Batch from CSV

```python
from lumosx_personalizer import BatchProcessor

BatchProcessor.run("clients.csv", style="friendly", voice="female-energetic")
```

### CLI

```bash
# Run full demo (no API key)
python demo.py

# Launch Gradio web UI
python app.py
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | — | OpenRouter key. Omit to run in mock mode. |
| `MODEL_ID` | `deepseek/deepseek-chat` | LLM used for script generation |
| `OPENROUTER_BASE_URL` | `https://openrouter.ai/api/v1` | API endpoint |
| `MAX_TOKENS` | `256` | Max tokens per script generation |
| `APP_PORT` | `7860` | Gradio server port |

---

## Examples

Runnable scripts in [`examples/`](examples/):

| Script | What it shows |
|---|---|
| [`01_quick_start.py`](examples/01_quick_start.py) | Generate a single intro, inspect output |
| [`02_advanced_usage.py`](examples/02_advanced_usage.py) | Batch processing, all styles |
| [`03_custom_config.py`](examples/03_custom_config.py) | Custom models, token limits, env vars |
| [`04_full_pipeline.py`](examples/04_full_pipeline.py) | End-to-end: generate → save → report |

```bash
python examples/01_quick_start.py
```

---

## Running Tests

```bash
python -m pytest tests/ -v
# 121 passed
```

---

## Project Structure

```
lumosx-personalizer/
├── lumosx_personalizer/
│   ├── generator.py      # Script generation via LLM
│   ├── video.py          # Video rendering (mock + real)
│   ├── batch.py          # CSV batch processor
│   └── history.py        # Generation history tracker
├── examples/             # 4 runnable example scripts
├── app.py                # Gradio web UI
├── demo.py               # CLI demo, no API key needed
├── tests/                # 121 tests
└── .env.example
```

---

_Built autonomously using [NEO](https://heyneo.so) — your autonomous AI Agent_
