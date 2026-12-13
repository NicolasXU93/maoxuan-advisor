"""Find candidate works offline and verify a short passage against pinned source files."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import re
import struct
import sys
from urllib.parse import quote
from urllib.request import urlopen

REV = "cf86018096980815a5b885dd9d7211da29fbf287"
REPO = "weiyinfu/MaoZeDongAnthology"
REFS = Path(__file__).resolve().parents[1] / "references"
KEEP = re.compile(r"[0-9A-Za-z\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002fa1f]")


def normalize(text):
    return "".join(KEEP.findall(text)).lower()


def catalog():
    rows = {}
    for line in (REFS / "catalog.tsv").read_text(encoding="utf-8").splitlines():
        key, vol, title = line.split("\t")
        rows[key] = (vol, title)
    return rows


def filename(key, row):
    return key + "-" + row[1] + ".md"


def link(key, row, line=None):
    path = quote(filename(key, row))
    return f"https://github.com/{REPO}/blob/{REV}/src/{path}" + (f"#L{line}" if line else "")


def probes(text, bits):
    # Two hash positions per overlapping four-character substring.
    for i in range(len(text) - 3):
        raw = hashlib.blake2s(text[i:i + 4].encode(), digest_size=8).digest()
        for value in struct.unpack("<II", raw):
            yield value % bits


def make_filter(text):
    clean = normalize(text)
    if len(clean) < 4:
        raise ValueError("正文不足四个有效字符")
    mask = bytearray(max(64, (len(clean) * 5 + 7) // 8))
    for bit in probes(clean, 8 * len(mask)):
        mask[bit // 8] |= 1 << (bit % 8)
    return bytes(mask)


def maybe(mask, clean):
    return all(mask[i // 8] & (1 << (i % 8)) for i in probes(clean, len(mask) * 8))


def index(rows):
    out = {}
    for v in sorted({r[0] for r in rows.values()}):
        data = (REFS / f"vol{v}.idx").read_text(encoding="ascii")
        for line in data.splitlines():
            key, sha, bits = line.split("\t")
            mask = base64.b64decode(bits, validate=True)
            if key in out or key not in rows or rows[key][0] != v or not mask or len(sha) != 64:
                raise ValueError("索引有误，请恢复相同版本的索引")
            out[key] = (sha, mask)
    if out.keys() != rows.keys():
        raise ValueError("索引和目录不匹配")
    return out


def get_text(key, row, digest, source=None):
    name = filename(key, row)
    if source:
        folder = Path(source).expanduser()
        if (folder / "src").is_dir():
            folder = folder / "src"
        raw = (folder / name).read_bytes()
    else:
        # Neither user-supplied search terms nor business context enter the request.
        url = f"https://raw.githubusercontent.com/{REPO}/{REV}/src/{quote(name)}"
        with urlopen(url, timeout=12) as response:
            raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("原文大小异常")
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError("正文与固定版本不一致，未核验")
    return text


def find_excerpt(text, query):
    clean = normalize(query)
    if not clean:
        raise ValueError("缺少有效词句")
    matches = list(KEEP.finditer(text))
    pos = "".join(m[0] for m in matches).lower().find(clean)
    if pos == -1:
        return None
    start = matches[pos].start()
    end = matches[pos + len(clean) - 1].end()
    line = text.count("\n", 0, start) + 1
    end_line = text.count("\n", 0, end) + 1
    low = max(text.rfind("\n", 0, start) + 1, start - 18)
    high = min(len(text), end + 18, start + 88)
    sample = text[low:high].split("\n", 1)[0].strip()
    return line, end_line, text[start:end] == query, sample


def main(argv=None):
    p = argparse.ArgumentParser(description="查篇名、离线定位短语或核对固定版本正文")
    p.add_argument("mode", choices=["title", "locate", "verify"])
    p.add_argument("query", help="篇名、编号或短语")
    p.add_argument("--id", dest="key", help="限定篇目编号，例如 006")
    p.add_argument("--source", default=os.environ.get("MAOXUAN_KB_PATH"),
                   help="已签出的原文仓库或其 src 目录，设置后不联网")
    p.add_argument("--limit", type=int, default=5, help="最多显示或核对几篇，默认 5")
    a = p.parse_args(argv)
    if not 1 <= a.limit <= 229:
        p.error("--limit 须在 1 到 229 之间")
    rows = catalog()
    q = normalize(a.query)
    if not q:
        p.error("检索词为空或只包含标点")
    if a.key and a.key not in rows:
        p.error("编号须为 000 至 228")
    if a.mode == "title":
        ids = [k for k, r in rows.items() if k == q or q in normalize(r[1])]
        ids.sort(key=lambda k: normalize(rows[k][1]) != q and k != q)
    else:
        idx = index(rows)
        if a.key:
            ids = [a.key]
        else:
            if len(q) < 4:
                p.error("离线定位至少需要四个有效字符。短词核对请用 verify 并加 --id")
            ids = [k for k in rows if maybe(idx[k][1], q)]
    if not ids:
        print("当前目录或索引无候选。请检查版本、异文、字形或缩短短语。")
        return 1
    if a.mode == "title":
        print(f"目录匹配 {len(ids)} 篇")
    elif a.mode == "locate":
        if a.key:
            p.error("限定编号核对请使用 verify")
        print(f"离线候选 {len(ids)} 篇，尚未核对正文，可能误报")
    else:
        print(f"待核 {len(ids)} 篇，实际核对前 {min(len(ids), a.limit)} 篇")
    errors = hits = 0
    for k in ids[:a.limit]:
        r = rows[k]
        label = f"{k}　第{r[0]}卷《{r[1]}》"
        if a.mode != "verify":
            print(label, link(k, r))
            continue
        try:
            body = get_text(k, r, idx[k][0], a.source)
            hit = find_excerpt(body, a.query)
        except (OSError, ValueError) as exc:
            errors += 1
            print(label, "未核验", str(exc), link(k, r), file=sys.stderr)
            continue
        if not hit:
            print(label, "本篇未找到该词句", link(k, r))
            continue
        start, end, exact, excerpt = hit
        hits += 1
        kind = "逐字匹配" if exact else "规整后匹配，请对照原字和标点"
        url = link(k, r, start) + (f"-L{end}" if end != start else "")
        print(label, kind, url)
        print("命中行节选", excerpt)
    if len(ids) > a.limit:
        print(f"另有 {len(ids) - a.limit} 篇未处理，可调整 --limit 或指定 --id 核对。")
    if errors:
        return 2
    return int(a.mode == "verify" and not hits)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print("未完成检索", str(error), file=sys.stderr)
        sys.exit(2)
