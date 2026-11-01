"""Generate deployment secrets without printing them or overwriting an existing file."""
import argparse
import os
import re
import secrets
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", required=True, help="Public DNS name, without https://")
    parser.add_argument("--output", type=Path, default=Path(".env"))
    args = parser.parse_args()
    domain = args.domain.lower().strip()
    if not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain):
        parser.error("Use a public DNS name such as ctf.example.com, without a scheme or path")
    values = {
        "CTF_DOMAIN": domain,
        "CTF_SECRET_KEY": secrets.token_hex(32),
        "CTF_DB_PASSWORD": secrets.token_hex(32),
        "CTF_DB_ROOT_PASSWORD": secrets.token_hex(32),
        "CTF_WORKERS": "2",
    }
    try:
        fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        parser.error(f"{args.output} already exists; it was not changed")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output:
        output.write("".join(f"{key}={value}\n" for key, value in values.items()))
    print(f"Created {args.output}. Keep this file private and back it up.")


if __name__ == "__main__":
    main()
