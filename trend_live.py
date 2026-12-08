"""30분마다 '지금 검색 급상승'을 받아 docs/trend/live.json 에 저장한다.
12/8: 오늘 하루 올라온 검색어 모음(day)과, 사전(data.json)에 있는 단어가 실검에 오르면 표시(hits)도 같이 저장.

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
        items = it.findall("ht:news_item", NS)
        ko = lambda n: bool(re.search(r"[가-힣]", text(n, "ht:news_item_title") or ""))
        items = sorted(items, key=lambda n: not ko(n))  # 한국어 기사 먼저
        for n in items[:2]:
            t, u, s = text(n, "ht:news_item_title"), text(n, "ht:news_item_url"), text(n, "ht:news_item_source")
            if t and u.startswith("http"):
                news.append({"t": t, "u": u, "s": s})
        out.append({"kw": kw, "traffic": text(it, "ht:approx_traffic"), "news": news})
    return out


DATA = Path("docs/trend/data.json")


def norm(s):
    return re.sub(r"[\s·\-_'\"!?.,:()（）]+", "", str(s or "")).lower()


def key(name):
    return re.split(r"\s[\(（]", name)[0].strip()


def hits_for(words):
    """사전 항목 이름이 오늘 실검 단어와 겹치면 {항목id: 실검 단어}."""
    try:
        items = json.loads(DATA.read_text(encoding="utf-8"))["items"]
    except Exception:
        return {}
    out = {}
    for it in items:
        parts = [norm(p) for p in re.split(r"[·/→,]", key(it["name"])) if len(norm(p)) >= 2]
        for w in words:
            nw = norm(w)
            if len(nw) < 2:
                continue
            toks = [norm(t) for t in w.split()]
            # 이름이 실검어와 똑같거나, 실검어의 한 낱말과 똑같을 때만 (로키 ≠ 헬로키티)
            if any(k == nw or k in toks for k in parts):
                out[it["id"]] = w
                break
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
    now = datetime.now(KST)
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    day = []
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            if old.get("date") == today:
                day = old.get("day", [])
        except Exception:
            pass
    seen = {d["kw"]: d for d in day}
    for i, x in enumerate(items):
        d = seen.get(x["kw"])
        if d:
            d["best"] = min(d.get("best", 99), i + 1)
            d["last"] = hm
            if x["news"]:
                d["news"] = x["news"]
        else:
            d = {"kw": x["kw"], "first": hm, "last": hm, "best": i + 1, "news": x["news"]}
            day.append(d)
            seen[x["kw"]] = d
    data = {
        "date": today,
        "day": day,
        "hits": hits_for([d["kw"] for d in day]),
        "updated": now.strftime("%Y-%m-%d %H:%M"),
        "source": {"t": "구글 트렌드 한국 급상승 검색어", "u": "https://trends.google.co.kr/trending?geo=KR"},
        "items": items,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)}개 저장: " + ", ".join(re.sub(r"\s+", " ", x["kw"]) for x in items[:10]))


if __name__ == "__main__":
    main()
