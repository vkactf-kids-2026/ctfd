"""Create a GitHub-ready source archive using Git's own ignore rules."""
import argparse
import hashlib
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=root / "dist/vkactf-production.zip")
    args = parser.parse_args()
    result = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root, check=True, capture_output=True,
    )
    names = sorted(set(result.stdout.decode("utf-8").split("\0")) - {""})
    forbidden = {".git", ".data", ".venv", "node_modules", "dist", "__pycache__"}
    selected = []
    for name in names:
        path = Path(name)
        if any(part in forbidden for part in path.parts):
            continue
        if path.name == ".ctfd_secret_key" or (path.name.startswith(".env") and path.name != ".env.example"):
            raise SystemExit(f"Refusing to package secret file: {name}")
        if path.suffix in {".db", ".sqlite", ".sqlite3", ".pem", ".key", ".log"}:
            raise SystemExit(f"Refusing to package runtime/private file: {name}")
        if (root / path).is_file():
            selected.append(name)
    if "LICENSE" not in selected or "compose.production.yml" not in selected:
        raise SystemExit("Required release files are missing from the Git file list")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.output, "w", compression=ZIP_DEFLATED) as archive:
        for name in selected:
            archive.write(root / name, arcname=name)
    checksum = hashlib.sha256(args.output.read_bytes()).hexdigest()
    args.output.with_suffix(".zip.sha256").write_text(
        f"{checksum}  {args.output.name}\n", encoding="ascii",
    )
    print(f"Created {args.output} ({len(selected)} files)")
    print(f"SHA256: {checksum}")


if __name__ == "__main__":
    main()
