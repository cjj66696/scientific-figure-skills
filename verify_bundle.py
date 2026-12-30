"""Check a clean release against SHA256SUMS. Does not execute any skill."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import re
import sys

ROOT = Path(__file__).resolve().parent


def verify():
    seen = set()
    issues = []
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, sep, name = line.partition("  ")
        path = PurePosixPath(name)
        if (not sep or not re.fullmatch(r"[a-f0-9]{64}", digest) or not name or
                name != str(path) or path.is_absolute() or ".." in path.parts or
                ":" in name or "\\" in name or name.casefold() in seen):
            raise ValueError("Malformed or duplicate entry in SHA256SUMS")
        seen.add(name.casefold())
        source = ROOT / path
        if (not source.resolve().is_relative_to(ROOT) or not source.is_file()
                or sha256(source.read_bytes()).hexdigest() != digest):
            issues.append(name)
    if not seen:
        raise ValueError("Empty SHA256SUMS")
    for filename in issues:
        print(f"MISSING OR CHANGED  {filename}", file=sys.stderr)
    print(f"Verified {len(seen) - len(issues)}/{len(seen)} listed files")
    return int(bool(issues))


if __name__ == "__main__":
    try:
        raise SystemExit(verify())
    except (OSError, ValueError) as exc:
        print(f"Unable to verify the release: {exc}", file=sys.stderr)
        raise SystemExit(2)
