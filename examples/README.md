# Examples

Runnable scripts that demonstrate LumosX-Personalizer features.
Each script sets `MOCK_MODE=true` so no API keys are required.

Run any example from the project root:

```bash
python examples/01_quick_start.py
python examples/02_advanced_usage.py
python examples/03_custom_config.py
python examples/04_full_pipeline.py
```

## Scripts

| Script | What it demonstrates |
|--------|----------------------|
| [`01_quick_start.py`](01_quick_start.py) | Minimal working example — generate one personalized intro in ~15 lines |
| [`02_advanced_usage.py`](02_advanced_usage.py) | Script metadata, multiple style tones, variant generation, available models |
| [`03_custom_config.py`](03_custom_config.py) | Customise resolution, duration, tokens, temperature via environment variables |
| [`04_full_pipeline.py`](04_full_pipeline.py) | End-to-end workflow: single intro, batch list, CSV batch, variants, history |

## Notes

- All scripts use `sys.path.insert` to locate the package from any working directory.
- To run in live mode, set `LUMOSX_API_KEY` and `OPENROUTER_API_KEY` in your `.env`
  and remove the `os.environ["MOCK_MODE"] = "true"` line.
