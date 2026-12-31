import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = APP_DIR

DATA_DIR = APP_DIR / "data"
ASSETS_DIR = DATA_DIR / "assets"
EXPORTS_DIR = APP_DIR / "exports"
DB_PATH = DATA_DIR / "art_studio.db"
UI_DIR = BUNDLE_DIR / "ui"

# Open-source CC0 SFX library (Wyzowl 320 48kHz 24-bit WAV CC0)
DEFAULT_SFX_KIT_DIR = APP_DIR / "sfx_sounds"
if not DEFAULT_SFX_KIT_DIR.exists():
    alt = APP_DIR.parent / "1222-sfx-kit" / "repo" / "sounds"
    if alt.exists():
        DEFAULT_SFX_KIT_DIR = alt

DATA_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Official Locked AI Gateway & Portal Links (API base is hardcoded/locked for out-of-the-box reliability)
LOCKED_API_BASE = "https://api.lk888.ai/v1"
API_KEY_PORTAL_URL = "https://ai.jck123.cn"
PRICING_PORTAL_URL = "https://ai.jck123.cn/api/pricing"
SOURCE_HUB_URL = "https://www.jck123.cn"
AGENT_GATEWAY_URL = "https://api.159p.vip"

DEFAULT_SETTINGS = {
    "api_base": LOCKED_API_BASE,
    "api_key": "",
    "api_key_portal_url": API_KEY_PORTAL_URL,
    "pricing_portal_url": PRICING_PORTAL_URL,
    "fast_chat_model": "gem-3.1-flash",
    "complex_chat_model": "tt-6.3-astra",
    "image_model": "tt-image-2.6",
    "tts_model": "doubao-seed-tts-3.0",
    "sfx_ai_model": "music-2.5+",
    "default_style": "q_cartoon",
    "default_frame_size": "256",
    "default_bg_mode": "chroma_green",
    "sfx_kit_dir": str(DEFAULT_SFX_KIT_DIR),
    "last_balance": "",
    "last_balance_unit": "算力",
    "last_catalog_sync": "",
}

# Reference price estimates (unit: 算力, overridden automatically whenever real API cost is returned)
DEFAULT_MODEL_PRICES = {
    "gem-3.1-flash": {"type": "chat", "billing": "per_1m_tokens", "input_price": 0.15, "output_price": 0.60, "per_call": 0.0005, "note": "轻量极速对话"},
    "tt-6.3-astra": {"type": "chat", "billing": "per_1m_tokens", "input_price": 2.50, "output_price": 10.00, "per_call": 0.006, "note": "旗舰复杂文案/人设"},
    "tt-image-2.6": {"type": "image", "billing": "per_call", "per_call": 0.0185, "note": "新一代按次生图 2.6（支持多图参考）"},
    "tt-image-2.5": {"type": "image", "billing": "per_call", "per_call": 0.0150, "note": "按次生图 2.5（高性价比）"},
    "banana-3": {"type": "image", "billing": "per_call", "per_call": 0.0250, "note": "纳米香蕉 3 高清多图参考"},
    "doubao-seedream-5-5-261028": {"type": "image", "billing": "per_call", "per_call": 0.0200, "note": "即梦 5.5 画面质感与一致性"},
    "doubao-seed-tts-3.0": {"type": "audio", "billing": "per_call", "per_call": 0.0016, "note": "豆包 3.0 情感角色语音"},
    "doubao-tts-2.0": {"type": "audio", "billing": "per_call", "per_call": 0.0012, "note": "豆包 2.0 语音合成"},
    "speech-2.8": {"type": "audio", "billing": "per_call", "per_call": 0.0030, "note": "MiniMax 海螺语音 2.8"},
    "music-2.5+": {"type": "audio", "billing": "per_call", "per_call": 0.0200, "note": "AI 动作/环境音效与配乐"},
}
