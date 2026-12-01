"""Подготовить прошивку для VPS или записать ключ провайдера."""
import argparse
import getpass
from ipaddress import IPv4Address
import os
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def private_write(path, value):
    tmp = path.with_name("." + path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(value)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def replace_string(source, name, value):
    pattern = r'(\b' + name + r'\[\]\s*=\s*)(?:R"PEM\(.*?\)PEM"|"(?:[^"\\]|\\.)*")(?=\s*;)'
    updated, count = re.subn(pattern, lambda m: m[1] + value, source, flags=re.S)
    if count != 1:
        raise ValueError(f"Ожидалось одно объявление {name} в заголовке из AI_Pager.zip.")
    return updated


def prepare(args):
    host = args.host.lower()
    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    try:
        IPv4Address(host)
    except ValueError:
        if len(host) > 253 or not re.fullmatch(rf'(?:{label}\.)+{label}', host) or host.rsplit(".", 1)[-1].isdigit():
            raise ValueError("Укажите IPv4 или DNS-имя VPS без схемы и порта.") from None
    folder = args.firmware.resolve()
    config = folder / "config.h"
    diagnostics = folder / "diagnostics_key.h"
    old_config = config.read_text(encoding="utf-8")
    old_diag = diagnostics.read_text(encoding="utf-8")
    secret_dir = ROOT / "secrets"
    tokens = {}
    for name in ("device_token", "diagnostics_key"):
        path = secret_dir / name
        tokens[name] = path.read_text(encoding="ascii").strip() if path.exists() else secrets.token_hex(32)
        if not re.fullmatch(r"[a-f0-9]{64}", tokens[name]):
            raise ValueError(f"Проверьте файл secrets/{name}.")
    updated = replace_string(old_config, "SERVER_URL", f'"http://{host}:8787/ask"')
    updated = replace_string(updated, "ROOT_CA", '""')
    updated = replace_string(updated, "DEVICE_TOKEN", '"' + tokens["device_token"] + '"')
    updated_diag = replace_string(old_diag, "DIAGNOSTICS_KEY", '"' + tokens["diagnostics_key"] + '"')
    env = ROOT / ".env"
    settings = env.read_text(encoding="utf-8") if env.exists() else "PAGER_MODE=mock\nPAGER_PROVIDER=routerai\n"
    settings = re.sub(r"(?m)^PAGER_DOMAIN=.*\n?", "", settings)
    secret_dir.mkdir(mode=0o700, exist_ok=True)
    (ROOT / "logs").mkdir(mode=0o700, exist_ok=True)
    for name, token in tokens.items():
        path = secret_dir / name
        if not path.exists():
            private_write(path, token + "\n")
    if not (secret_dir / "api_key").exists():
        private_write(secret_dir / "api_key", "")
    for path, previous, new in ((config, old_config, updated), (diagnostics, old_diag, updated_diag)):
        backup = path.with_name(path.name + ".before-vps")
        if new != previous:
            if not backup.exists():
                private_write(backup, previous)
            private_write(path, new)
    private_write(env, settings)
    print(f"Прошивка настроена на http://{host}:8787/ask. Резервные копии в папке скетча.")


def api_key(args):
    path = ROOT / "secrets" / "api_key"
    if not path.is_file() or not sys.stdin.isatty():
        raise ValueError("Сначала выполните prepare. Команда требует интерактивный терминал.")
    secret = getpass.getpass(f"Ключ {args.provider} (ввод скрыт): ").strip()
    if not secret or not all(33 <= ord(c) <= 126 for c in secret):
        raise ValueError("Ожидается API-ключ без пробелов.")
    private_write(path, secret + "\n")

    env = ROOT / ".env"
    settings = env.read_text(encoding="utf-8") if env.exists() else ""
    settings = re.sub(r"(?m)^PAGER_MODE=.*\n?", "", settings)
    settings = re.sub(r"(?m)^PAGER_PROVIDER=.*\n?", "", settings)
    private_write(env, f"PAGER_MODE=live\nPAGER_PROVIDER={args.provider}\n" + settings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    init = commands.add_parser("prepare")
    init.add_argument("host")
    init.add_argument("firmware", type=Path)
    init.set_defaults(run=prepare)
    key = commands.add_parser("api-key")
    key.add_argument("--provider", choices=("routerai", "openai"), default="routerai")
    key.set_defaults(run=api_key)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, ValueError, EOFError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
