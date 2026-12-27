"""Publish validated thesis updates on the VPS without changing frontend builds."""
import argparse
import fcntl
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data" / "stock-reports"
SCRIPTS = ROOT / "frontend-next" / "scripts"


def publish(files: list[Path], fonts: list[Path] | None) -> None:
    STORE.mkdir(parents=True, exist_ok=True)
    current = STORE / "current"
    with (STORE / ".publish.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not current.exists() and files:
            raise SystemExit("Initialize with --init first")
        if current.exists() and not files and not fonts:
            raise SystemExit("Already initialized")
        staging = Path(tempfile.mkdtemp(prefix="release-", dir=STORE))
        link = STORE / (staging.name + ".next")
        try:
            shutil.copytree(current if current.exists() else ROOT / "reports", staging, dirs_exist_ok=True)
            for file in files:
                if not re.fullmatch(r"[A-Z0-9]{2,10}\.json", file.name):
                    raise ValueError(f"Unexpected thesis filename: {file.name}")
                shutil.copyfile(file, staging / "thesis" / file.name)
            env = dict(os.environ, REPORT_ASSETS=str(staging.resolve()))
            if fonts:
                subprocess.run([sys.executable, SCRIPTS / "report-fonts.py", *fonts], env=env, check=True)
            subprocess.run(["node", SCRIPTS / "check-thesis.mjs"], env=env, check=True)
            link.symlink_to(staging.name)
            link.replace(current)
        finally:
            link.unlink(missing_ok=True)
            if current.resolve() != staging.resolve():
                shutil.rmtree(staging)
        print("Published", current.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="Initialize once from the repository snapshot")
    parser.add_argument("--fonts", nargs=2, type=Path, metavar=("MANROPE", "NOTO_SC"))
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if args.init == bool(args.files or args.fonts):
        parser.error("Choose --init or provide updated JSON files and/or --fonts")
    publish(args.files, args.fonts)
