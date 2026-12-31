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
RELN = int(os.environ.get("RELN", "10"))         # 한 번에 찾는 말 수(15분마다 4개 = 400점). 하루 총량은 아래 장부(CAP)로 막음
LIVE_DAY = 40                                   # 실검 영상 검색 하루 최대 40번 = 4,000점 (12/26 다시 켬)
# 12/15 사장님: 쇼츠에 '장례식 유행어'·'정향물 간'·'턱 짧은 얼굴' 같은 게 섞임 → 제목에 이런 말 있으면 뺌
SH_BAN = re.compile(r"장례|사망|숨진|부고|빈소|간이|간 건강|질환|질병|암 |증상|병원|의사|한의사|약사|영양제|다이어트|살 빠|뱃살|"
                    r"턱|얼굴형|성형|피부|탈모|주식|코인|재테크|부동산|대출|정치|대통령|국회|민주당|국민의힘|국힘|개혁신당|김어준|이재명|윤석열|한동훈|이준석|정청래|장동혁|탄핵|대법원|조희대|여야|사고|사건|범죄|폭행|살해|속보|19금|노출|섹시|몸매")
HAN = re.compile(r"[가-힣]")
# 12/31 사건·사고 실검에는 영상을 안 붙임 (index.html SADRE 와 같게)
SAD = re.compile(r"사망|숨져|숨진|숨졌|시신|실종|참사|희생|추모|별세|부고|장례|빈소|화재|추락|붕괴|대홍수|지진|산불|사고|사건|범죄|살해|살인|폭행|학대|마약|성범죄|성폭|체포|구속|재판|징역|혐의|불륜|유흥업소|폭로|투병")
KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)


# 12/15 사장님 "데이터를 더 빨리 많이 받아올수 있으면" → 하루 한도(10,000점, 미국 서부 자정 = 한국 17시 초기화)를
# 장부(ytq.json)에 적어가며 남는 만큼 말 영상 찾기에 씀. trend_words 몫 1,000점은 늘 남겨 둠.
QF = ROOT / "ytq.json"
CAP = 9000
SHORT = 180   # 12/16 사장님 "취지상 다 숏폼만 가져오는게 좋지 않을까" → 3분(유튜브 쇼츠 최대 길이) 넘는 영상은 안 씀
PT = timezone(timedelta(hours=-8))


def qday():
    return datetime.now(PT).strftime("%Y-%m-%d")


def qload():
    try:
        q = json.loads(QF.read_text(encoding="utf-8"))
    except Exception:
        q = {}
    if q.get("d") == qday():
        return q
    if q.get("d"):
        PREV.update(q)   # 하루가 넘어감 → 어제 숫자로 폰 알림(맨 아래 daily_note)
    return {"d": qday(), "used": 0, "live": 0, "got": 0}


PREV = {}


def notify(title, msg):
    """12/22 사장님 "찾아봤지만 없어서 29일동안 안찾습니다 — 이런 알림을 줘야할거같아. 나는 모르고 마냥 기다리고만 있었거든" """
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return
    try:
        req = urllib.request.Request("https://ntfy.sh/" + topic, data=msg.encode("utf-8"),
                                     headers={"Title": title.encode("utf-8").decode("latin-1"), "Tags": "mag"})
        urllib.request.urlopen(req, timeout=15)
        print("알림 보냄:", title)
    except Exception as e:
        print("알림 실패", type(e).__name__, e)


def daily_note():
    """12/17 사장님 "될때마다 그거도 알림 못받으려나?" → 하루 한 번(한도 초기화되는 한국 17시쯤) 묶어서 ntfy."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not PREV or not topic:
        return
    try:
        d = json.loads((ROOT / "data.json").read_text(encoding="utf-8"))
        items = d["items"] if isinstance(d, dict) else d
        rel = json.loads((ROOT / "rel.json").read_text(encoding="utf-8"))
        rk = rank_top(items, 50)
        top = sorted(rk, key=lambda i: rk[i]) if isinstance(rk, dict) else list(rk)
        miss = lambda n: sum(1 for i in top[:n] if not any(is_tall(v) for v in (rel.get(i) or {}).get("v", [])))
        zero = lambda n: sum(1 for i in top[:n] if not (rel.get(i) or {}).get("v"))
        msg = (f"어제 영상 붙은 말 {PREV.get('got', 0)}개 · 한도 {PREV.get('used', 0):,}/{CAP:,}\n"
               f"아직 세로 영상 없는 말: TOP10 중 {miss(10)}개 · TOP50 중 {miss(50)}개 · TOP100 중 {miss(100)}개\n"
               f"영상이 하나도 없는 말(12/22~): TOP10 중 {zero(10)}개 · TOP50 중 {zero(50)}개 · 전체 {sum(1 for i in items if not (rel.get(i['id']) or {}).get('v'))}개")
        req = urllib.request.Request("https://ntfy.sh/" + topic, data=msg.encode("utf-8"),
                                     headers={"Title": "뚜둥 영상 하루 정리".encode("utf-8").decode("latin-1"), "Tags": "movie_camera"})
        urllib.request.urlopen(req, timeout=15)
        print("하루 알림 보냄")
    except Exception as e:
        print("하루 알림 실패", type(e).__name__, e)


def qsave(q):
    QF.write_text(json.dumps(q), encoding="utf-8")


Q = qload()


def get(path, **q):
    Q["used"] = Q.get("used", 0) + (100 if path == "search" else 1)
    qsave(Q)
    q["key"] = KEY
    with urllib.request.urlopen(YT + path + "?" + urllib.parse.urlencode(q), timeout=20) as r:
        return json.load(r)


def secs(d):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def stats(ids):
    out = {}
    for i in range(0, len(ids), 50):
        r = get("videos", part="snippet,statistics,contentDetails,status,player", id=",".join(ids[i:i + 50]), maxWidth=360)
        for v in r.get("items", []):
            sn, st = v.get("snippet") or {}, v.get("statistics") or {}
            out[v["id"]] = {"v": v["id"], "t": (sn.get("title") or "").strip()[:80], "ch": (sn.get("channelTitle") or "")[:30],
                            "d": (sn.get("publishedAt") or "")[:10], "n": int(st.get("viewCount") or 0),
                            "s": secs((v.get("contentDetails") or {}).get("duration")),
                            "ok": (v.get("contentDetails") or {}).get("contentRating", {}).get("ytRating") != "ytAgeRestricted"
                                  and (v.get("status") or {}).get("embeddable", True) is not False}   # 12/16 퍼가기 막힌 영상 빼기(쇼츠 화면에서 재생 안 됨)
            pl = v.get("player") or {}
            try:   # 12/16 사장님 "잘리는 경우도 있고" → 영상 길이(3분 이하)로 세로라고 짐작하던 걸 실제 화면 비율로(o: v 세로, h 가로)
                out[v["id"]]["o"] = "v" if int(pl.get("embedHeight") or 0) > int(pl.get("embedWidth") or 0) > 0 else "h"
            except Exception:
                pass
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


TREND = ["밈", "뜻", "유행", "챌린지", "신조어", "요즘", "mz", "쇼츠", "릴스", "틱톡", "숏폼", "유행어", "핫플", "팝업", "트렌드"]
STOP = set("그리고 하는 있는 되는 같은 이런 저런 많이 정말 요즘 사람 사람들 우리 이것 그것 해서 하고 에서 으로 까지 처럼 대해 위해 통해".split())


def ctx_words(it):
    """12/15 사장님 "산사는 영상이 다른것들로 잘못올라가있네" (온라인 절 → 유네스코 산사·산사나무 열매)
    짧은 이름은 흔한 낱말과 겹침 → 그 말 설명에 나오는 낱말이나 유행 낱말이 제목에 같이 있어야 맞는 영상으로 봄."""
    paren = " ".join(re.findall(r"\((.*?)\)", it.get("name", "")))
    words = re.findall(r"[가-힣A-Za-z0-9]{2,}", " ".join([paren, it.get("one", ""), it.get("why", ""), it.get("org", "")]))
    out = []
    for w in words:
        w = re.sub(r"(으로|에서|에게|까지|처럼|이랑|하고|이고|이라|라고|해요|했어요|어요|아요|이에요|예요|은|는|이|가|을|를|의|에|도|로|와|과)$", "", w)
        if re.fullmatch(r"[A-Za-z0-9]+", w) and len(w) < 4:   # 'ai' 같은 짧은 영어는 아무 제목에나 들어감(Mountain → ai)
            continue
        if re.search(r"(다|니|서|면|든|져|요|고|며|게|지|어|아|았|었|해|한|된|던|는|던)$", w):   # 동사·형용사 꼴(보니·만든·퍼져)은 뺌
            continue
        if len(w) >= 2 and w not in STOP and norm(w) != norm(it.get("name", "")):
            out.append(norm(w))
    return list(dict.fromkeys(out)) + TREND, paren.strip()


def fits(it, name, title):
    t = norm(title)
    keys = [norm(x) for x in [name, it["name"]] + list(it.get("aka") or []) if len(norm(x)) >= 2]
    if not any(k in t for k in keys):
        return False
    # 이름에 괄호 설명이 붙은 말(산사 (온라인 절)·호프 (나홍진 감독))·두 글자 이하·amb:1 표시한 말만 '흔한 낱말과 겹침'으로 봄
    # (머랭롤·늙크크·밤티처럼 새로 생긴 말은 이름만으로 충분 — 12/15 처음에 4글자 이하 전부로 했다가 맞는 영상까지 지워짐)
    if not ("(" in it["name"] or len(norm(name)) <= 2 or it.get("amb")):
        return True
    cw, _ = ctx_words(it)
    return any(w in t for w in cw if w not in keys)


GENERIC = set("유행 챌린지 팝업 밈 뜻 열풍 트렌드 신상 신제품 협업 콜라보 굿즈 역주행 논란 화제 인기 시즌 이벤트 전시 오픈런 소비 후기 리뷰 모음 귀환".split())


def clean_q(it):
    """12/22 따옴표·괄호·'역주행' 같은 꼬리를 뺀 검색어 (예: 리센느 'LOVE ATTACK' 역주행 → 리센느 LOVE ATTACK)"""
    n = re.sub(r"\(.*?\)", " ", it["name"])
    n = re.sub(r"[○'‘’\"“”]+", " ", n)
    n = re.sub(r"\s*역주행\s*$", "", n.strip())
    return re.sub(r"\s+", " ", n).strip()


def core_tokens(it):
    n = re.sub(r"\(.*?\)", " ", it["name"])
    n = re.sub(r"[○'‘’\"“”·/→×:,.!?~\[\]]+", " ", n)
    toks = [norm(t) for t in n.split() if len(norm(t)) >= 2]
    keep = [t for t in toks if t not in GENERIC]
    return list(dict.fromkeys(keep or toks))


def fits_loose(it, name, title):
    """12/22 사장님 "관련 영상이 0개인건 말이 안돼" → 이름 통째가 제목에 없어도, 이름의 핵심 낱말이 (60% 이상) 제목에 있으면 맞는 영상으로 봄.
    흔한 낱말과 겹치는 짧은 이름·amb 표시 말은 예전 엄격한 규칙(fits)만 씀."""
    if it.get("amb") or len(norm(name)) <= 2:
        return fits(it, name, title)
    t = norm(title)
    n = re.sub(r"\(.*?\)", " ", it["name"])
    alts = [norm(x) for x in re.split(r"\s*[·/]\s*", re.sub(r"[○'‘’\"“”]+", " ", n)) if len(norm(x)) >= 2]
    keys = alts + [norm(x) for x in (it.get("aka") or []) if len(norm(x)) >= 2]
    if any(k in t for k in keys):
        return True
    toks = core_tokens(it)
    if not toks:
        return False
    hit = sum(1 for w in toks if w in t)
    need = 1 if len(toks) == 1 else min(len(toks), max(2, -(-len(toks) * 6 // 10)))
    return hit >= need


def find_videos(it, name, q0, lvl):
    """한 말의 영상을 단계별로 찾음(검색 1번 = 100점).
    0 = 예전 방식(4분 미만, 이름이 제목에 통째로) · 1 = 따옴표·괄호 뺀 이름 + 느슨한 맞춤(영어 제목도)
    2 = 4~20분 영상까지(가로 영상이라도) · 3 = 길이 상관없이(30분 이하) 핵심 낱말만으로"""
    cq = clean_q(it)
    if lvl == 0:
        q, dur = q0, "short"
    elif lvl == 1:
        q, dur = cq, "short"
    elif lvl == 2:
        q, dur = cq, "medium"
    else:
        q, dur = " ".join(core_tokens(it)[:3]) or cq, "any"
    r = get("search", part="snippet", q=q, type="video", regionCode="KR", relevanceLanguage="ko",
            safeSearch="strict", videoEmbeddable="true", videoDuration=dur, maxResults=8)
    ids = [(v.get("id") or {}).get("videoId") for v in r.get("items", [])]
    st = stats([i for i in ids if i]) if any(ids) else {}
    if lvl == 0:
        return [v for v in st.values() if v["ok"] and HAN.search(v["t"]) and fits(it, name, v["t"])]
    return [v for v in st.values() if v["ok"] and not SH_BAN.search(v["t"]) and (lvl < 3 or 0 < v["s"] <= 1800)
            and fits_loose(it, name, v["t"])]


def is_tall(x):
    """세로 영상인지: 유튜브 화면 비율(o)로, 모르면 1분 이하만 세로로 봄"""
    return x.get("o") == "v" if x.get("o") else 0 < (x.get("s") or 0) <= 60


def rank_top(d, n=50):
    """화면 '이게 뭔 말'·'이게 뭔데' 순위 쇼츠와 같은 점수로 각 TOP n 의 id 순위(0부터).
    12/17 사장님 "적어도 탑텐까지는 영상이 다 있어야지.. 열자마자 없는건 좀 아닌듯.. 우선적으로 받아와줘" """
    today = NOW.strftime("%Y-%m-%d"); week = (NOW - timedelta(days=7)).strftime("%Y-%m-%d")
    def ago(x):
        try: return (NOW.date() - datetime.strptime(x[:10], "%Y-%m-%d").date()).days
        except Exception: return 999
    def eff(i):
        s = i.get("status")
        if s in ("steady", "fading"): return s
        if i.get("until") and i["until"] < today: return "fading"
        a = ago(i.get("seen") or "")
        if a > 60: return "fading"
        return "rising" if s == "hot" and a > 21 else s
    isch = lambda i: bool(i.get("ch")) or "챌린지" in (i.get("name") or "")
    isw = lambda i: not isch(i) and (i.get("cat") in ("말", "키워드") or bool(i.get("word")))
    sc = lambda i: {"hot": 300, "rising": 100, "steady": 50}.get(eff(i), 0) + min(len(i.get("src") or []), 3) * 40 + (60 if (i.get("seen") or "") >= week else 0)
    pos = {}
    for side in (True, False):
        L = [i for i in d if isw(i) == side and eff(i) != "fading"]
        L.sort(key=lambda i: (-sc(i), "".join(chr(0x10FFFF - ord(c)) for c in (i.get("seen") or ""))))
        for k, i in enumerate(L[:n]): pos[i["id"]] = min(pos.get(i["id"], 999), k)
    return pos


def related():
    d = json.loads(DATA.read_text(encoding="utf-8"))["items"]
    rel = json.loads(REL.read_text(encoding="utf-8")) if REL.exists() else {}
    old = (NOW - timedelta(days=29)).strftime("%Y-%m-%d")
    order = {"hot": 0, "rising": 1, "steady": 2, "fading": 3}
    gone = (NOW - timedelta(days=60)).strftime("%Y-%m-%d")
    # 12/15 사장님 "과거 데이터 다 영상 가져와야해서 시간도 많이" → 화면에 '지금' 보이는 말만(지난 유행 950개 중 735개는 안 찾음)
    # 12/15 사장님 "최신 데이터 부터 채우되, 과거 데이터도 다 영상 참조 넣으면 좋을것 같아. 우선순위는 좀 뒤로" →
    # 화면에 '지금' 보이는 말 먼저(최근 순) → 그다음 지난 유행도 최근 것부터 전부
    vis = lambda i: i.get("status") == "steady" or (i.get("status") != "fading" and (i.get("seen") or "") >= gone)
    todo = [i for i in d if i["id"] not in rel or rel[i["id"]].get("at", "") < old]
    # 12/16 사장님 "머랭롤이나 이런거 영상 다 많이 있었는데 갑자기 영상들이 많이 사라진거 같은데?" → 3분 넘는 영상 빼서 비워진 말(at 2000-01-01)이
    # 아직 안 찾은 지난 유행 800여 개 뒤로 밀렸었음 → 화면에 보이는 말 먼저, 그 안에서 비워진 말·안 찾은 말 먼저
    wiped = lambda i: (rel.get(i["id"]) or {}).get("at") == "2000-01-01"
    # 세로 영상이 아직 없고 세로 기준으로 다시 찾지 않은 말(e<3)도 다시 찾음 — 있는 영상은 그대로 둔 채
    needv = lambda i: i["id"] in rel and (rel[i["id"]].get("e") or 0) < 3 and not any(is_tall(v) for v in rel[i["id"]].get("v") or [])
    # 12/22 사장님 "항목별로 열었을 때 무조건 영상이 하나는 있어야" → 영상이 하나도 없는 말(검색은 했는데 0개)은 3일 기다리지 않고
    # 검색 방법을 한 단계씩 바꿔 가며(find_videos 0→3) 계속 다시 찾음. 다 해도 없으면 q=3 으로 표시하고 29일 뒤 새로
    empty = lambda i: i["id"] in rel and not rel[i["id"]].get("v") and (rel[i["id"]].get("q") or 0) < 3 and rel[i["id"]].get("at", "") != "2000-01-01"
    todo = [i for i in d if i["id"] not in rel or rel[i["id"]].get("at", "") < old or needv(i) or empty(i)]
    hasv = lambda i: bool((rel.get(i["id"]) or {}).get("v"))
    top = rank_top(d)
    # 순위 쇼츠 TOP 50 안에서 세로 영상 없는 말이 맨 먼저(순위 높은 것부터)
    tneed = lambda i: i["id"] in top and not any(is_tall(v) for v in (rel.get(i["id"]) or {}).get("v") or [])
    lock = (NOW - timedelta(days=3)).strftime("%Y-%m-%d")
    todo = [i for i in todo if not (tneed(i) and hasv(i) and (rel[i["id"]].get("e") or 0) >= 3 and rel[i["id"]].get("at", "") >= lock)] + \
           [i for i in d if tneed(i) and i not in todo and (rel.get(i["id"]) or {}).get("at", "") < lock]
    # 맨 먼저: 순위권인데 영상이 하나도 없는 말 → 그다음 순위권인데 세로만 없는 말 → 나머지
    prio = lambda i: 0 if (i["id"] in top and not hasv(i)) else (1 if tneed(i) else 2)
    todo.sort(key=lambda i: (prio(i), top.get(i["id"], 999) if i["id"] in top else 0, not vis(i), hasv(i), i["id"] in rel and not wiped(i), order.get(i.get("status"), 4), -(int((i.get("seen") or "0").replace("-", "") or 0))))
    done = 0
    gave = []   # 끝 단계까지 찾아도 영상이 없는 말
    # 12/26 실검 영상을 다시 켬 → 남은 실검 검색 몫은 남겨 둠. 한도 초기화(17시) 직전 3시간은 다 씀
    reserve = 0 if 14 <= NOW.hour < 17 else max(0, LIVE_DAY - Q.get("live", 0)) * 100
    for it in todo[:RELN]:
        if Q.get("used", 0) + 100 > CAP - reserve:
            print("오늘 유튜브 한도 다 씀", Q)
            break
        name = re.sub(r"\s*\(.*?\)", "", re.sub(r"[○]+", "", it["name"])).strip() or it["name"]   # '호프 (나홍진 감독)' → '호프'로 찾고 맞춤
        _, paren = ctx_words(it)
        if not ("(" in it["name"] or len(norm(name)) <= 2 or it.get("amb")):
            q = name
        else:   # 짧은 이름: 괄호 속 설명(온라인 절)이나 '밈·챌린지'를 붙여 찾음
            q = name + " " + (paren or ("챌린지" if "챌린지" in it["name"] else ("뜻" if it.get("cat") == "말" else "밈")))
        cur = rel.get(it["id"]) or {}
        stale = cur.get("at", "") < old
        # 시작 단계: 영상이 하나도 없으면 지난번 다음 단계부터, 세로만 없는 순위권 말은 1단계(영어 제목·'쇼츠' 포함)부터, 아니면 0단계
        if cur and not cur.get("v") and not stale and cur.get("at") != "2000-01-01":
            start = min(3, (cur.get("q") or 0) + 1)
        elif tneed(it) and hasv(it) and (cur.get("q") or 0) < 1:
            start = 1
        else:
            start = 0
        # 순위 TOP20 에 영상이 하나도 없는 말은 한 번에 끝 단계까지 내려가며 찾음(열자마자 빈 칸이 없게). 나머지는 한 번에 한 단계
        last = 3 if (it["id"] in top and top[it["id"]] < 20 and not hasv(it)) else start
        good, lvl, stop = [], start, False
        for lvl in range(start, last + 1):
            if Q.get("used", 0) + 100 > CAP - reserve:
                print("오늘 유튜브 한도 다 씀", Q)
                stop = True
                break
            try:
                good = find_videos(it, name, q, lvl)
            except urllib.error.HTTPError as e:
                print("관련 영상 검색 멈춤", e.code)
                stop = True
                break
            if good:
                break
        if stop and not good:
            break
        old_v = cur.get("v") or []
        seen_ids = {v["v"] for v in good}
        allv = [{k: v[k] for k in ("v", "t", "ch", "n", "s", "o") if k in v} for v in good] + [v for v in old_v if v["v"] not in seen_ids]
        allv.sort(key=lambda v: (not is_tall(v), -(v.get("n") or 0)))
        if lvl:
            print(f"  {it['name'][:24]} → {lvl}단계에서 영상 {len(good)}개")
        rel[it["id"]] = {"at": NOW.strftime("%Y-%m-%d"), "e": 3, "q": lvl, "v": allv[:6]}
        done += 1
        if not allv and lvl >= 3:
            gave.append((top.get(it["id"], 999), it["name"]))
        if any(is_tall(v) for v in allv[:6]):
            Q["got"] = Q.get("got", 0) + 1
            qsave(Q)
    REL.write_text(json.dumps(rel, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if gave:   # 한 번 돌 때 모아서 한 번에 알림(순위권 말이 맨 위)
        gave.sort()
        lines = [("🏆 " if r < 50 else "· ") + n[:30] for r, n in gave[:12]]
        more = f"\n…외 {len(gave) - 12}개" if len(gave) > 12 else ""
        notify(f"뚜둥 영상 못 찾은 말 {len(gave)}개",
               "4단계(영어 제목·가로·긴 영상까지)로 찾아봤지만 영상이 없어서 29일 동안 다시 안 찾아요.\n" + "\n".join(lines) + more
               + "\n(🏆 = 순위 TOP50 안의 말)")
    have = sum(1 for x in rel.values() if x.get("v"))
    print(f"관련 영상 이번 {done}개 찾음 · 영상 있는 말 {have}/{len(d)} · 남은 말 {max(0, len(todo) - done)}")


def recheck():
    """12/16 퍼가기 막힌 영상 빼기 + 12/26 사장님 "응원 소비는 안차져 있어" → 지워진 영상은 나중에도 생기므로 모아 둔 영상 전부를 하루 한 번 다시 확인(50개에 1점). 확인한 날은 c"""
    today = NOW.strftime("%Y-%m-%d")
    for path in (REL, REL.with_name("lrel.json")):
        if not path.exists():
            continue
        rel = json.loads(path.read_text(encoding="utf-8"))
        todo = [k for k, x in rel.items() if isinstance(x, dict) and x.get("v") and x.get("c") != today]
        if not todo:
            continue
        ids = sorted({v["v"] for k in todo for v in rel[k]["v"]})
        st = stats(ids)
        cut = 0
        for k in todo:
            keep = [v for v in rel[k]["v"] if st.get(v["v"], {}).get("ok")]   # 지워진 영상은 답에 아예 없음
            cut += len(rel[k]["v"]) - len(keep)
            rel[k]["v"] = keep
            rel[k]["c"] = today
            if not keep and path == REL:
                rel[k]["at"] = "2000-01-01"   # 다 빠지면 다시 찾게
        path.write_text(json.dumps(rel, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"영상 확인 {path.name} {len(todo)}개 · 영상 {len(ids)}개 중 {cut}개 뺌")


def live_rel():
    """12/15 사장님 "처음 화면에서 영상이 뜨는게 확실히 좋을것 같긴해" → 지금 실검 10개마다 최근 영상 3개.
    15분마다 돌고, 처음 보는 검색어만 찾음(하루 LIVE_DAY 번까지). docs/trend/lrel.json {검색어: {at, v:[...]}}"""
    lv = json.loads(LIVE.read_text(encoding="utf-8"))
    why = lv.get("why") or {}
    lr = json.loads(LREL.read_text(encoding="utf-8")) if LREL.exists() else {}
    today = NOW.strftime("%Y-%m-%d")
    lr.pop("_n", None)
    n = Q.get("live", 0)
    keep_from = (NOW - timedelta(days=3)).strftime("%Y-%m-%d")
    lr = {k: v for k, v in lr.items() if v.get("at", "") >= keep_from}     # 사흘 지난 실검은 지움
    after = (NOW - timedelta(days=7)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for rank, x in enumerate((lv.get("items") or [])[:10]):
        kw = x.get("kw") or ""
        top3 = rank < 3
        if not kw or (kw in lr and not (top3 and lr[kw].get("skip"))) or n >= LIVE_DAY or Q.get("used", 0) + 100 > CAP:
            continue
        if n >= LIVE_DAY - 12 and not top3:   # 마지막 12번은 TOP3 몫(1위가 비지 않게)
            continue
        w = why.get(kw) or {}
        if w.get("by") != "AI" and w.get("ai"):      # 사이트에서 빼는 검색어(검사 떨어진 것)는 안 찾음
            continue
        # 12/26 사장님 "1위인 것들에 영상이 없다" → TOP3 는 정치만 빼고 뉴스 영상이라도 찾음
        if w.get("sec") not in ("연예", "스포츠", "IT", "생활") and (not top3 or w.get("sec") == "정치"):
            lr[kw] = {"at": today, "v": [], "skip": 1}
            continue
        news0 = ((x.get("news") or [{}])[0]).get("t", "")
        if SAD.search(" ".join([kw, w.get("topic") or "", w.get("why") or "", news0])):
            lr[kw] = {"at": today, "v": [], "skip": 1}
            continue
        q = kw
        try:
            r = get("search", part="snippet", q=q, type="video", regionCode="KR", relevanceLanguage="ko",
                    safeSearch="strict", videoEmbeddable="true", publishedAfter=after, maxResults=10)
        except urllib.error.HTTPError as e:
            print("실검 영상 검색 멈춤", e.code)
            break
        n += 1
        Q["live"] = n
        qsave(Q)
        ids = [(v.get("id") or {}).get("videoId") for v in r.get("items", [])]
        st = stats([i for i in ids if i]) if any(ids) else {}
        keys = [norm(k) for k in kw.split() if len(norm(k)) >= 2] or [norm(kw)]   # 'sll 결승'처럼 띄어 쓴 검색어는 낱말이 다 있으면 맞음
        good = [v for v in st.values() if v["ok"] and HAN.search(v["t"]) and not SH_BAN.search(v["t"])
                and all(k in norm(v["t"]) for k in keys)]   # 제목에 검색어가 정말 있는 영상만
        if w.get("sec") not in ("연예", "스포츠"):   # 12/31 검색어 한 낱말만 같으면 엉뚱한 영상이 붙음 → 이름의 다른 낱말도 있어야
            more = [norm(t) for t in (w.get("topic") or "").split() if len(norm(t)) >= 2 and norm(t) not in norm(kw)]
            if more:
                good = [v for v in good if any(t in norm(v["t"]) for t in more)]
        good.sort(key=lambda v: (not is_tall(v), -v["n"]))   # 12/26 세로 먼저, 그 안에서 조회수 순
        lr[kw] = {"at": today, "v": [{k: v[k] for k in ("v", "t", "ch", "n", "s", "o") if k in v} for v in good[:3]]}
    LREL.write_text(json.dumps(lr, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"실검 영상 오늘 검색 {n}/{LIVE_DAY} · 영상 있는 실검 {sum(1 for k, v in lr.items() if k != '_n' and v.get('v'))}")


def orient_fill(limit=500):
    """12/16 이미 모은 영상에 화면 비율(o) 채우기 — 50개에 1점"""
    n = 0
    for path in (REL, LREL):
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        need = [x["v"] for e in data.values() if isinstance(e, dict) for x in (e.get("v") or []) if "o" not in x or not x.get("n")][:max(0, limit - n)]   # 12/26 조회수 없이 넣은 영상도 채움
        if not need:
            continue
        st = stats(list(dict.fromkeys(need)))
        for e in data.values():
            if isinstance(e, dict):
                for x in e.get("v") or []:
                    got = st.get(x["v"])
                    if not got:
                        continue
                    if "o" not in x and "o" in got:
                        x["o"] = got["o"]
                    if not x.get("n"):
                        x["n"], x["s"] = got["n"], got["s"]
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        n += len(need)
    print(f"화면 비율 채움 {n}개")


def born(i):
    """12/26 사장님 "최신 순으로 보여줘야되는데" → 말이 처음 뜬 날(첫 기사 날짜, 없으면 since 의 달). '몇 년째' 같은 옛말은 빈 값(맨 뒤)"""
    m = re.match(r"(\d{4})년(?:\s*(\d{1,2})월)?", i.get("since") or "")
    if not m:
        return ""
    ym = f"{m.group(1)}-{int(m.group(2) or 0):02d}"
    f = i.get("first") or ""
    return f if f.startswith(ym) else ym + "-00"


def feed():
    """12/16 사장님 "핸드폰으로는 느린거 같은데" → 쇼츠 첫 화면이 큰 파일(data.json 0.8MB·live.json 1.2MB)을 기다리지 않게
    영상 있는 말만 골라 작은 docs/trend/feed.json 으로 (화면 eff()·대세 점수와 같은 규칙)"""
    d = json.loads(DATA.read_text(encoding="utf-8"))["items"]
    rel = json.loads(REL.read_text(encoding="utf-8")) if REL.exists() else {}
    hits = {}
    try:
        lv = json.loads(LIVE.read_text(encoding="utf-8"))
        if lv.get("date") == NOW.strftime("%Y-%m-%d"):
            hits = lv.get("hits") or {}
    except Exception:
        pass
    today = NOW.strftime("%Y-%m-%d")
    week = (NOW - timedelta(days=7)).strftime("%Y-%m-%d")

    def ago(x):
        try:
            return (NOW.date() - datetime.strptime(x, "%Y-%m-%d").date()).days
        except Exception:
            return 999

    def eff(i):
        st = i.get("status")
        if st in ("steady", "fading"):
            return st
        if i.get("until") and i["until"] < today:
            return "fading"
        a = ago(i.get("seen") or "")
        if a > 60:
            return "fading"
        return "rising" if st == "hot" and a > 21 else st

    out = []
    for i in d:
        # 12/16 사장님 "취지상 다 숏폼만" → 세로 영상만(세로 여부 모르면 1분 이하만)
        # 12/16 순위 쇼츠(이게 뭔 말·뭔데)는 3분 이하 가로 영상도 씀 → 3분 이하는 다 넣고 세로 먼저. 쇼츠 탭은 화면(pickV)에서 세로만 거름
        tall = is_tall
        v = sorted((rel.get(i["id"]) or {}).get("v") or [], key=lambda x: not tall(x))   # 세로 먼저, 없으면 있는 영상(가로·긴 것)도
        e = eff(i)
        if not v:   # 12/16 지난 유행도 쇼츠에(점수 낮게 → 지금 말 다 본 뒤에 나옴)
            continue
        live = i["id"] in hits
        sc = (1000 if live else 0) + {"hot": 300, "rising": 100, "steady": 50, "fading": -1000}.get(e, 0) + min(len(i.get("src") or []), 3) * 40 \
            + (60 if (i.get("seen") or "") >= week else 0) + (150 if any(tall(x) for x in v) else 0)
        keep = {k: i[k] for k in ("id", "name", "cat", "one", "why", "example", "org", "fresh", "first", "added", "word", "ch") if i.get(k)}
        if not i.get("why") and i.get("body"):
            keep["body"] = i["body"]
        keep.update({"e": e, "sc": sc, "w": born(i), "v": v[:5]})
        if live:
            keep["live"] = 1
        out.append(keep)
    out.sort(key=lambda x: -x["sc"])
    (ROOT / "feed.json").write_text(json.dumps({"at": NOW.strftime("%Y-%m-%d %H:%M"), "items": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"쇼츠 feed.json {len(out)}개")


if __name__ == "__main__":
    if not KEY:
        sys.exit("YOUTUBE_KEY 없음")
    if PREV:   # 하루 넘어간 첫 실행: 어제 정리 알림 한 번 + 새 장부 저장(다음 실행에서 또 안 보내게)
        daily_note()
        qsave(Q)
    if sys.argv[1:] == ["live"]:   # 15분마다: 새 실검 영상 → 남는 한도로 말 영상 몇 개
        for f in (recheck, live_rel, related, orient_fill, feed):   # 12/26 실검 영상 다시 켬
            try:
                f()
            except Exception as e:
                print(f.__name__, "실패", type(e).__name__, e)
        print("오늘 유튜브 사용", Q)
        sys.exit(0)
    for f in (recheck, shorts, related, orient_fill, feed):
        try:
            f()
        except Exception as e:
            print(f.__name__, "실패", type(e).__name__, e)
