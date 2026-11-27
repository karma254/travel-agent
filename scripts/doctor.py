import importlib.metadata as metadata
import sys
from app.config import Settings, ROOT

print('Python:', sys.version.split()[0])
print('Root:', ROOT)
missing = []
for package in ['fastapi','uvicorn','httpx','fastmcp','langchain','langchain-openai','langgraph','python-dotenv','tzdata']:
    try:
        print(package, metadata.version(package))
    except metadata.PackageNotFoundError:
        print(package, 'MISSING')
        missing.append(package)
cfg = Settings.load()
print('Mode:', cfg.mode)
print('Engine:', cfg.engine)
for name, value in [('QWEN_API_KEY',cfg.model_key), ('QWEN_BASE_URL',cfg.model_url), ('AMAP_API_KEY',cfg.amap_key)]:
    print(name, 'configured' if value else 'not configured')
cfg.check_live()
if missing:
    raise SystemExit('Install missing dependencies in this interpreter before continuing.')
print('Configuration OK. This does not verify remote credentials or tool calling.')
