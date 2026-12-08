"""매시간 '지금 검색 급상승'을 받아 docs/trend/live.json 에 저장한다.

출처: 구글 트렌드 한국 급상승 검색어 RSS (공개, 키 필요 없음).
이전 순위와 비교해서 NEW / 상승 표시를 붙인다.
"""
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL = "https://trends.google.com/trending/rss?geo=KR"
OUT = Path("docs/trend/live.json")
KST = timezone(timedelta(hours=9))
NS = {"ht": "https://trends.google.com/trending/rss"}


def fetch():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (trend-site)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def text(el, path):
    x = el.find(path, NS)
    return (x.text or "").strip() if x is not None and x.text else ""


def parse(raw):
    root = ET.fromstring(raw)
    out = []
    for it in root.iter("item"):
        kw = text(it, "title")
        if not kw:
            continue
        news = []
        for n in it.findall("ht:news_item", NS)[:2]:
            t, u, s = text(n, "ht:news_item_title"), text(n, "ht:news_item_url"), text(n, "ht:news_item_source")
            if t and u.startswith("http"):
                news.append({"t": t, "u": u, "s": s})
        out.append({"kw": kw, "traffic": text(it, "ht:approx_traffic"), "news": news})
    return out


def main():
    prev = {}
    if OUT.exists():
        try:
            for i, x in enumerate(json.loads(OUT.read_text(encoding="utf-8")).get("items", [])):
                prev[x["kw"]] = i + 1
        except Exception:
            pass
    items = parse(fetch())[:20]
    if not items:
        print("받은 급상승어 없음 — 그대로 둠")
        return
    for i, x in enumerate(items):
        rank = i + 1
        before = prev.get(x["kw"])
        x["mark"] = "new" if before is None else ("up" if before > rank else ("down" if before < rank else "same"))
    data = {
        "updated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "source": {"t": "구글 트렌드 한국 급상승 검색어", "u": "https://trends.google.co.kr/trending?geo=KR"},
        "items": items,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)}개 저장: " + ", ".join(re.sub(r"\s+", " ", x["kw"]) for x in items[:10]))


if __name__ == "__main__":
    main()
