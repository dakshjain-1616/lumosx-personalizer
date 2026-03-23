"""Generate personalized video intro scripts using OpenRouter LLM."""
import time
from dataclasses import dataclass
from typing import List, Optional

from openai import OpenAI

from .config import Config, AVAILABLE_MODELS


SYSTEM_PROMPT = (
    "You are a creative video script writer. Generate short, energetic, personalized "
    "video intro scripts. Keep it under 3 sentences. Make it punchy, personal, and fun."
)

SCRIPT_TEMPLATE = (
    "Write a personalized video intro script for {name}. "
    "Their main interest is {interest}. "
    "The intro should mention their name and interest naturally. "
    "Make it enthusiastic and welcoming. Max 2-3 sentences."
)

STYLE_PROMPTS = {
    "energetic": "Make it high-energy, exciting, and motivating with exclamation points.",
    "professional": "Keep it polished, concise, and authoritative.",
    "friendly": "Make it warm, approachable, and conversational.",
    "inspiring": "Make it uplifting, visionary, and emotionally resonant.",
    "humorous": "Add a light-hearted, witty touch while keeping it relevant.",
}

MOCK_SCRIPTS = {
    "default": (
        "Hey there, {name}! Welcome to an incredible journey tailored just for you. "
        "Get ready to explore the world of {interest} like never before!"
    ),
    "tech": (
        "Hello {name}! You're about to dive deep into the fascinating world of {interest}. "
        "Let's build something amazing together!"
    ),
    "creative": (
        "Welcome, {name}! Your passion for {interest} is what makes you unique. "
        "This intro was crafted just for you — let's create magic!"
    ),
}


@dataclass
class ScriptMeta:
    """Script content plus generation metadata."""
    script: str
    model: str
    tokens_used: int = 0
    elapsed_ms: float = 0.0
    mock: bool = False


def _pick_mock_script(name: str, interest: str) -> str:
    interest_lower = interest.lower()
    if any(w in interest_lower for w in ("ai", "code", "tech", "software", "data", "python")):
        template = MOCK_SCRIPTS["tech"]
    elif any(w in interest_lower for w in ("music", "art", "design", "film", "photo")):
        template = MOCK_SCRIPTS["creative"]
    else:
        template = MOCK_SCRIPTS["default"]
    return template.format(name=name, interest=interest)


def _estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token."""
    return max(1, len(text) // 4)


def generate_script(
    name: str,
    interest: str,
    style: str = "energetic",
    model: Optional[str] = None,
) -> str:
    """
    Generate a personalized video intro script.

    Args:
        name: The viewer's name.
        interest: The viewer's primary interest/topic.
        style: Script style hint (energetic, professional, friendly, inspiring, humorous).
        model: OpenRouter model ID override.

    Returns:
        A short personalized script string.
    """
    return generate_script_with_meta(
        name=name, interest=interest, style=style, model=model
    ).script


def generate_script_with_meta(
    name: str,
    interest: str,
    style: str = "energetic",
    model: Optional[str] = None,
) -> ScriptMeta:
    """
    Generate a script and return it with generation metadata.

    Returns:
        ScriptMeta with script, model, tokens_used, elapsed_ms, mock flag.

    Raises:
        ValueError: If name or interest is empty.
    """
    if not name or not name.strip():
        raise ValueError("name is required to generate a script.")
    if not interest or not interest.strip():
        raise ValueError("interest is required to generate a script.")

    active_model = model or Config.OPENROUTER_MODEL

    if Config.MOCK_MODE:
        start = time.perf_counter()
        script = _pick_mock_script(name, interest)
        elapsed_ms = (time.perf_counter() - start) * 1000
        return ScriptMeta(
            script=script,
            model=f"mock:{active_model}",
            tokens_used=_estimate_tokens(script),
            elapsed_ms=elapsed_ms,
            mock=True,
        )

    client = OpenAI(
        api_key=Config.OPENROUTER_API_KEY,
        base_url=Config.OPENROUTER_BASE_URL,
    )

    style_hint = STYLE_PROMPTS.get(style, f"Style: {style}.")
    user_prompt = SCRIPT_TEMPLATE.format(name=name, interest=interest) + f" {style_hint}"
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]

    last_exc: Exception = RuntimeError("No attempts made")
    for attempt in range(Config.RETRY_MAX_ATTEMPTS + 1):
        try:
            start = time.perf_counter()
            response = client.chat.completions.create(
                model=active_model,
                messages=messages,
                max_tokens=Config.SCRIPT_MAX_TOKENS,
                temperature=Config.SCRIPT_TEMPERATURE,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000
            tokens = (
                response.usage.total_tokens
                if response.usage
                else _estimate_tokens(response.choices[0].message.content or "")
            )
            return ScriptMeta(
                script=response.choices[0].message.content.strip(),
                model=active_model,
                tokens_used=tokens,
                elapsed_ms=elapsed_ms,
                mock=False,
            )
        except Exception as exc:
            last_exc = exc
            if attempt < Config.RETRY_MAX_ATTEMPTS:
                time.sleep(Config.RETRY_DELAY * (2 ** attempt))

    raise last_exc


def generate_variants(
    name: str,
    interest: str,
    style: str = "energetic",
    count: int = 3,
    model: Optional[str] = None,
) -> List[ScriptMeta]:
    """
    Generate multiple distinct script variants for the same user/interest.

    Args:
        name: The viewer's name.
        interest: The viewer's primary interest/topic.
        style: Script style hint.
        count: Number of variants to generate (clamped to 1–5).
        model: OpenRouter model ID override.

    Returns:
        List of ScriptMeta, one per variant.
    """
    if not name or not name.strip():
        raise ValueError("Name is required to generate script variants.")
    if not interest or not interest.strip():
        raise ValueError("Interest is required to generate script variants.")

    count = max(1, min(count, 5))
    variants: List[ScriptMeta] = []

    if Config.MOCK_MODE:
        templates = list(MOCK_SCRIPTS.values())
        for i in range(count):
            script = templates[i % len(templates)].format(name=name, interest=interest)
            variants.append(ScriptMeta(
                script=script,
                model=f"mock:{model or Config.OPENROUTER_MODEL}",
                tokens_used=_estimate_tokens(script),
                elapsed_ms=0.0,
                mock=True,
            ))
        return variants

    active_model = model or Config.OPENROUTER_MODEL
    client = OpenAI(
        api_key=Config.OPENROUTER_API_KEY,
        base_url=Config.OPENROUTER_BASE_URL,
    )

    style_hint = STYLE_PROMPTS.get(style, f"Style: {style}.")
    for i in range(count):
        temperature = min(1.0, Config.SCRIPT_TEMPERATURE + i * 0.05)
        user_prompt = (
            SCRIPT_TEMPLATE.format(name=name, interest=interest)
            + f" {style_hint}"
            + f" This is variant {i + 1} of {count} — make it distinct from other variants."
        )
        try:
            start = time.perf_counter()
            response = client.chat.completions.create(
                model=active_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=Config.SCRIPT_MAX_TOKENS,
                temperature=temperature,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000
            tokens = response.usage.total_tokens if response.usage else 0
            variants.append(ScriptMeta(
                script=response.choices[0].message.content.strip(),
                model=active_model,
                tokens_used=tokens,
                elapsed_ms=elapsed_ms,
                mock=False,
            ))
        except Exception as exc:
            variants.append(ScriptMeta(
                script=f"[Variant {i + 1} failed: {exc}]",
                model=active_model,
                tokens_used=0,
                elapsed_ms=0.0,
                mock=False,
            ))

    return variants
