"""LumosX-Personalizer — main public package API."""

from .config import Config, AVAILABLE_MODELS, DEFAULT_MODEL
from .personalizer import PersonalizationResult, create_personalized_intro
from .script_generator import (
    ScriptMeta,
    generate_script,
    generate_script_with_meta,
    generate_variants,
)
from .lumosx_client import LumosXClient, LumosXError
from .batch_processor import BatchResult, process_batch, process_csv
from .history_tracker import HistoryTracker

__all__ = [
    "Config",
    "AVAILABLE_MODELS",
    "DEFAULT_MODEL",
    "PersonalizationResult",
    "create_personalized_intro",
    "ScriptMeta",
    "generate_script",
    "generate_script_with_meta",
    "generate_variants",
    "LumosXClient",
    "LumosXError",
    "BatchResult",
    "process_batch",
    "process_csv",
    "HistoryTracker",
]
