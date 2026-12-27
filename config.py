import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

DATA = Path(os.getenv("TTSFUZZ_DATA", ROOT / "data"))
DB_PATH = DATA / (os.getenv("DB_NAME") or "tests.db")
AUDIO_DIR = DATA / "audio"

PLACEHOLDER_MODEL = "new-sarvam-model"  # enough for mock runs; live runs need the real name
MODEL = os.getenv("TTS_MODEL") or PLACEHOLDER_MODEL
_budget = os.getenv("TOTAL_CREDIT_BUDGET") or "1000"
TOTAL_BUDGET = 1e12 if _budget.strip().lower() == "unlimited" else float(_budget)
ASR_PROVIDER = os.getenv("ASR_PROVIDER") or "mock"
CHAR_LIMIT = 500  # tags included

BASE_URL = (os.getenv("SARVAM_BASE_URL") or "https://api.sarvam.ai").rstrip("/")
MOCK_TTS_RATE = 10.0
MOCK_ASR_RATE = 29.4
# Pay-as-you-go credits per 10,000 characters. The main model's rate comes from .env.
OTHER_TTS_RATES = {}
OLD_MODEL = os.getenv("OLD_MODEL") or None  # an older model with its own voice names, for the arena
if OLD_MODEL:
    OTHER_TTS_RATES[OLD_MODEL] = float(os.getenv("OLD_MODEL_CREDITS_PER_10K_CHARS") or 30)
if os.getenv("CONTROL_MODEL"):
    OTHER_TTS_RATES[os.environ["CONTROL_MODEL"]] = float(os.environ["CONTROL_CREDITS_PER_10K_CHARS"])


def label(model):
    """Name shown on the pages. Real model IDs stay in .env."""
    names = {MODEL: "New TTS model", os.getenv("CONTROL_MODEL"): "Control model", OLD_MODEL: "Older model"}
    return names.get(model, model)


def api_key():
    key = (os.getenv("SARVAM_API_KEY") or "").strip()
    if not key or key == "your_sarvam_api_key_here":
        raise SystemExit("Set SARVAM_API_KEY in .env first.")
    if MODEL == PLACEHOLDER_MODEL:
        raise SystemExit("Set TTS_MODEL in .env first.")
    return key


def rate(name):
    """Configured credit rate, or None when blank."""
    value = (os.getenv(name) or "").strip()
    return float(value) if value else None
CHUPKE_CREDITS = float(os.getenv("CHUPKE_MAX_CREDITS") or 100)  # the game's own cap, inside TOTAL_CREDIT_BUDGET
CHUPKE_VOICE_CREDITS = float(os.getenv("CHUPKE_VOICE_MAX_CREDITS") or 180)  # for the spoken story. Every line is made once, about 15 credits for a language
