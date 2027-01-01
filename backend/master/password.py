"""Set the password of the /master page. It is asked for, never shown, and saved as a hash in .env:

    .venv/bin/python -m backend.master.password

The new password works at once and signs out every open session.
"""

from __future__ import annotations

import getpass
import os
import sys

from werkzeug.security import generate_password_hash

from backend.master import auth

MIN_LENGTH = 12


def save(password: str) -> None:
    """Replace only our line of .env, keeping the file's owner-only permissions."""
    lines = auth.ENV_FILE.read_text(encoding="utf-8").splitlines() if auth.ENV_FILE.exists() else []
    lines = [line for line in lines if not line.startswith(f"{auth.ENV_NAME}=")]
    # Quoted: the hash contains $ signs.
    lines.append(f"{auth.ENV_NAME}='{generate_password_hash(password)}'")
    temporary = auth.ENV_FILE.with_name(".env.new")
    handle = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as output:
        output.write("\n".join(lines) + "\n")
    os.replace(temporary, auth.ENV_FILE)


def main() -> None:
    password = getpass.getpass(f"Mật khẩu mới (ít nhất {MIN_LENGTH} ký tự): ")
    if len(password) < MIN_LENGTH:
        sys.exit(f"Mật khẩu cần ít nhất {MIN_LENGTH} ký tự. Chưa thay đổi gì.")
    if getpass.getpass("Nhập lại mật khẩu: ") != password:
        sys.exit("Hai lần nhập không khớp. Chưa thay đổi gì.")
    save(password)
    print("Đã lưu. Mật khẩu mới dùng được ngay; mọi phiên cũ đã bị đăng xuất.")


if __name__ == "__main__":
    main()
