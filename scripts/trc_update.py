#!/usr/bin/env python3
"""TRC 新刊図書オープンデータを取ってため、漫画だけの一覧（JSON）を作る。

TRC は毎週土曜日に、その週に作った新刊の書誌を TSV（zip）で出す。置いておくのは 4 週間分だけなので、
このリポジトリにためておく。アプリ「それ持ってる！」は、できた JSON を GitHub Pages から読むだけ。

- 取ってきた TSV は data/trc/raw/YYYYMMDD.txt にそのまま置く（あとで漫画の見分け方を変えても作り直せる）。
- 漫画だけを data/trc/weeks/YYYYMMDD.json にし、週の一覧を data/trc/index.json に書く。

データの出どころ：TRC 新刊図書オープンデータ（https://www.trc.co.jp/trc_opendata/）。
「営利・非営利を問わず、利用手続きなしで自由に利用できる」とある。

使い方：
    python3 scripts/trc_update.py            # TRC から新しい週を取り、JSON を作り直す
    python3 scripts/trc_update.py --offline  # 取らずに、ためた TSV から JSON だけ作り直す
"""

import argparse
import csv
import io
import json
import re
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

PAGE_URL = "https://www.trc.co.jp/trc_opendata/"
ZIP_URL = "https://www.trc.co.jp/trc_opendata/data/TRCOpenBibData_{date}.zip"
USER_AGENT = "cloudebooks-public-trc-archive/1.0 (+https://github.com/hokupi/cloudebooks-public)"

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "trc" / "raw"
WEEKS_DIR = ROOT / "data" / "trc" / "weeks"
INDEX_PATH = ROOT / "data" / "trc" / "index.json"

# JSON の形の版。形を変えたら上げる（アプリは知らない版を読まない）。
FORMAT_VERSION = 1

# TSV の列（ヘッダーはない）。TRC のページの「収録項目」の順。
COLUMNS = [
    "isbn", "title", "subtitle", "author1", "author2", "edition",
    "publisher", "distributor", "published", "pages", "size", "attachment",
    "series1", "series2", "series3", "volumeTitle", "price", "setPrice",
]

# 漫画の見分け方。
# 1. シリーズ（レーベル）の名前に「コミック」などが入っている。
LABEL_PATTERN = re.compile(r"コミック|コミックス|COMICS|Comics|comics|マンガ|まんが|漫画|カドコミ")
# 2. 著者の役割が漫画を描く人。「画」だけはライトノベルの挿絵にも使われるので入れない。
ROLE_PATTERN = re.compile(r"\s(漫画|まんが|マンガ|作画|構成・作画|コミカライズ)$")


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def available_dates() -> list[str]:
    """TRC のページに今置かれている週（YYYYMMDD）。"""
    html = fetch(PAGE_URL).decode("utf-8", errors="replace")
    return sorted(set(re.findall(r"TRCOpenBibData_(\d{8})\.zip", html)))


def download_new_weeks() -> list[str]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    added = []
    for date in available_dates():
        path = RAW_DIR / f"{date}.txt"
        if path.exists():
            continue
        data = fetch(ZIP_URL.format(date=date))
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith(".txt")]
            if len(names) != 1:
                raise RuntimeError(f"{date}: zip の中の TSV が 1 つではない: {archive.namelist()}")
            text = archive.read(names[0]).decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter="\t"))
        if not rows or any(len(r) != len(COLUMNS) for r in rows):
            raise RuntimeError(f"{date}: 列の数が {len(COLUMNS)} ではない行がある（TSV の形が変わった？）")
        # 改行を LF にそろえて、そのまま置く。
        path.write_text(text.replace("\r\n", "\n"), encoding="utf-8")
        added.append(date)
        time.sleep(2)  # TRC に負担をかけない
    return added


def is_comic(row: dict) -> bool:
    labels = " ".join(row[k] for k in ("series1", "series2", "series3"))
    if LABEL_PATTERN.search(labels):
        return True
    return any(ROLE_PATTERN.search(row[k]) for k in ("author1", "author2"))


def to_record(row: dict) -> dict | None:
    isbn = row["isbn"].replace("-", "").strip()
    if not re.fullmatch(r"\d{13}|\d{9}[\dX]", isbn):
        return None
    published = row["published"].strip()
    match = re.fullmatch(r"(\d{4})\.(\d{1,2})", published)
    record = {
        "isbn": isbn,
        "title": row["title"].strip(),
        "subtitle": row["subtitle"].strip(),
        "volumeTitle": row["volumeTitle"].strip(),
        "authors": [a.strip() for a in (row["author1"], row["author2"]) if a.strip()],
        "edition": row["edition"].strip(),
        "publisher": row["publisher"].strip(),
        "distributor": row["distributor"].strip(),
        # 出版年月（日はない）。「2026-11」の形にする。読めなければそのまま。
        "published": f"{match.group(1)}-{int(match.group(2)):02d}" if match else published,
        "series": [s.strip() for s in (row["series1"], row["series2"], row["series3"]) if s.strip()],
    }
    return record


def build_week(date: str) -> list[dict]:
    text = (RAW_DIR / f"{date}.txt").read_text(encoding="utf-8")
    records = []
    for values in csv.reader(io.StringIO(text, newline=""), delimiter="\t"):
        row = dict(zip(COLUMNS, values))
        if not is_comic(row):
            continue
        record = to_record(row)
        if record:
            records.append(record)
    records.sort(key=lambda r: r["isbn"])
    return records


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def rebuild() -> dict:
    weeks = []
    for raw in sorted(RAW_DIR.glob("*.txt")):
        date = raw.stem
        records = build_week(date)
        write_json(WEEKS_DIR / f"{date}.json", {
            "formatVersion": FORMAT_VERSION,
            "week": f"{date[:4]}-{date[4:6]}-{date[6:]}",
            "source": "TRC 新刊図書オープンデータ",
            "books": records,
        })
        weeks.append({"week": f"{date[:4]}-{date[4:6]}-{date[6:]}", "path": f"weeks/{date}.json", "count": len(records)})
    index = {
        "formatVersion": FORMAT_VERSION,
        "source": "TRC 新刊図書オープンデータ（https://www.trc.co.jp/trc_opendata/）",
        "note": "TRC が毎週作る新刊の書誌のうち、漫画と見られるものだけ。出版年月まで（日はない）。",
        "weeks": weeks,
    }
    write_json(INDEX_PATH, index)
    return index


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="TRC から取らずに JSON だけ作り直す")
    args = parser.parse_args()
    if not args.offline:
        added = download_new_weeks()
        print("取った週:", ", ".join(added) if added else "なし")
    index = rebuild()
    for week in index["weeks"]:
        print(week["week"], week["count"], "冊")
    return 0


if __name__ == "__main__":
    sys.exit(main())
