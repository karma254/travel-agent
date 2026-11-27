"""Central configuration. Never print the Settings object: it contains keys."""
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env', override=False)

def now() -> str:
    return datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(timespec='seconds')

@dataclass(frozen=True)
class Settings:
    mode: str
    data_dir: Path
    model_key: str
    model_url: str
    model_name: str
    amap_key: str
    model_timeout: float
    chat_timeout: float
    tool_timeout: float
    max_tool_calls: int
    cookie_secure: bool = False
    queue_timeout: float = 15
    engine: str = 'guarded'

    @classmethod
    def load(cls):
        folder = Path(os.getenv('DATA_DIR', 'data'))
        if not folder.is_absolute():
            folder = ROOT / folder
        obj = cls(mode=os.getenv('APP_MODE', 'demo'), data_dir=folder.resolve(),
                  model_key=os.getenv('QWEN_API_KEY', ''), model_url=os.getenv('QWEN_BASE_URL', ''),
                  model_name=os.getenv('QWEN_MODEL', 'qwen-plus'), amap_key=os.getenv('AMAP_API_KEY', ''),
                  model_timeout=float(os.getenv('MODEL_TIMEOUT', '45')),
                  chat_timeout=float(os.getenv('CHAT_TIMEOUT', '150')),
                  tool_timeout=float(os.getenv('TOOL_TIMEOUT', '25')),
                  max_tool_calls=int(os.getenv('MAX_TOOL_CALLS', '10')),
                  cookie_secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true',
                  queue_timeout=float(os.getenv('QUEUE_TIMEOUT', '15')),
                  engine=os.getenv('APP_ENGINE', 'guarded'))
        if obj.mode not in {'demo', 'live'}:
            raise ValueError('APP_MODE must be demo or live')
        if obj.engine not in {'guarded', 'baseline'}:
            raise ValueError('APP_ENGINE must be guarded or baseline')
        if min(obj.model_timeout, obj.chat_timeout, obj.tool_timeout, obj.max_tool_calls, obj.queue_timeout) <= 0:
            raise ValueError('Timeouts and limits must be positive')
        return obj

    def check_live(self):
        if self.mode == 'live' and not all([self.model_key, self.model_url, self.amap_key]):
            raise ValueError('Live mode requires QWEN_API_KEY, QWEN_BASE_URL, AMAP_API_KEY')
