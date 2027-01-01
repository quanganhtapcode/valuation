"""Run a file-building process with hard limits, so it can never slow down or stop the website."""

from __future__ import annotations

import os
import shutil
from functools import lru_cache
from pathlib import Path

KEEP_FREE = 5 * 1024 ** 3  # bytes of disk the website and its databases need


@lru_cache(maxsize=1)
def _has_systemd() -> bool:
    return os.geteuid() == 0 and Path("/run/systemd/system").is_dir() and shutil.which("systemd-run") is not None


def capped(command: list[str], *, memory: str, cores: float, seconds: int = 0) -> list[str]:
    """The command in a control group of its own, inside the three cores all background work shares.

    Linux ends only this group when it needs more memory. It also outlives a restart of the website.
    """
    if not _has_systemd():
        return command
    limits = [f"MemoryMax={memory}", "MemorySwapMax=0", f"CPUQuota={cores * 100:.0f}%", "CPUWeight=20"]
    if seconds:
        limits.append(f"RuntimeMaxSec={seconds}")
    return [shutil.which("systemd-run"), "--scope", "--quiet", "--collect", "--slice=valuation.slice",
            *(part for limit in limits for part in ("-p", limit)), "--", *command]


def disk_full(folder: Path) -> bool:
    return shutil.disk_usage(folder).free < KEEP_FREE
