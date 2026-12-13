"""Reproduce the pinned, non-text lookup index from a matching source checkout."""
import argparse
import base64
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / ".agents/skills/maoxuan-advisor/scripts"))
import lookup


def rebuild(source, check):
    grouped = {}
    if (source / "src").is_dir():
        source = source / "src"
    for k, row in lookup.catalog().items():
        body = (source / lookup.filename(k, row)).read_text(encoding="utf-8-sig")
        if not body.lstrip().startswith("#"):
            raise ValueError(f"{k} 缺少 Markdown 标题")
        checksum = hashlib.sha256(body.encode()).hexdigest()
        bits = base64.b64encode(lookup.make_filter(body)).decode()
        grouped.setdefault(row[0], []).append(f"{k}\t{checksum}\t{bits}\n")
    for vol, entries in sorted(grouped.items()):
        path = lookup.REFS / f"vol{vol}.idx"
        value = "".join(entries).encode("ascii")
        if check:
            if path.read_bytes() != value:
                raise SystemExit(f"{path.name} 未通过一致性验证")
        else:
            path.write_bytes(value)
        print(path.name, len(entries), len(value))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="使用固定版本原文重建离线索引")
    parser.add_argument("source", type=Path)
    parser.add_argument("--check", action="store_true", help="只比较，不写文件")
    args = parser.parse_args()
    rebuild(args.source, args.check)
