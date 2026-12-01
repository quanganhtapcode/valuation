"""Clean expendable caches and alert on root filesystem capacity."""
import argparse
import json
import os
import shutil
import stat
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / 'runtime' / 'vps_storage_alert.json'
PROFILES = ('valuation-perf-chrome', 'valuation-lcp-browser',
            'stock-lcp-chromium', 'stock-history-chromium',
            'valuation-lcp-browser-current')

NEXT_CACHE_LIMIT_BYTES = 256 * 1024**2
NEXT_CACHE_IDLE_SECONDS = 15 * 60
NEXT_BUILD_CACHES = ('cache/webpack', 'cache/turbopack', 'cache/swc', 'dev/cache')


def _next_running(frontend: Path) -> bool:
    for process in Path('/proc').iterdir():
        if not process.name.isdigit():
            continue
        try:
            command = (process / 'comm').read_text().strip()
            if (command.startswith(('next', 'node', 'npm'))
                    and (process / 'cwd').readlink().is_relative_to(frontend)):
                return True
        except OSError:
            continue
    return False


def clean_next_cache(frontend: Path) -> None:
    """Keep the VPS Next.js build cache bounded between local builds."""
    build_dir = frontend / '.next'
    caches = []
    size = 0
    newest = 0.0
    for relative in NEXT_BUILD_CACHES:
        path = build_dir / relative
        if not path.is_dir() or path.resolve() != path:
            continue
        caches.append(path)
        for folder, _, files in os.walk(path):
            directory = Path(folder)
            try:
                newest = max(newest, directory.lstat().st_mtime)
            except FileNotFoundError:
                continue
            for name in files:
                try:
                    info = (directory / name).lstat()
                except FileNotFoundError:
                    continue
                if stat.S_ISREG(info.st_mode):
                    size += info.st_blocks * 512
                newest = max(newest, info.st_mtime)

    print(f'Next.js build cache: {size / 1024**2:.1f} MiB', flush=True)
    if size <= NEXT_CACHE_LIMIT_BYTES:
        return
    if time.time() - newest < NEXT_CACHE_IDLE_SECONDS or _next_running(frontend):
        print('Next.js active or cache recently updated; retry on next timer run', flush=True)
        return

    for path in caches:
        if path.is_dir() and path.resolve() == path:
            shutil.rmtree(path)
    print(f'Cleared Next.js build cache ({size / 1024**2:.1f} MiB)', flush=True)


def clean() -> None:
    cutoff = time.time() - 7 * 86400
    for folder in ('/var/lib/snapd/cache', '/var/cache/apt/archives'):
        for path in Path(folder).glob('*'):
            if folder == '/var/cache/apt/archives' and path.suffix != '.deb':
                continue
            if not path.is_symlink() and path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink()
                print(f'Removed cache: {path}', flush=True)
    processes = subprocess.check_output(['ps', '-eo', 'comm='], text=True)
    if any('chrom' in name.lower() for name in processes.splitlines()):
        print('Browser running; temporary profiles retained', flush=True)
        return
    for name in PROFILES:
        path = Path('/tmp/snap-private-tmp/snap.chromium/tmp') / name
        if not path.is_dir() or path.is_symlink():
            continue
        newest = path.stat().st_mtime
        for directory, _, files in os.walk(path):
            newest = max(newest, Path(directory).stat().st_mtime)
            for filename in files:
                try:
                    newest = max(newest, (Path(directory) / filename).lstat().st_mtime)
                except FileNotFoundError:
                    pass
        if newest < cutoff:
            shutil.rmtree(path)
            print(f'Removed inactive profile: {path}', flush=True)


def notify(message: str) -> None:
    from dotenv import dotenv_values
    import requests

    config = dotenv_values(ROOT / '.telegram_uptime.env')
    token = config.get('TELEGRAM_BOT_TOKEN')
    chat = config.get('TELEGRAM_CHAT_ID')
    if not token or not chat:
        raise RuntimeError('Telegram disk alert configuration missing')
    try:
        response = requests.post(
            f'https://api.telegram.org/bot{token}/sendMessage',
            data={'chat_id': chat, 'text': message}, timeout=20,
        )
        success = response.status_code == 200 and response.json().get('ok') is True
    except (requests.RequestException, ValueError):
        raise RuntimeError('Telegram disk alert delivery failed') from None
    if not success:
        raise RuntimeError('Telegram disk alert rejected')


def monitor() -> None:
    stats = os.statvfs('/')
    used = (stats.f_blocks - stats.f_bfree) * stats.f_frsize
    available = stats.f_bavail * stats.f_frsize
    percent = used * 100 / (used + available)
    level = 90 if percent >= 90 else 80 if percent >= 80 else 0
    print(f'Root disk: {percent:.1f}% used, {available / 1024**3:.2f} GiB available', flush=True)
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = time.time()
    if level != state.get('level', 0) or (level and now - state.get('sent_at', 0) >= 86400):
        label = 'KHẨN' if level == 90 else 'CẢNH BÁO' if level else 'ĐÃ PHỤC HỒI'
        notify(f'[{label}] Dung lượng VPS {os.uname().nodename}\n'
               f'Ổ / dùng {percent:.1f}%, còn {available / 1024**3:.2f} GiB.\n'
               'Ngưỡng cảnh báo: 80% / 90%.')
        state = {'level': level, 'sent_at': now}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    temporary = STATE.with_suffix('.tmp')
    temporary.write_text(json.dumps(state))
    temporary.replace(STATE)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = {
        'clean': clean,
        'clean-next': lambda: clean_next_cache(ROOT / 'frontend-next'),
        'monitor': monitor,
    }
    parser.add_argument('action', choices=actions)
    args = parser.parse_args()
    actions[args.action]()
