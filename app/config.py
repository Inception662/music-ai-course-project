from pathlib import Path


APP_TITLE = "NeuroMusic Mirror"
APP_SUBTITLE = "音乐情感与氛围的理解、解释与重构系统"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEMO_INPUT_DIR = DATA_DIR / "demo_inputs"
DEMO_OUTPUT_DIR = DATA_DIR / "demo_outputs"
CACHE_DIR = DATA_DIR / "cache"
PRESENTATION_ASSETS_DIR = DATA_DIR / "presentation_assets"

SUPPORTED_AUDIO_TYPES = ["wav", "mp3", "ogg", "m4a"]

EMOTION_OPTIONS = ["悲伤", "欢快", "平静", "紧张", "梦幻", "治愈", "史诗"]
STYLE_OPTIONS = ["钢琴抒情", "电子氛围", "电影配乐", "流行", "Lo-fi", "古典"]
ATMOSPHERE_OPTIONS = ["雨夜感", "回忆感", "电影感", "清晨感", "孤独感", "悬疑感"]
