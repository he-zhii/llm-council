"""Configuration for the LLM Council."""

import json
from pathlib import Path

# Default council members - list of OpenRouter model identifiers
DEFAULT_COUNCIL_MODELS = [
    "openai/gpt-5.1",
    "google/gemini-3-pro-preview",
    "anthropic/claude-sonnet-4.5",
    "x-ai/grok-4",
]

# Default chairman model - synthesizes final response
DEFAULT_CHAIRMAN_MODEL = "google/gemini-3-pro-preview"

# Default OpenRouter API endpoint
DEFAULT_API_BASE_URL = "https://openrouter.ai/api/v1"

# Data directory for conversation storage
DATA_DIR = "data/conversations"

# Settings file path (in project root)
SETTINGS_FILE = Path(__file__).parent.parent / "settings.json"


def get_settings() -> dict:
    """Get current settings from settings.json or return defaults."""
    defaults = {
        "council_models": DEFAULT_COUNCIL_MODELS,
        "chairman_model": DEFAULT_CHAIRMAN_MODEL,
        "api_key": "",
        "api_base_url": DEFAULT_API_BASE_URL,
    }
    
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                settings = json.load(f)
                return {
                    "council_models": settings.get("council_models", defaults["council_models"]),
                    "chairman_model": settings.get("chairman_model", defaults["chairman_model"]),
                    "api_key": settings.get("api_key", defaults["api_key"]),
                    "api_base_url": settings.get("api_base_url", defaults["api_base_url"]),
                }
        except (json.JSONDecodeError, IOError):
            pass
    
    return defaults


def save_settings(council_models: list, chairman_model: str, api_key: str = None, api_base_url: str = None) -> bool:
    """Save settings to settings.json."""
    try:
        # Load existing settings to preserve fields
        current = get_settings()
        
        settings = {
            "council_models": council_models,
            "chairman_model": chairman_model,
            "api_key": api_key if api_key is not None else current.get("api_key", ""),
            "api_base_url": api_base_url if api_base_url is not None else current.get("api_base_url", DEFAULT_API_BASE_URL),
        }
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)
        return True
    except IOError:
        return False


def get_api_config() -> dict:
    """Get current API configuration."""
    settings = get_settings()
    return {
        "api_key": settings.get("api_key", ""),
        "api_base_url": settings.get("api_base_url", DEFAULT_API_BASE_URL),
    }


# For backward compatibility - these now read from settings dynamically
def get_council_models() -> list:
    """Get current council models."""
    return get_settings()["council_models"]


def get_chairman_model() -> str:
    """Get current chairman model."""
    return get_settings()["chairman_model"]


# Legacy constants (kept for compatibility, but prefer using get_* functions)
COUNCIL_MODELS = DEFAULT_COUNCIL_MODELS
CHAIRMAN_MODEL = DEFAULT_CHAIRMAN_MODEL
