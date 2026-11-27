import hashlib
import re
from pathlib import Path
from uuid import UUID
from app.config import Settings

def valid_uuid(value: str) -> str:
    return str(UUID(value))

def safe_title(title: str) -> str:
    if not title.strip() or len(title) > 80 or any(c in title for c in '/\\:\x00\r\n'):
        raise ValueError('标题须为1到80字，不能包含路径、换行或冒号')
    return re.sub(r'[<>"|?*\x00-\x1f]', '_', title.strip()).rstrip('. ')

def save_report(session_id: str, title: str, content: str, data_dir: Path | None = None):
    sid = valid_uuid(session_id)
    title = safe_title(title)
    if not title or not content.strip() or len(content.encode('utf-8')) > 100_000:
        raise ValueError('内容为空或超过100KB')
    # A deterministic ID makes repeated identical exports idempotent.
    fid = hashlib.sha256((title + '\n' + content).encode()).hexdigest()[:32]
    folder = (data_dir or Settings.load().data_dir) / 'exports' / sid
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (fid + '.md')
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        stream.write('# ' + title + '\n\n' + content)
    return {'file_id': fid, 'filename': title + '.md'}

def report_path(data_dir: Path, session_id: str, file_id: str):
    sid = valid_uuid(session_id)
    if not re.fullmatch(r'[0-9a-f]{32}', file_id):
        raise ValueError('无效文件编号')
    return data_dir / 'exports' / sid / (file_id + '.md')
