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
DATA, SHORTS, REL, LIVE, LREL = (ROOT / "data.json", ROOT / "shorts.json", ROOT / "rel.json",
                                 ROOT / "live.json", ROOT / "lrel.json")
RELN = int(os.environ.get("RELN", "25"))        # 하루 2번 × 25 × 100점 = 5,000점
LIVE_DAY = 30                                   # 실검 영상 검색 하루 최대 30번 = 3,000점 (+ trend_words 800점 → 하루 8,800 / 10,000)
# 12/15 사장님: 쇼츠에 '장례식 유행어'·'정향물 간'·'턱 짧은 얼굴' 같은 게 섞임 → 제목에 이런 말 있으면 뺌
SH_BAN = re.compile(r"장례|사망|숨진|부고|빈소|간이|간 건강|질환|질병|암 |증상|병원|의사|한의사|약사|영양제|다이어트|살 빠|뱃살|"
                    r"턱|얼굴형|성형|피부|탈모|주식|코인|재테크|부동산|대출|정치|대통령|국회|사고|사건|범죄|폭행|살해|속보|19금|노출|섹시|몸매")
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
    vs = [v for v in st.values() if v["ok"] and 0 < v["s"] <= 180 and HAN.search(v["t"]) and v["d"] >= week
          and not SH_BAN.search(v["t"])]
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
    gone = (NOW - timedelta(days=60)).strftime("%Y-%m-%d")
    # 12/15 사장님 "과거 데이터 다 영상 가져와야해서 시간도 많이" → 화면에 '지금' 보이는 말만(지난 유행 950개 중 735개는 안 찾음)
    vis = [i for i in d if i.get("status") == "steady" or (i.get("status") != "fading" and (i.get("seen") or "") >= gone)]
    todo = [i for i in vis if i["id"] not in rel or rel[i["id"]].get("at", "") < old]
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


def live_rel():
    """12/15 사장님 "처음 화면에서 영상이 뜨는게 확실히 좋을것 같긴해" → 지금 실검 10개마다 최근 영상 3개.
    15분마다 돌고, 처음 보는 검색어만 찾음(하루 LIVE_DAY 번까지). docs/trend/lrel.json {검색어: {at, v:[...]}}"""
    lv = json.loads(LIVE.read_text(encoding="utf-8"))
    why = lv.get("why") or {}
    lr = json.loads(LREL.read_text(encoding="utf-8")) if LREL.exists() else {}
    today = NOW.strftime("%Y-%m-%d")
    cnt = lr.pop("_n", {})
    n = cnt.get(today, 0)
    keep_from = (NOW - timedelta(days=3)).strftime("%Y-%m-%d")
    lr = {k: v for k, v in lr.items() if v.get("at", "") >= keep_from}     # 사흘 지난 실검은 지움
    after = (NOW - timedelta(days=7)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for x in (lv.get("items") or [])[:10]:
        kw = x.get("kw") or ""
        if not kw or kw in lr or n >= LIVE_DAY:
            continue
        w = why.get(kw) or {}
        if w.get("by") != "AI" and w.get("ai"):      # 사이트에서 빼는 검색어(검사 떨어진 것)는 안 찾음
            continue
        if w.get("sec") not in ("연예", "스포츠", "IT", "생활"):   # 정치·사회·경제 실검은 영상이 뉴스 클립뿐 → 안 찾음(한도 아낌)
            lr[kw] = {"at": today, "v": [], "skip": 1}
            continue
        q = kw
        try:
            r = get("search", part="snippet", q=q, type="video", regionCode="KR", relevanceLanguage="ko",
                    safeSearch="strict", publishedAfter=after, maxResults=10)
        except urllib.error.HTTPError as e:
            print("실검 영상 검색 멈춤", e.code)
            break
        n += 1
        ids = [(v.get("id") or {}).get("videoId") for v in r.get("items", [])]
        st = stats([i for i in ids if i]) if any(ids) else {}
        keys = [norm(kw)]
        good = [v for v in st.values() if v["ok"] and HAN.search(v["t"]) and not SH_BAN.search(v["t"])
                and all(k in norm(v["t"]) for k in keys)]   # 제목에 검색어가 정말 있는 영상만
        good.sort(key=lambda v: v["n"], reverse=True)
        lr[kw] = {"at": today, "v": [{k: v[k] for k in ("v", "t", "ch", "n", "s")} for v in good[:3]]}
    lr["_n"] = {today: n}
    LREL.write_text(json.dumps(lr, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"실검 영상 오늘 검색 {n}/{LIVE_DAY} · 영상 있는 실검 {sum(1 for k, v in lr.items() if k != '_n' and v.get('v'))}")


if __name__ == "__main__":
    if not KEY:
        sys.exit("YOUTUBE_KEY 없음")
    if sys.argv[1:] == ["live"]:
        try:
            live_rel()
        except Exception as e:
            print("live_rel 실패", type(e).__name__, e)
        sys.exit(0)
    for f in (shorts, related):
        try:
            f()
        except Exception as e:
            print(f.__name__, "실패", type(e).__name__, e)
