"""뚜둥 유튜브 칸 (12/15 사장님 "관련 유튜브 영상들을 넣으니까 뭔가 좋응데? 미리보기로 보이는거도 너무 좋은데?")

1) 지금 뜨는 쇼츠: trend_words.py 가 이미 한 검색 결과(/tmp/yt_shorts.json)를 다시 씀 → 검색 비용 0,
   videos.list(1점)로 조회수·길이만 받아 docs/trend/shorts.json
2) 말마다 관련 영상: 한 번에 RELN개 말만 검색(100점/회), 결과는 docs/trend/rel.json 에 쌓고 다시 안 찾음.
   유튜브 규칙상 받아온 숫자는 30일 안에 새로 받아야 해서 30일 지난 건 다시 찾음.
영상·썸네일은 내려받지 않고 유튜브 주소만 씀.
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

KEY = os.environ.get("YOUTUBE_KEY", "").strip()
YT = "https://www.googleapis.com/youtube/v3/"
ROOT = Path(__file__).parent / "docs" / "trend"
DATA, SHORTS, REL = ROOT / "data.json", ROOT / "shorts.json", ROOT / "rel.json"
RELN = int(os.environ.get("RELN", "30"))        # 하루 2번 × 30 × 100점 = 6,000점 (키 하루 10,000점 중 trend_words 800점)
HAN = re.compile(r"[가-힣]")
KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)


def get(path, **q):
    q["key"] = KEY
    with urllib.request.urlopen(YT + path + "?" + urllib.parse.urlencode(q), timeout=20) as r:
        return json.load(r)


def secs(d):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def stats(ids):
    out = {}
    for i in range(0, len(ids), 50):
        r = get("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))
        for v in r.get("items", []):
            sn, st = v.get("snippet") or {}, v.get("statistics") or {}
            out[v["id"]] = {"v": v["id"], "t": (sn.get("title") or "").strip()[:80], "ch": (sn.get("channelTitle") or "")[:30],
                            "d": (sn.get("publishedAt") or "")[:10], "n": int(st.get("viewCount") or 0),
                            "s": secs((v.get("contentDetails") or {}).get("duration")),
                            "ok": (v.get("contentDetails") or {}).get("contentRating", {}).get("ytRating") != "ytAgeRestricted"}
    return out


def shorts():
    src = Path("/tmp/yt_shorts.json")
    if not src.exists():
        print("쇼츠: 이번엔 검색 결과 없음(trend_words 가 안 돌았음)")
        return
    ids = [i for i in json.loads(src.read_text(encoding="utf-8")) if i]
    if not ids:
        return
    st = stats(list(dict.fromkeys(ids)))
    week = (NOW - timedelta(days=7)).strftime("%Y-%m-%d")
    vs = [v for v in st.values() if v["ok"] and 0 < v["s"] <= 180 and HAN.search(v["t"]) and v["d"] >= week]
    vs.sort(key=lambda v: v["n"], reverse=True)
    keep = [{k: v[k] for k in ("v", "t", "ch", "d", "n")} for v in vs[:24]]
    if keep:
        SHORTS.write_text(json.dumps({"updated": NOW.strftime("%Y-%m-%d %H:%M"), "items": keep}, ensure_ascii=False, indent=0), encoding="utf-8")
    print("쇼츠", len(keep), "/", len(ids))


def norm(s):
    return re.sub(r"[\s·,.!?~'\"()\[\]○]+", "", (s or "").lower())


def related():
    d = json.loads(DATA.read_text(encoding="utf-8"))["items"]
    rel = json.loads(REL.read_text(encoding="utf-8")) if REL.exists() else {}
    old = (NOW - timedelta(days=29)).strftime("%Y-%m-%d")
    order = {"hot": 0, "rising": 1, "steady": 2, "fading": 3}
    todo = [i for i in d if i["id"] not in rel or rel[i["id"]].get("at", "") < old]
    todo.sort(key=lambda i: (i["id"] in rel, order.get(i.get("status"), 4), -(int((i.get("seen") or "0").replace("-", "") or 0))))
    done = 0
    for it in todo[:RELN]:
        name = re.sub(r"\s*\(.*?\)", "", re.sub(r"[○]+", "", it["name"])).strip() or it["name"]   # '호프 (나홍진 감독)' → '호프'로 찾고 맞춤
        q = name if len(norm(name)) >= 3 else name + " " + ("챌린지" if "챌린지" in it["name"] else "뜻")
        try:
            r = get("search", part="snippet", q=q, type="video", regionCode="KR", relevanceLanguage="ko",
                    safeSearch="strict", maxResults=8)
        except urllib.error.HTTPError as e:
            print("관련 영상 검색 멈춤", e.code)
            break
        ids = [(v.get("id") or {}).get("videoId") for v in r.get("items", [])]
        st = stats([i for i in ids if i]) if any(ids) else {}
        keys = [norm(x) for x in [name, it["name"]] + list(it.get("aka") or []) if len(norm(x)) >= 2]
        good = [v for v in st.values() if v["ok"] and HAN.search(v["t"]) and any(k in norm(v["t"]) for k in keys)]
        good.sort(key=lambda v: v["n"], reverse=True)
        rel[it["id"]] = {"at": NOW.strftime("%Y-%m-%d"), "v": [{k: v[k] for k in ("v", "t", "ch", "n", "s")} for v in good[:3]]}
        done += 1
    REL.write_text(json.dumps(rel, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    have = sum(1 for x in rel.values() if x.get("v"))
    print(f"관련 영상 이번 {done}개 찾음 · 영상 있는 말 {have}/{len(d)} · 남은 말 {max(0, len(todo) - done)}")


if __name__ == "__main__":
    if not KEY:
        sys.exit("YOUTUBE_KEY 없음")
    for f in (shorts, related):
        try:
            f()
        except Exception as e:
            print(f.__name__, "실패", type(e).__name__, e)
