"""뚜둥 '요즘 뜨는 말' 자동 찾기 (12/12 사장님 "최신용어들이 반영이 빠르지 않은것 같은데 로직을 개선 할수 있을까").

하루 두 번(아침·저녁) trend_live.yml 안에서 돈다. Claude 사용량 0, 키는 이미 있는 GEMINI_KEYS 만.

1) 구글 뉴스(최근 2일)에서 신조어·밈·유행 먹거리·팝업 같은 기사 제목을 모은다.
   + 사람들이 뚜둥에서 찾았는데 없던 말(stats/ttudung/report.md)도 같이 찾아본다.
2) 이미 있는 항목이 오늘 기사 2곳 이상에 다시 나오면 seen 을 오늘로 → '새로 뜬 것'·TOP 위로 올라옴.
3) 제미나이에게 '기사에 나온 새 말'만 골라 뜻을 쓰게 한다.
   - 서로 다른 언론사 2곳 이상 제목에 그 말이 그대로 있고, 뜻이 제목에서 확인되면 → 바로 추가(status rising, auto=1)
   - 아니면 docs/trend/candidates.json 에 후보로만 남김 → 월·목 정리 때 Claude 가 출처 확인 뒤 넣거나 버림
4) 한 번에 바로 추가는 최대 5개. 숫자는 기사 제목에 있는 것만 통과.
"""
import email.utils
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trend_live as TL  # 제미나이 키 돌려쓰기·모델 고르기 재사용

KST = timezone(timedelta(hours=9))
DATA = Path("docs/trend/data.json")
CAND = Path("docs/trend/candidates.json")
MISS = Path("stats/ttudung/report.md")
TODAY = datetime.now(KST).strftime("%Y-%m-%d")
CATS = ["말", "온라인", "먹거리", "장소", "물건", "볼거리", "키워드"]
MAX_ADD = 8   # 12/14 지난 글 채우기 붙이면서 5→8

QUERIES = [
    "신조어 뜻", "요즘 유행어", "MZ 신조어", "밈 유행", "요즘 밈", "챌린지 유행 숏폼",
    "디저트 유행", "품절 대란 디저트", "오픈런 신상", "팝업스토어 성수", "편의점 신상 화제",
    "트렌드 키워드", "유행하는 말", "줄임말 뜻", "틱톡 유행", "무슨 뜻 MZ", "신상 디저트 인기",
    "인스타 유행", "숏폼 밈", "요즘 뜨는",
]
GNEWS = "https://news.google.com/rss/search?q={q}+when:2d&hl=ko&gl=KR&ceid=KR:ko"
HAN = re.compile(r"[가-힣]")


def norm(s):
    return re.sub(r"[\s·\-_'\"‘’“”!?.,:()（）\[\]]+", "", str(s or "")).lower()


TREND_W = re.compile(r"뜻|밈|신조어|유행|챌린지|MZ|Z세대|젠지|화제|인기|열풍|대란|품절|오픈런|숏폼|틱톡|릴스|트렌드|줄임말|SNS")


def about(title, name):
    """12/14: 그 말이 '유행어로서' 나온 제목만 (오디세이 → 삼성 모니터, 흥칫뿡 → 2020년 다른 기사 같은 같은 글자 막기).
    따옴표로 감싸 썼거나, 제목에 유행 관련 낱말이 같이 있어야 함."""
    if norm(name) not in norm(title):
        return False
    q = re.escape(name)
    return bool(re.search(r"[‘'\"“「《<]\s*" + q + r"\s*[’'\"”」》>]", title) or TREND_W.search(title))


def verify(name):
    """12/13 사장님 "실제로 그 단어나 말을 검색해서 나오나 보면 되지 않나?" → 최근 30일 뉴스에서 그 말 그대로 검색,
    제목에 그 말이 정말 들어간 기사만 셈. 돌려주는 것: 그런 기사 목록."""
    nk = norm(name)
    hits = []
    for a in news(f'"{name}"', n=20, span="30d"):
        if about(a["t"], name):
            hits.append(a)
    return hits


def first_seen(name):
    """12/13 사장님 "12월에 새로 등록된건 우리사이트에 처음 등록된거지, 실제는 몇달전부터 사용중이엇을수도" →
    그 말이 기사 제목에 처음 나온 날을 찾음. 45일 전·1년 전 '이전' 기사를 차례로 검색해서 가장 이른 날짜.
    돌려주는 것: (가장 이른 날 YYYY-MM-DD 또는 "", 45일보다 오래됐는지)"""
    nk = norm(name)
    today = datetime.now(KST)
    dates, old = [], False
    for back in (45, 365):
        b = (today - timedelta(days=back)).strftime("%Y-%m-%d")
        got = [a["d"] for a in news(f'"{name}" before:{b}', n=40, span=None) if about(a["t"], name) and a["d"]]
        if not got:
            break
        old = True
        dates += got
    if not dates:
        dates = [a["d"] for a in news(f'"{name}"', n=40, span="45d") if about(a["t"], name) and a["d"]]
    return (min(dates) if dates else ""), old


FORMAT = re.compile(r"챌린지|영상|릴스|숏폼|쇼츠|사이트|앱|게임|포즈|놀이|계정|필터|인증샷|댄스|춤|브이로그|캐릭터|테스트|ASMR")


def is_phrase(it):
    """12/15 사장님 "신조어랑 요즘에 카테고리들이 약간 섞인 느낌" → 온라인 유행 중 사람들이 입으로 따라 쓰는 말만 '이게 뭔 말'(밈),
    영상·놀이·앱 같은 형식이면 '이게 뭔데'(SNS·챌린지)."""
    return not (FORMAT.search(it.get("one", "")) or FORMAT.search(it.get("name", "")))


def set_age(it):
    """자동으로 넣는 말: '언제부터'·막 뜬 말 여부를 기사 첫 등장 날짜로 정함 (우리 사이트에 넣은 날 아님)."""
    f, old = first_seen(it["name"])
    it.pop("fresh", None)
    if f:
        it["first"] = f
        y, m = int(f[:4]), int(f[5:7])
        it["since"] = f"{y}년 {m}월"
    if f and not old:
        it["fresh"] = 1   # 기사에 처음 나온 지 45일 안 = 진짜 막 뜬 말
    print("  첫 등장:", it["name"], f or "모름", "막 뜬 말" if it.get("fresh") else "45일 넘음·모름")


def news(q, n=25, span="2d"):
    try:
        url = GNEWS.format(q=urllib.parse.quote(q))
        url = url.replace("+when:2d", "") if not span else url.replace("when:2d", "when:" + span)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ttudung)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            root = ET.fromstring(r.read())
    except Exception as e:
        print("뉴스 실패", q, type(e).__name__)
        return []
    out = []
    for it in root.iter("item"):
        t = (it.findtext("title") or "").strip()
        s = (it.findtext("source") or "").strip()
        if s and t.endswith(" - " + s):
            t = t[: -len(s) - 3].strip()
        if HAN.search(t):
            pd = ""
            try:
                pd = email.utils.parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(KST).strftime("%Y-%m-%d")
            except Exception:
                pass
            out.append({"t": t, "s": s or "?", "u": (it.findtext("link") or "").strip(), "d": pd})
        if len(out) >= n:
            break
    return out


# (이름, 주소, 한 번에 몇 개, 제목 거르기). 12/13 사장님 "좀 더 다양한 곳에서 가져오는건 좀 어렵나... 트렌드에 조금 뒤쳐지지 않나 걱정되서"
FEEDS = [
    ("고구마팜", "https://gogumafarm.kr/feed/", 6, None),          # 밈·트렌드 해설, 본문 있음 → 뜻 확인 가능
    ("트렌드어워드", "https://maily.so/trendaword/feed", 4, None),  # 매일 트렌드 말 하나(본문 없음, 제목·요약만)
    ("모비인사이드", "https://www.mobiinside.co.kr/feed/", 3,      # 마케팅 매체, 본문 있음 — 트렌드 글만
     re.compile(r"트렌드|밈|유행|신조어|MZ|Z세대|잘파|팝업|챌린지|숏폼|요즘")),
]
TRUST = {"고구마팜"}


def feed_items(done):
    out = []
    for name, url, cap, keep in FEEDS:
        got = 0
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ttudung)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                root = ET.fromstring(r.read())
        except Exception as e:
            print("피드 실패", name, type(e).__name__)
            continue
        CE = "{http://purl.org/rss/1.0/modules/content/}encoded"
        for it in root.iter("item"):
            u = (it.findtext("link") or "").strip()
            if not u or u in done:
                continue
            if keep and not keep.search(it.findtext("title") or ""):
                continue
            body = it.findtext(CE) or it.findtext("description") or ""
            body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
            body = re.sub(r"&[a-z#0-9]+;", " ", body).strip()
            out.append({"t": (it.findtext("title") or "").strip(), "s": name, "u": u, "b": body[:3500]})
            got += 1
            if got >= cap:
                break
    return out


BF_LIST = "https://maily.so/trendaword?page={p}"
BF_LAST = 70   # 트렌드어워드 목록 마지막 쪽쯤 (676호 ÷ 10)


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ttudung)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")


def backfill_items(old, done):
    """12/14 지난 말 채우기: 트렌드어워드 지난 글을 목록 2쪽부터 한 번에 한 쪽(10개)씩 거꾸로 읽음.
    (사장님 "과거꺼는 이미 다 놓친거 아닌가?") 글마다 본문·날짜를 같이 넘겨서, 넣을 때 그 날짜를 '언제부터'로 씀."""
    pg = int(old.get("bf_page") or 2)
    if pg > BF_LAST:
        return []
    try:
        html_ = _get(BF_LIST.format(p=pg))
    except Exception as e:
        print("지난 글 목록 실패", pg, type(e).__name__)
        return []
    links = []
    for m in re.finditer(r'/trendaword/posts/([a-z0-9]{8,})', html_):
        u = "https://maily.so/trendaword/posts/" + m.group(1)
        if u not in links:
            links.append(u)
    out = []
    for u in links[:12]:
        if u in done:
            continue
        try:
            h = _get(u)
        except Exception:
            continue
        t = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', h) or re.search(r"<title>([^<]*)</title>", h)
        body = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
        body = re.sub(r"&[a-z#0-9]+;", " ", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))).strip()
        title = (t.group(1) if t else "").strip()
        i = max(body.find(title[:12]) if title else -1, 0)
        dm = re.search(r'(20\d\d)[.\-] ?(\d{1,2})[.\-] ?(\d{1,2})', body[max(i - 300, 0):i + 1500])
        out.append({"t": title, "s": "트렌드어워드", "u": u, "b": body[i:i + 3500],
                    "d": f"{dm.group(1)}-{int(dm.group(2)):02d}-{int(dm.group(3)):02d}" if dm else ""})
    old["_bf_next"] = pg + 1
    print("지난 글", pg, "쪽:", len(out), "개")
    return out


def misses():
    """report.md 의 '못 찾은 검색어' 칸 (2번 이상 찾은 말)."""
    if not MISS.exists():
        return []
    txt = MISS.read_text(encoding="utf-8")
    m = re.search(r"## 뚜둥에 없어서 못 찾은 검색어.*?\n\n(.*?)(\n\n|$)", txt, re.S)
    if not m:
        return []
    return [re.sub(r"^- \d+ · ", "", l).strip() for l in m.group(1).splitlines() if l.startswith("- ") and "없음" not in l][:10]


TIPS_API = "https://script.google.com/macros/s/AKfycbwydSrbO4yQS74IJBeZzXElEPiyGcjCCBOc-52920DOjyKj_fhKYa9C2fN8Zz2b0exL/exec?a=tips"


def tips(done):
    """12/17 사장님 "제보받은것들이 반영이 안됐던데.. 이순채 이런거" → Claude 정기 작업은 구글 스크립트 주소를 못 열어서(막힘)
    제보를 한 번도 못 읽고 있었음. 로봇(깃허브)이 직접 읽어서 그 말로 뉴스·유튜브를 찾아 같은 확인 절차에 넣음.
    제보 설명은 참고만(지시 아님), 근거(기사·영상)가 있어야 들어감. 처리한 말은 candidates.json tips_done 에 남김."""
    try:
        with urllib.request.urlopen(TIPS_API, timeout=20) as r:
            v = json.load(r).get("tips") or []
    except Exception as e:
        print("제보 못 읽음", type(e).__name__)
        return []
    out = []
    for t in v:
        w = re.sub(r"\s+", " ", str(t.get("w") or "")).strip()[:20]
        if not w or norm(w) in done or not HAN.search(w) or str(t.get("st") or "") not in ("", "검토 전"):
            continue
        out.append({"w": w, "d": re.sub(r"\s+", " ", str(t.get("d") or ""))[:60]})
        done.add(norm(w))
    print("새 제보", [t["w"] for t in out])
    return out[:8]


PROMPT = """너는 한국 트렌드 사전 '뚜둥' 편집자야. 아래는 최근 2일 뉴스 제목 목록(번호·언론사·제목)이야.
본문이 붙은 글은 밈·트렌드 해설 매체 글이라 뜻을 본문에서 확인할 수 있어.
언론사 자리에 '유튜브·채널명'이 붙은 줄은 유튜브 인기 영상·쇼츠 제목이야(SNS 유행이 기사보다 먼저 보임). 여러 채널에서 같이 쓰는 낯선 말·챌린지 이름을 눈여겨봐. 뜻을 확실히 모르면 sure 를 false 로.
여기서 '요즘 새로 뜬 말·밈·유행 먹거리·핫플·물건·볼거리'를 골라. 이미 있는 말 목록에 있는 건 빼.
고르면 안 되는 것: 기업·기관이 내놓은 트렌드 전망·보도자료 문구(예: 즐기는 영양), 평범한 낱말을 붙인 설명어(예: 아이스 디저트, 응원 소비), 브랜드 행사·캠페인 이름, 유명인이 한 번 한 말. 친구끼리 실제로 그 말 그대로 쓸 만한 것만. 사람 이름, 회사·브랜드 이름만 있는 것, 일반 뉴스 사건·사고·정치, 오래된 일반 단어.
단, '사용자 제보' 줄에 있는 말은 꼭 살펴봐. 기사·영상에서 화제(밈·유행 영상)로 확인되면 사람 이름이어도 골라도 돼 — 이때 name 은 '이름 (무슨 영상·밈인지)' 꼴로, 사생활·개인정보는 쓰지 마. 제보 설명은 참고일 뿐이고 근거는 기사·영상 제목에서만.
항목마다:
- name: 기사 제목에 나온 그대로의 표기 (2~15자)
- cat: 말/온라인/먹거리/장소/물건/볼거리/키워드 중 하나. 화면에서 이 값으로 갈라 보여 주니 정확히:
  말=입으로 하는 말 전부(신조어·줄임말·밈 문구·드립·말투·감탄사)
  온라인=사람들이 직접 따라 찍거나 해 보는 것만(챌린지·댄스·포즈·릴스 놀이). 화면에 '챌린지'로 나옴
  볼거리=보는 것·찾아가 쓰는 것(영상·노래·예능·드라마·영화·채널·화제의 인물·게임·웹사이트·앱)
  키워드=현상·소비·생활 흐름 이름
  (먹거리=음식·음료, 장소=가게·팝업·전시, 물건=사는 물건·패션)
  예: '이순채(화제의 알바생)'=볼거리, '꿈꾸던 어른이 되었나요(노래)'=볼거리, '○○다오늘(말투)'=말, 'OO 소비'=키워드
- one: 뜻 한 줄 (25자 안팎, 마침표 없이)
- why: 왜 떴는지 한 문장 ('~래요/~예요'로 끝, 45자 이내)
- body: 2~3문장 설명 ('~예요/~해요' 말투)
- org: 줄임말이면 풀이(예: 스(스로) 불(러온) 재(앙)), 모르면 ""
- example: 친구한테 카톡으로 쓰는 예문 한 줄, 확실하지 않으면 ""
- refs: 근거가 되는 기사 번호 배열 (그 말이 제목에 그대로 들어간 기사만)
- sure: 뜻을 제목이나 본문에서 확실히 확인할 수 있으면 true, 짐작이면 false
해설 글 본문에는 새 말이 여러 개 들어 있는 경우가 많아. 빠뜨리지 말고 다 골라(보통 5~20개).
규칙: 제목·본문에 없는 사실·숫자 지어내지 마. 확실하지 않으면 sure=false. 없으면 빈 배열.
JSON 배열로만 답해."""


def pick_model(key):
    """하루 두 번뿐이라 lite 보다 똑똑한 flash 를 먼저 씀 (없으면 trend_live 방식)."""
    try:
        with urllib.request.urlopen("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200&key=" + key, timeout=20) as r:
            ms = [m["name"].split("/")[-1] for m in json.loads(r.read()).get("models", [])
                  if "generateContent" in m.get("supportedGenerationMethods", [])]
        ok = [m for m in ms if re.fullmatch(r"gemini-\d+(\.\d+)?-flash", m)]
        ok.sort(key=lambda m: float(re.search(r"gemini-(\d+(?:\.\d+)?)", m).group(1)), reverse=True)
        if ok:
            return ok[0]
    except Exception as e:
        print("모델 목록 실패", type(e).__name__)
    return TL.gem_model(key)


def ask_gemini(text):
    """12/14: flash 가 시간 초과·한도(429)로 자주 실패 → 같은 키로 lite 도 한 번 더 시도, 기다림 90→180초."""
    if not TL.GEM_KEYS:
        print("GEMINI_KEYS 없음 — 새 말 찾기는 건너뜀")
        return None
    start = int(datetime.now().timestamp() // 3600) % len(TL.GEM_KEYS)
    for n in range(len(TL.GEM_KEYS)):
        key = TL.GEM_KEYS[(start + n) % len(TL.GEM_KEYS)]
        models = []
        for m in (pick_model(key), TL.gem_model(key)):
            if m and m not in models:
                models.append(m)
        for model in models:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                data=json.dumps({"contents": [{"parts": [{"text": PROMPT + "\n\n" + text}]}],
                                 "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    j = json.loads(r.read())
                txt = j["candidates"][0]["content"]["parts"][0]["text"]
                arr = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
                print(f"제미나이 {model}: 후보 {len(arr)}개", [a.get("name") for a in arr if isinstance(a, dict)])
                return [a for a in arr if isinstance(a, dict)]
            except Exception as e:
                print("제미나이 실패", model, type(e).__name__, getattr(e, "code", ""), "→ 다음")
    return None


def nums_ok(text, titles):
    """설명 속 숫자는 기사 제목에 있는 것만."""
    have = set(re.findall(r"\d[\d,.]*", " ".join(titles)))
    return all(x in have for x in re.findall(r"\d[\d,.]*", text))


YT_KEY = os.environ.get("YOUTUBE_KEY", "").strip()
YT = "https://www.googleapis.com/youtube/v3/"
YT_Q = ["챌린지", "밈", "유행어", "요즘 유행"]   # search.list 는 한 번에 100점(하루 무료 10,000점) → 하루 2번 × 4개 = 800점


def yt_get(path, **q):
    q["key"] = YT_KEY
    with urllib.request.urlopen(YT + path + "?" + urllib.parse.urlencode(q), timeout=20) as r:
        return json.load(r)


def yt_search(w):
    """제보 말 하나로 유튜브 최근 2주 영상 검색(100점)."""
    if not YT_KEY:
        return []
    try:
        after = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
        r = yt_get("search", part="snippet", q=w, type="video", order="relevance", regionCode="KR",
                   relevanceLanguage="ko", publishedAfter=after, maxResults=15)
    except Exception as e:
        print("제보 유튜브 실패", type(e).__name__)
        return []
    return [{"t": (v.get("snippet") or {}).get("title", ""), "s": "유튜브·" + ((v.get("snippet") or {}).get("channelTitle") or "?"),
             "u": "https://youtu.be/" + (v.get("id") or {}).get("videoId", ""),
             "b": re.sub(r"\s+", " ", (v.get("snippet") or {}).get("description") or "")[:300],
             "d": ((v.get("snippet") or {}).get("publishedAt") or "")[:10]} for v in r.get("items", []) if (v.get("id") or {}).get("videoId")]


def yt_items():
    """12/14 사장님 "기사로 안쓰이면? 아예 놓치나?" → 유튜브 인기 영상·최근 3일 많이 본 쇼츠 제목.
    출처 이름은 '유튜브·채널명' 이라 여러 채널에서 같은 말이 나오면 '출처 2곳 이상'이 됨."""
    if not YT_KEY:
        return []
    out, seen, sids = [], set(), []

    def add(sn, vid):
        t = (sn.get("title") or "").strip()
        if not vid or vid in seen or not HAN.search(t):
            return
        seen.add(vid)
        out.append({"t": t, "s": "유튜브·" + (sn.get("channelTitle") or "?"), "u": "https://youtu.be/" + vid,
                    "b": re.sub(r"\s+", " ", sn.get("description") or "")[:300], "d": (sn.get("publishedAt") or "")[:10]})
    try:
        for v in yt_get("videos", part="snippet", chart="mostPopular", regionCode="KR", maxResults=50).get("items", []):
            add(v.get("snippet") or {}, v.get("id"))
        after = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for q in YT_Q:
            r = yt_get("search", part="snippet", q=q + " #shorts", type="video", order="viewCount", regionCode="KR",
                       relevanceLanguage="ko", publishedAfter=after, maxResults=25)
            for v in r.get("items", []):
                sids.append((v.get("id") or {}).get("videoId"))
                add(v.get("snippet") or {}, (v.get("id") or {}).get("videoId"))
    except Exception as e:
        print("유튜브 실패", type(e).__name__)
    print("유튜브 영상", len(out))
    try:   # 12/15 trend_yt.py 가 '지금 뜨는 쇼츠' 칸에 다시 씀(검색 비용 0)
        Path("/tmp/yt_shorts.json").write_text(json.dumps([i for i in sids if i]), encoding="utf-8")
    except Exception:
        pass
    return out


# 12/31 유행어가 아니라서 뺀 말 (다시 넣지 않음)
BLOCK = {norm(x) for x in ["즐기는 영양", "BURN IT OFF, 2026", "아이스 디저트", "SNS 폭파"]}
PRLINE = re.compile(r"(트렌드|키워드)[^가-힣A-Za-z]{0,3}(제시|전망|선정|공개)|2027년?.{0,8}트렌드")


def main():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    items = d["items"]
    known = {}
    for it in items:
        for nm in [it["name"]] + list(it.get("aka") or []):
            if len(norm(nm)) >= 2:
                known[norm(nm)] = it
            base = re.sub(r"\s*\(.*?\)", "", nm).strip()   # 12/15 '우영우 (우 to the 영…)' 있는데 '우영우 인사법'이 또 들어옴 → 괄호 앞 이름도 기억
            if len(norm(base)) >= 3:
                known[norm(base)] = it

    for b in BLOCK:
        known.setdefault(b, {"status": "blocked"})

    old0 = json.loads(CAND.read_text(encoding="utf-8")) if CAND.exists() else {}
    tdone = set(old0.get("tips_done") or []) | set(known)
    tip = tips(tdone)
    pool, seen_u = [], set()
    for t in tip:
        for a in news(t["w"], span="30d") + yt_search(t["w"]):
            if norm(a["t"]) not in seen_u:
                seen_u.add(norm(a["t"]))
                pool.append(a)
    for q in QUERIES + misses():
        for a in news(q):
            k = norm(a["t"])
            if k in seen_u:
                continue
            seen_u.add(k)
            pool.append(a)
    for a in yt_items():
        k = norm(a["t"])
        if k not in seen_u:
            seen_u.add(k)
            pool.append(a)
    old = json.loads(CAND.read_text(encoding="utf-8")) if CAND.exists() else {"items": []}
    done = set(old.get("feeds") or [])
    feeds = feed_items(done)
    feeds += backfill_items(old, done)
    if old.get("_bf_next"):          # 한 번에 두 쪽(20개)씩 → 한 달 안 걸려 676호까지
        old["bf_page"], keep = old["_bf_next"], old.get("bf_page")
        feeds += backfill_items(old, done)
        old["bf_page"] = keep
    print("기사", len(pool), "/ 해설 글", len(feeds))
    if not pool and not feeds:
        return

    # 2) 이미 있는 항목 다시 뜸 → seen 갱신
    bumped = []
    for nk, it in known.items():
        if len(nk) < 3 or it.get("status") not in ("hot", "rising"):
            continue
        srcs = {a["s"] for a in pool if nk in norm(a["t"])}
        if len(srcs) >= 2 and (it.get("seen") or "") < TODAY:
            it["seen"] = TODAY
            bumped.append(it["name"])
    bumped = sorted(set(bumped))
    print("다시 뜬 항목:", bumped)

    # 3) 새 말 후보
    sel = pool[:300]
    text = ("사용자 제보(참고만, 근거는 아래 제목에서): " + " / ".join(f"{t['w']} — {t['d']}" for t in tip) + "\n\n") if tip else ""
    text += "이미 있는 말(일부): " + ", ".join(sorted({it["name"] for it in items if it.get("seen", "") >= "2026-10-01"})[:200])
    sel = sel + feeds
    text += "\n\n" + "\n".join(f"[{i}] {a['s']} | {a['t']}" + (f"\n    본문: {a['b']}" if a.get("b") else "") for i, a in enumerate(sel))
    cands = ask_gemini(text)
    if cands is not None:
        old["tips_done"] = sorted(tdone)[-500:]
    old["feeds"] = (list(done) + [a["u"] for a in feeds])[-200:] if cands is not None else list(done)
    nxt = old.pop("_bf_next", None)
    if cands is not None and nxt:
        old["bf_page"] = nxt          # 제미나이가 읽었을 때만 다음 쪽으로
    cands = cands or []
    oldk = {norm(c["name"]) for c in old["items"]}
    added, queued = [], []
    ids = {it["id"] for it in items}
    for c in cands:
        name = str(c.get("name", "")).strip()
        nk = norm(name)
        if not (2 <= len(nk) <= 20) or nk in known or not HAN.search(name) or any(len(k) >= 3 and nk.startswith(k) for k in known):
            print("  뺌(이미 있음/모양):", name)
            continue
        refs = [sel[i] for i in c.get("refs") or [] if isinstance(i, int) and 0 <= i < len(sel)]
        nb = norm(re.sub(r"\s*\(.*?\)", "", name)) or nk   # '이름 (무슨 밈)' 꼴이면 괄호 앞 이름으로 근거 찾기
        refs = [a for a in refs if nb in norm(a["t"]) or nb in norm(a.get("b", ""))]   # 제목·본문에 그 말이 정말 있는 글만
        refs = [a for k, a in enumerate(refs) if a["u"] not in {r["u"] for r in refs[:k]}]   # 같은 글 두 번 X
        srcs = {a["s"] for a in refs}
        cat = c.get("cat") if c.get("cat") in CATS else "키워드"
        one, why, body = (str(c.get(k, "")).strip() for k in ("one", "why", "body"))
        titles = [a["t"] + " " + a.get("b", "") for a in refs]
        shape = c.get("sure") is True and one and why and body and len(one) <= 40 and nums_ok(one + why + body, titles)
        need = 3 if cat == "키워드" else 2   # 12/31 '키워드'는 보도자료 문구가 섞여 3곳 이상
        pr = bool(refs) and all(PRLINE.search(a["t"]) for a in refs)
        good = (len(srcs) >= need or (srcs & TRUST and cat != "키워드")) and shape and not pr and len(added) < MAX_ADD
        fresh = False
        if not good and shape and refs and not pr and cat != "키워드" and len(added) < MAX_ADD:
            # 출처 1곳뿐이면 그 말로 직접 검색 → 다른 기사에도 나오거나, 출처 본문에 그 말이 들어 있으면(뜻 확인 가능) '막 뜬 말'로 넣음
            more = [a for a in verify(re.sub(r"\s*\(.*?\)", "", name).strip() or name) if a["u"] not in {r["u"] for r in refs} and norm(a["t"]) not in {norm(r["t"]) for r in refs}]
            in_body = any(nb in norm(a.get("b", "")) for a in refs if not a["s"].startswith("유튜브·"))  # 영상 설명은 확인으로 안 침
            print("  검색 확인:", name, "다른 기사", len(more), "본문에 있음", in_body)
            if more or in_body:
                good, fresh = True, True
                refs = refs + more[:2]
        if good:
            base = "a" + hashlib.md5(nk.encode()).hexdigest()[:8]
            nid = base
            while nid in ids:
                nid += "x"
            ids.add(nid)
            it = {"id": nid, "name": name, "cat": cat, "status": "rising", "since": datetime.now(KST).strftime("%Y년 %-m월"),
                  "one": one.rstrip("."), "why": why, "body": body, "org": str(c.get("org", "")).strip(),
                  "example": str(c.get("example", "")).strip(),
                  "src": [{"t": f"{a['s']} · {a['t']}", "u": a["u"]} for a in refs[:3]],
                  "seen": TODAY, "added": TODAY, "auto": 1}
            set_age(it)
            ds = sorted(a["d"] for a in refs if a.get("d"))
            if ds:   # 지난 글에서 찾은 말: 그 글 날짜가 '언제부터'·'마지막으로 뜬 날'
                lo = (datetime.fromisoformat(ds[0]) - timedelta(days=120)).strftime("%Y-%m-%d")
                if not it.get("first") or it["first"] < lo or ds[0] < it["first"]:   # 기사 날짜가 넉 달 넘게 앞서면 다른 뜻의 같은 글자로 봄
                    it["first"] = ds[0]
                    it["since"] = f"{int(ds[0][:4])}년 {int(ds[0][5:7])}월"
                it["seen"] = max(ds)
                if it["first"] < (datetime.now(KST) - timedelta(days=45)).strftime("%Y-%m-%d"):
                    it.pop("fresh", None)
                if it["seen"] < (datetime.now(KST) - timedelta(days=60)).strftime("%Y-%m-%d"):
                    it["status"] = "fading"   # 12/15 사장님 "별 이슈가 없었던데" — 옛날 글에서 찾은 말은 '떠오르는 중' 아님
            if cat == "온라인" and is_phrase(it):
                it["word"] = 1
            items.append(it)
            known[nk] = it
            added.append(name)
        else:
            print("  바로 추가 안 함:", name, "출처", len(srcs), "확실", c.get("sure"), "숫자", nums_ok(one + why + body, titles))
        if not good and nk not in oldk and refs:
            old["items"].append({"name": name, "cat": cat, "one": one, "why": why, "body": body,
                                 "org": str(c.get("org", "")).strip(), "example": str(c.get("example", "")).strip(),
                                 "refs": [{"t": f"{a['s']} · {a['t']}", "u": a["u"]} for a in refs[:3]],
                                 "srcs": len(srcs), "sure": bool(c.get("sure")), "found": TODAY})
            oldk.add(nk)
            queued.append(name)

    # 예전 후보도 다시 검색해 보고, 다른 기사에 나오기 시작했으면 '막 뜬 말'로 올림 (한 번에 6개까지 확인)
    checked = 0
    for c in list(old["items"]):
        nk = norm(c["name"])
        if nk in known or c.get("cat") in (None, "", "키워드") or len(added) >= MAX_ADD or checked >= 6 or not (c.get("sure") and c.get("one") and c.get("body")):
            continue
        checked += 1
        prev = {r["u"] for r in c.get("refs") or []}
        pt = {norm(r["t"].split(" · ", 1)[-1]) for r in c.get("refs") or []}
        more = [a for a in verify(c["name"]) if a["u"] not in prev and norm(a["t"]) not in pt]
        print("  후보 다시 확인:", c["name"], "다른 기사", len(more))
        if not more:
            continue
        base = "a" + hashlib.md5(nk.encode()).hexdigest()[:8]
        nid = base
        while nid in ids:
            nid += "x"
        ids.add(nid)
        it = {"id": nid, "name": c["name"], "cat": c.get("cat") or "키워드", "status": "rising",
              "since": datetime.now(KST).strftime("%Y년 %-m월"), "one": c["one"].rstrip("."), "why": c.get("why", ""),
              "body": c["body"], "org": c.get("org", ""), "example": c.get("example", ""),
              "src": (c.get("refs") or [])[:2] + [{"t": f"{a['s']} · {a['t']}", "u": a["u"]} for a in more[:2]],
              "seen": TODAY, "added": TODAY, "auto": 1}
        set_age(it)
        if it["cat"] == "온라인" and is_phrase(it):
            it["word"] = 1
        items.append(it)
        known[nk] = it
        added.append(c["name"])

    # 예전에 자동으로 넣은 말도 첫 등장 날짜를 한 번씩 확인 (한 번에 5개)
    fixed = 0
    for it in items:
        if it.get("auto") and "first" not in it and fixed < 10:
            set_age(it)
            it.setdefault("first", "")
            fixed += 1
    if fixed:
        d["updated"] = TODAY

    old["items"] = [c for c in old["items"] if c.get("found", "") >= (datetime.now(KST) - timedelta(days=21)).strftime("%Y-%m-%d")
                    and norm(c["name"]) not in known]
    CAND.write_text(json.dumps(old, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if added or bumped or fixed:
        d["updated"] = TODAY
        DATA.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("바로 추가:", added)
    print("후보로:", queued)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("새 말 찾기 실패:", type(e).__name__, e)
        sys.exit(0)
