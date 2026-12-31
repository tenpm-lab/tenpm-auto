"""레시피 수집 봇 (12/15 사장님 레시피 사이트 아이디어 — 냉장고 재료 → 만들 수 있는 요리 → 레시피 비교·평점).

하루 한 번 돈다. menus.txt 에서 아직 안 모은 요리를 차례대로 골라
① 유튜브에서 '<요리> 레시피' 검색 → 반응 좋은 영상 10개
② 영상 설명란에서 재료·순서를 제미나이로 뽑음 (설명란에 없는 재료는 버림)
③ 댓글에서 '맛있다·성공' 같은 반응을 셈 → 처음 점수
결과는 recipe/data/<요리>.json. 원문 설명·댓글은 저장하지 않음(저작권) — 뽑은 사실(재료·순서 요약)·숫자·영상 주소만.

키는 레시피 전용(뚜둥과 따로): Secrets RECIPE_YOUTUBE_KEY, RECIPE_GEMINI_KEY.
유튜브 무료 한도 하루 10,000점: 검색 100 + 영상 정보 1 + 댓글 10 ≈ 요리 하나에 111점 → 하루 MAX_MENUS 개.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from unit import unknown
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "tools"))
from video_check import why_bad

ROOT = Path(__file__).parent
DATA = ROOT / "data"
STATE = ROOT / "state.json"
KST = timezone(timedelta(hours=9))
YT = os.environ.get("RECIPE_YOUTUBE_KEY", "")
GEM = os.environ.get("RECIPE_GEMINI_KEY", "")
MAX_MENUS = int(os.environ.get("MAX_MENUS", "45"))
PER_MENU = 15   # 12/27 사장님 "요리랑 레시피 종류도 늘려야" 10→15 (영상 정보는 같은 1점, 댓글만 몇 점 더)
TOPUP = 25      # 하루 몫 중 레시피가 적은(4개 이하) 옛 요리를 다시 검색하는 수 (12/29 사장님 "요리당 최소 5개" 10→25)
THIN = 4
CEL_PER_MENU = 4   # 유명인 레시피 추가 몫
GOOD = re.compile(r"맛있|존맛|대박|성공|최고|따라\s*했|해\s*먹었|해먹었|만들어\s*봤|만들어봤|맛나|감사합니다|강추|인생")
BAD = re.compile(r"실패|별로|맛없|짜요|짰어|싱거|비려|망했")


def get(url, tries=2):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "recipe-bot/1.0"}), timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                raise
            if i == tries - 1:
                raise
            time.sleep(2)


def yt(path, **q):
    q["key"] = YT
    return get("https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(q))


def menus():
    seen, out = set(), []
    for line in (ROOT / "menus.txt").read_text(encoding="utf-8").splitlines():
        m = line.strip()
        if m and not m.startswith("#") and m not in seen:
            seen.add(m)
            out.append(m)
    return out


def slug(m):
    return re.sub(r"[^\w가-힣]+", "_", m).strip("_")


def num(x):
    try:
        return int(x)
    except Exception:
        return 0


CELEBS = ["백종원", "류수영", "이연복", "김수미", "정호영", "최현석", "승우아빠", "김대석", "1분요리 뚝딱이형"]


def _search(q, limit):
    """검색 1번(100점) + 영상 정보(1점). 설명란에 재료가 있을 법한 영상만, 조회수 순."""
    r = yt("search", part="snippet", q=q, type="video", maxResults=25, videoEmbeddable="true",
           regionCode="KR", relevanceLanguage="ko", safeSearch="strict")
    ids = [it["id"]["videoId"] for it in r.get("items", []) if it.get("id", {}).get("videoId")]
    if not ids:
        return []
    v = yt("videos", part="snippet,statistics,contentDetails,status", id=",".join(ids))
    out = []
    for it in v.get("items", []):
        if why_bad(it):   # 12/26 재생 안 되는 영상은 처음부터 안 담음
            continue
        sn, st = it["snippet"], it.get("statistics", {})
        desc = sn.get("description", "")
        if len(desc) < 40:   # 설명란이 비면 재료를 못 뽑음
            continue
        views, likes, cmts = num(st.get("viewCount")), num(st.get("likeCount")), num(st.get("commentCount"))
        out.append({"id": it["id"], "title": sn.get("title", ""), "ch": sn.get("channelTitle", ""),
                    "date": sn.get("publishedAt", "")[:10], "views": views, "likes": likes, "cmts": cmts,
                    "dur": it.get("contentDetails", {}).get("duration", ""), "_desc": desc[:3000]})
    out.sort(key=lambda x: x["views"], reverse=True)
    return out[:limit]


def search(menu):
    """인기 레시피 PER_MENU 개 + 유명인 레시피 최대 CEL_PER_MENU 개(12/20 사장님 "유명인 레시피도 추가되면 좋을것 같긴해").
    검색 2번이라 요리 하나에 약 216점 → MAX_MENUS 45."""
    out = _search(f"{menu} 레시피", PER_MENU)
    have = {x["id"] for x in out}
    try:
        cel = _search(f"{menu} " + "|".join(CELEBS), 25)
    except urllib.error.HTTPError:
        cel = []
    n = 0
    for x in cel:
        if n >= CEL_PER_MENU:
            break
        if not any(c in x["title"] or c in x["ch"] for c in CELEBS):
            continue
        n += 1
        if x["id"] in have:
            next(y for y in out if y["id"] == x["id"])["cel"] = 1
        else:
            x["cel"] = 1
            out.append(x)
    for x in out:
        if any(c in x["title"] or c in x["ch"] for c in CELEBS):
            x["cel"] = 1
    return out


def reactions(vid):
    """인기 댓글 50개에서 '맛있다·성공' / '실패·별로' 개수만 셈(1점). 댓글 글은 저장 안 함."""
    try:
        r = yt("commentThreads", part="snippet", videoId=vid, maxResults=50, order="relevance", textFormat="plainText")
    except urllib.error.HTTPError as e:
        if e.code == 403:   # 댓글 막힌 영상
            return 0, 0, 0
        raise
    g = b = n = 0
    for it in r.get("items", []):
        t = it["snippet"]["topLevelComment"]["snippet"].get("textDisplay", "")
        n += 1
        g += bool(GOOD.search(t))
        b += bool(BAD.search(t))
    return n, g, b


_model = [None]


def model():
    if _model[0]:
        return _model[0]
    j = get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200&key=" + GEM)
    ms = [m["name"].split("/")[-1] for m in j.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
    ok = [m for m in ms if m.startswith("gemini") and not re.search(r"image|tts|live|audio|embedding|exp|thinking|computer", m)]
    ok.sort(key=lambda m: (("flash-lite" in m) * 2 + ("flash" in m), "preview" not in m,
                           float((re.search(r"gemini-(\d+(?:\.\d+)?)", m) or [0, 0])[1])), reverse=True)
    _model[0] = ok[0]
    _model.append(ok)
    return ok[0]


def _alts():
    model()
    return _model[1] if len(_model) > 1 else []


PROMPT = """너는 레시피 정리 담당이야. 유튜브 요리 영상의 제목과 설명란을 보고 재료와 만드는 순서를 뽑아.
- 설명란에 적힌 재료만. 설명란에 없는 재료는 절대 넣지 마. 양(분량)도 적혀 있을 때만.
- 재료 이름은 흔한 이름으로(예: 대파, 양파, 돼지고기 앞다리살, 진간장). 양념도 재료로 넣어.
- 재료마다 r: 1=필수(빼면 이 요리가 안 됨), 0=선택(토핑·취향·대체 가능, 설명란에 '선택'·'생략 가능'·'취향껏'이면 0).
- 재료마다 b: 1=집에 늘 있는 기본 양념(소금·후추·설탕·식용유·참기름·간장·다진마늘·물 등), 아니면 0.
- steps: 설명란에 순서가 있으면 너의 말로 아주 짧게 3~7단계(한 단계 30자 이내, 원문 문장을 그대로 베끼지 마). 말투는 명료체 '~한다.'(예: '돼지고기를 중불에 3분 볶는다.'), '~해요·~하세요' 금지. 순서가 없으면 [].
- 설명란에 재료가 3개 미만이면 ok:false.
- 영상이 '요리:'에 적힌 요리가 아니면(예: 파스타인데 리조또, 나물인데 생채) ok:false.
- servings(몇 인분), minutes(걸리는 시간)는 적혀 있을 때만 숫자, 없으면 null.
- level: 재료 수·단계로 판단해 1(아주 쉬움)~3(손 많이 감).
JSON 배열로만 답해: [{"vid":"영상 id","ok":true,"ing":[{"n":"재료","q":"양 또는 빈칸","r":1,"b":0}],"steps":["..."],"servings":null,"minutes":null,"level":1}]"""


def extract(menu, vids):
    body = "\n\n".join(f"영상 id: {v['id']}\n요리: {v.get('menu') or menu}\n제목: {v['title']}\n설명란:\n{v['_desc']}" for v in vids)
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model()}:generateContent?key={GEM}",
        data=json.dumps({"contents": [{"parts": [{"text": PROMPT + "\n\n" + body}]}],
                         "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    for i in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                j = json.loads(r.read())
            txt = j["candidates"][0]["content"]["parts"][0]["text"]
            return {a.get("vid"): a for a in json.loads(re.search(r"\[.*\]", txt, re.S).group(0)) if isinstance(a, dict)}
        except urllib.error.HTTPError as e:
            print("  제미나이", e.code)
            if e.code in (429, 500, 502, 503, 504):   # 한도·붐빔은 기다렸다 다시
                time.sleep(20 * (i + 1))
                continue
            return None
        except Exception as e:
            print("  제미나이 실패", type(e).__name__)
            time.sleep(5)
    return None   # 끝내 못 받음 = 실패(빈 요리 아님)


STEP_PROMPT = """이 요리 영상을 보고 정리해.
1) steps: 만드는 순서 3~8단계, 한 단계 35자 이내. 너의 말로 짧게(영상 속 말을 그대로 옮기지 마). 영상에 실제로 나온 것만. 불 세기·시간이 나오면 넣어. 단계 앞에 번호는 붙이지 마. 말투는 명료체 '~한다.'(예: '물 500ml를 붓고 10분 끓인다.'), '~해요·~하세요' 금지.
2) qty: 아래 재료 중 양이 빈 것과 '단위 모름'인 것만, 영상에서 말하거나 화면에 나온 양(예: 1큰술, 200g, 반 개). 안 나오면 넣지 마.
재료: {ing}
단위 모름: {nou}
JSON으로만 답해: {{"steps":["..."],"qty":{{"재료이름":"양"}}}}"""
VIDEO_MAX = int(os.environ.get("VIDEO_MAX", "400"))   # 12/18 사장님 "제미나이 한도도 다 맞춰 자료 모으도록" → 고정 40개 대신 한도(429)가 날 때까지
VIDEO_MIN = int(os.environ.get("VIDEO_MIN", "100"))   # 영상 보기에 쓰는 최대 시간(분) — 작업 시간 제한(200분) 안 넘게


def video_steps(vid, ing, mdl=None):
    """12/15 사장님 "만드는 순서가 중요할것 같긴한데" → 설명란에 순서가 없으면 제미나이가 영상을 직접 보고 순서 정리(구글 공식 기능)."""
    body = {"contents": [{"parts": [{"file_data": {"file_uri": f"https://www.youtube.com/watch?v={vid}"}},
                                    {"text": STEP_PROMPT.format(ing=", ".join(x["n"] for x in ing), nou=", ".join(f'{x["n"]} {x["q"]}' for x in ing if unknown(x)) or "없음")}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json", "mediaResolution": "MEDIA_RESOLUTION_LOW"}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{mdl or model()}:generateContent?key={GEM}",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            j = json.loads(r.read())
        o = json.loads(re.search(r"\{.*\}", j["candidates"][0]["content"]["parts"][0]["text"], re.S).group(0))
        steps = [re.sub(r"^\s*(\d+\s*단계\s*[:.)]?|\d+[.)])\s*", "", re.sub(r"\s+", " ", str(x))).strip()[:45] for x in (o.get("steps") or []) if str(x).strip()][:8]
        qty = {str(k): str(v).strip()[:20] for k, v in (o.get("qty") or {}).items() if str(v).strip()}
        for x in ing:
            if not x.get("q") and qty.get(x["n"]):
                x["q"], x["qv"] = qty[x["n"]], 1   # qv = 영상에서 본 양
            elif unknown(x):   # 숫자가 같고 뒤에 단위가 붙은 답만 받음
                a, n = qty.get(x["n"], ""), str(x["q"]).strip()
                if a.startswith(n) and re.match(r"\s?[^\d\s./~-]", a[len(n):]):
                    x["q"], x["qv"] = a, 1
        return steps if len(steps) >= 3 else None
    except urllib.error.HTTPError as e:
        try:
            why = json.loads(e.read()).get("error", {}).get("message", "")[:150]
        except Exception:
            why = ""
        print("  영상 보기 실패", e.code, why)
        return False if e.code in (404, 429) else ("retry" if e.code in (500, 503) else None)   # False = 이 모델은 오늘 못 씀
    except Exception as e:
        print("  영상 보기 실패", type(e).__name__)
        return None


def fill_steps():
    """순서·분량이 빈 레시피를 영상으로 채움. 요리마다 조회수 상위 3개(화면에 먼저 보이는 것)부터, 그다음 조회수 순.
    12/29 사장님 "조회수 높은 애들을 위로... 채워지지 않은 레시피를 영상을 읽어보고 채운다던지"."""
    rows = []
    for p in DATA.glob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        for i, r in enumerate(sorted(d["recipes"], key=lambda x: -(x.get("views") or 0))):
            if (not r.get("vt") and (not r.get("steps") or any(not x.get("q") for x in r["ing"]))) or (not r.get("vu") and any(unknown(x) for x in r["ing"])):
                rows.append((i >= 3, -(r.get("views") or 0), p, r["id"]))
    rows.sort(key=lambda x: (x[0], x[1]))
    print(f"영상으로 채울 것 {len(rows)}개 (그중 상위 3개에 드는 것 {sum(1 for x in rows if not x[0])}개)")
    done = tried = busy = 0
    t0 = time.time()
    # 모델마다 무료 한도가 따로라 2개까지 씀 (12/29 시험에서 3.5 한도가 차도 3.1 은 됨). 나머지는 사진 검사·시간 어림 몫으로 남김
    models = ([model()] + [m for m in _alts() if m != model() and "flash-lite" in m])[:2]
    for _, _, p, vid in rows[:VIDEO_MAX]:
        if not models:
            print("제미나이 영상 하루 한도 다 씀 → 내일 이어서")
            break
        if time.time() - t0 > VIDEO_MIN * 60:
            print(f"영상 보기 {VIDEO_MIN}분 다 씀 → 내일 이어서")
            break
        d = json.loads(p.read_text(encoding="utf-8"))
        r = next(x for x in d["recipes"] if x["id"] == vid)
        st, waits, limit = None, 0, 0
        while models:
            mdl = models[1] if waits == 3 and len(models) > 1 else models[0]   # 계속 붐비면 다른 모델로 한 번
            st = video_steps(vid, r["ing"], mdl)
            if st == "retry" and waits < 3:
                busy += 1
                waits += 1
                time.sleep(20 * waits)
            elif st is False:
                limit += 1
                if limit == 1:
                    time.sleep(65)   # 1분당 한도일 수 있어 한 번 쉬고 다시
                else:
                    print(f"  {mdl} 오늘 한도 끝 → 다음 모델")
                    models.remove(mdl)
                    limit = 0
            else:
                break
        if st is False:
            continue
        tried += 1
        if st == "retry":   # 끝까지 붐빔 → 표시 안 하고 다음에 다시
            continue
        r["vt"] = r["vu"] = 1   # 한 번 시도함 (vu = 단위까지 물어봄)
        if st and not r.get("steps"):
            r["steps"], r["sv"] = st, 1   # sv = 영상 보고 정리
            done += 1
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(6)
    print(f"붐빔 다시 시도 {busy}번, 시도 {tried}개, {int((time.time() - t0) / 60)}분")
    print(f"영상 보고 순서 채움 {done}개 (남은 빈 순서 {max(0, len(rows) - tried)})")
    return done


def norm(s):
    return re.sub(r"[\s·,()]+", "", s)


def check(rec, desc):
    """설명란에 없는 재료는 뺌(AI가 지어낸 것 막기). 남은 재료 3개 미만이면 버림."""
    d = norm(desc)
    ing = []
    for x in rec.get("ing") or []:
        n = str(x.get("n", "")).strip()
        if not n or len(n) > 20:
            continue
        core = norm(re.sub(r"\(.*?\)", "", n))
        # 이름 전체 또는 앞 두 글자 이상이 설명란에 있어야 인정 (예: '돼지고기 앞다리살' → '돼지고기')
        if core and (core in d or any(norm(w) in d for w in n.split() if len(norm(w)) >= 2)):
            ing.append({"n": n, "q": str(x.get("q", "")).strip()[:20], "r": 0 if x.get("r") == 0 else 1, "b": 1 if x.get("b") == 1 else 0})
    if len(ing) < 3:
        return None
    steps = [re.sub(r"^\s*(\d+\s*단계\s*[:.)]?|\d+[.)])\s*", "", re.sub(r"\s+", " ", str(s))).strip()[:45] for s in (rec.get("steps") or []) if str(s).strip()][:7]
    return {"ing": ing, "steps": steps, "servings": rec.get("servings") if isinstance(rec.get("servings"), (int, float)) else None,
            "minutes": rec.get("minutes") if isinstance(rec.get("minutes"), (int, float)) else None,
            "level": rec.get("level") if rec.get("level") in (1, 2, 3) else 2}


def score(v):
    """처음 점수(0~100): 댓글 반응(맛있다·성공 비율)이 가장 크고, 좋아요 비율·조회수가 뒤를 받침. 실제 후기가 쌓이면 그쪽이 이김."""
    import math
    like = v["likes"] / v["views"] if v["views"] else 0
    pos = (v["good"] - v["bad"] * 2) / v["cn"] if v.get("cn") else 0
    s = 45 * max(0, min(pos * 2.5, 1)) + 30 * min(like / 0.04, 1) + 25 * min(math.log10(v["views"] + 1) / 7, 1)
    return round(s)


def main():
    if not YT or not GEM:
        sys.exit("키 없음: RECIPE_YOUTUBE_KEY / RECIPE_GEMINI_KEY")
    DATA.mkdir(exist_ok=True)
    st = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"done": [], "empty": []}
    redo = [json.loads(p.read_text(encoding="utf-8"))["menu"] for p in DATA.glob("*.json")
            if any("r" not in x for r in json.loads(p.read_text(encoding="utf-8"))["recipes"] for x in r["ing"])]
    for m in redo:   # 12/15 필수·선택 표시가 없던 첫 시험분은 다시 모음
        st["done"].remove(m) if m in st["done"] else None
    if not st.get("empty_v2"):   # 12/15 제미나이 503 때문에 잘못 '빈 요리'로 찍힌 것 되돌림
        st["empty"], st["empty_v2"] = [], 1
    st.setdefault("topup", [])
    thin = []
    for m in st["done"]:
        p = DATA / f"{slug(m)}.json"
        if m not in st["topup"] and p.exists():
            n = len(json.loads(p.read_text(encoding="utf-8"))["recipes"])
            if n <= THIN:
                thin.append((n, m))
    thin = [m for _, m in sorted(thin)][:min(TOPUP, MAX_MENUS // 2)]
    new = [m for m in menus() if m not in st["done"] and m not in st["empty"]][:MAX_MENUS - len(thin)]
    todo = thin + new
    today = datetime.now(KST).strftime("%Y-%m-%d")
    print(f"오늘 모을 요리 {len(todo)}개 (남은 것 {len([m for m in menus() if m not in st['done']])}개), 모델 {model()}")
    got_total = 0
    fails = 0
    for k, menu in enumerate(todo, 1):
        try:
            vids = search(menu)
        except urllib.error.HTTPError as e:
            try:
                why = json.loads(e.read()).get("error", {}).get("message", "")[:200]
            except Exception:
                why = ""
            print(f"유튜브 한도/오류 {e.code} {why} → 오늘은 여기까지")
            break
        path = DATA / f"{slug(menu)}.json"
        old = json.loads(path.read_text(encoding="utf-8"))["recipes"] if menu in thin else []
        had = {r["id"] for r in old}
        vids = [v for v in vids if v["id"] not in had]
        recs = extract(menu, vids) if vids else {}
        if recs is None:   # 제미나이 붐빔 → 빈 요리로 찍지 않고 다음 날 다시
            fails += 1
            print(f"[{k}/{len(todo)}] {menu}: 제미나이 실패 → 다음에 다시")
            if fails >= 5:
                print("제미나이가 계속 붐빔 → 오늘은 여기까지")
                break
            time.sleep(30)
            continue
        fails = 0
        keep = []
        no = set(json.loads((ROOT / "menu_block.json").read_text(encoding="utf-8")).get(menu, [])) if (ROOT / "menu_block.json").exists() else set()
        for v in vids:
            if v["id"] in no:
                continue
            r = check(recs.get(v["id"]) or {}, v["_desc"]) if (recs.get(v["id"]) or {}).get("ok") else None
            if not r:
                continue
            try:
                v["cn"], v["good"], v["bad"] = reactions(v["id"])
            except urllib.error.HTTPError:
                v["cn"] = v["good"] = v["bad"] = 0
            v.pop("_desc", None)
            v.update(r)
            v["score"] = score(v)
            v["fetched"] = today
            keep.append(v)
        got_total += len(keep)
        added = len(keep)
        keep = old + keep
        keep.sort(key=lambda x: x["score"], reverse=True)
        if menu in thin:
            st["topup"].append(menu)
        if keep:
            path.write_text(json.dumps({"menu": menu, "updated": today, "recipes": keep},
                                                               ensure_ascii=False, indent=1), encoding="utf-8")
            if menu not in st["done"]:
                st["done"].append(menu)
        elif menu not in st["done"]:
            st["empty"].append(menu)
        print(f"[{k}/{len(todo)}] {menu}: 영상 {len(vids)} → 레시피 +{added} (모두 {len(keep)})")
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(4)   # 제미나이 무료 한도(분당 요청 수) 지키기
    filled = fill_steps()
    n_rec = sum(len(json.loads(p.read_text(encoding="utf-8"))["recipes"]) for p in DATA.glob("*.json"))
    (ROOT / "status.md").write_text(
        f"# 레시피 수집 현황 ({datetime.now(KST):%m/%d %H:%M})\n\n- 요리 {len(st['done'])}개 · 레시피 {n_rec}개\n"
        f"- 오늘 새로 {got_total}개\n- 재료를 못 뽑은 요리 {len(st['empty'])}개\n- 남은 요리 {len([m for m in menus() if m not in st['done'] and m not in st['empty']])}개\n",
        encoding="utf-8")
    print(f"끝: 오늘 레시피 {got_total}개, 전체 {n_rec}개")
    left = len([m for m in menus() if m not in st["done"] and m not in st["empty"]])
    no_steps = sum(1 for p in DATA.glob("*.json") for r in json.loads(p.read_text(encoding="utf-8"))["recipes"] if not r.get("steps"))
    msg = f"오늘 요리 {len(todo)}개 · 레시피 {got_total}개 새로\n전체 요리 {len(st['done'])}개 · 레시피 {n_rec}개\n순서 없는 레시피 {no_steps}개 · 남은 요리 {left}개"
    if left < MAX_MENUS * 2:
        msg += "\n⚠️ 요리 목록이 곧 바닥나요 — 목록 추가 필요"
    notify("🍳 밥판사 레시피 수집", msg)



def notify(title, message):
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return
    try:
        urllib.request.urlopen(urllib.request.Request(
            "https://ntfy.sh/" + topic, data=message.encode("utf-8"),
            headers={"Title": title.encode("utf-8")}, method="POST"), timeout=20).read()
    except Exception as e:
        print("알림 실패:", e)


if __name__ == "__main__":
    main()
