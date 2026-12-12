"""Write SHA-256 manifest for media/ tree. Usage: py scripts/hash_media_tree.py <media_root> <manifest_out> <stats_json_out>"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: hash_media_tree.py MEDIA_ROOT MANIFEST_OUT STATS_JSON", file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    out = Path(sys.argv[2])
    stats_path = Path(sys.argv[3])
    lines: list[str] = []
    total = 0
    count = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rel = path.relative_to(root).as_posix()
        lines.append(f"{digest}  {rel}")
        total += path.stat().st_size
        count += 1
    out.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    stats_path.write_text(
        json.dumps({"file_count": count, "uncompressed_bytes": total}),
        encoding="utf-8",
    )
    print(f"MEDIA_HASH_OK count={count} bytes={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
