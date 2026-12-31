"""15분마다 '지금 검색 급상승'을 받아 docs/trend/live.json 에 저장한다.
12/8: 오늘 하루 올라온 검색어 모음(day)과, 사전(data.json)에 있는 단어가 실검에 오르면 표시(hits)도 같이 저장.

출처: 구글 트렌드 한국 급상승 검색어 RSS (공개, 키 필요 없음).
이전 순위와 비교해서 NEW / 상승 표시를 붙인다.
"""
from html import unescape
import json
import os
import re
import urllib.error
import urllib.parse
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
        if not HAN.search(kw):
            continue  # 한글 없는 검색어(외국어)는 뺌
        news = []
        items = [n for n in it.findall("ht:news_item", NS) if HAN.search(text(n, "ht:news_item_title"))]
        for n in items[:3]:
            t, u, s = text(n, "ht:news_item_title"), text(n, "ht:news_item_url"), text(n, "ht:news_item_source")
            if t and u.startswith("http"):
                nw = {"t": t, "u": u, "s": s}
                pic = text(n, "ht:news_item_picture")   # 12/10 사장님 "사진이 있으면 좋을것 같다는데" — 구글 트렌드가 붙인 기사 사진
                if pic.startswith("http"):
                    nw["p"] = pic
                news.append(nw)
        if not news:
            continue  # 한국 기사 없는 건 왜 떴는지 몰라서 뺌
        out.append({"kw": kw, "traffic": text(it, "ht:approx_traffic"), "news": news})
    return out


DATA = Path("docs/trend/data.json")
HAN = re.compile(r"[가-힣]")
MODEL_URL = "https://models.github.ai/inference/chat/completions"
TAGS = ["스포츠", "연예", "방송", "정치", "사회", "경제", "IT", "생활", "날씨", "사건사고", "기타"]
PROMPT = """너는 실시간 검색어 사이트 편집자야. 검색어와 그 시각 기사 제목들을 보고, 사람들이 왜 이걸 검색하는지 한 줄로 알려줘.
규칙:
- 기사 제목에 나온 사실만. 추측·과장 금지. 기사로 알 수 없으면 why 는 빈 문자열.
- why 는 15~38자, 부드러운 말투로 끝냄(~했대요 / ~래요 / ~예요). 따옴표·말줄임표·이모지 없이.
- 사람이면 누군지(직업·팀)를 짧게 넣기. 예: "축구 김민재, 뮌헨과 재계약 새해에 다시 논의한대요"
- tag 는 다음 중 하나: """ + "·".join(TAGS) + """
JSON 한 줄로만 답해: {"why":"...","tag":"..."}"""


SPORT = re.compile(r"SPOTV|스포츠|OSEN|STN|풋볼|베스트일레븐|인터풋볼|마이데일리|엑스포츠")
ENT = re.compile(r"연예|텐아시아|스타뉴스|enews|TV리포트|iMBC|디스패치|뉴스엔|조이뉴스|일간스포츠")


# 분야 나누기 (AI 없이, 기사 제목·언론사 이름으로 점수) — 12/9 사장님 "섹터별로도 볼수있게"
SEC_KW = {
    "스포츠": r"선수|감독|경기|리그|우승|득점|골든|야구|축구|배구|농구|골프|올림픽|월드컵|국가대표|이적|KBO|PBA|LPBA|당구|LCK|홈런|투수|타자|구단|챔피언|분데스|프리미어|K리그|뮌헨|토트넘",
    "연예": r"배우|가수|아이돌|드라마|예능|컴백|앨범|열애|결혼|이혼|유튜버|방송|영화|뮤비|콘서트|시청률|출연|MC|OST|넷플릭스|티빙|웹툰|먹방|며느리|데뷔|♥|멤버|걸그룹|보이그룹|팬미팅",
    "정치": r"대통령|국회|의원|장관|총리|여당|야당|민주당|국민의힘|정부|선거|대선|총선|탄핵|검찰|특검|수사청|외교|정상회담|북한|국방|청와대|대통령실|후보",
    "경제": r"주가|증시|코스피|코스닥|환율|금리|인수|매출|영업이익|실적|상장|부동산|아파트|분양|청약|투자|억 원|조 원|억원|조원|기업|회장|주식|비트코인|코인|연봉|세금|관세|수출|공장|그룹",
    "IT": r"AI|인공지능|챗GPT|아이폰|갤럭시|애플|구글|오픈AI|업데이트|로봇|반도체|우주|스마트폰|게임|앱 |카카오톡|유튜브",
    "생활": r"날씨|한파|폭설|대설|미세먼지|맛집|레시피|여행|축제|할인|쿠폰|건강|다이어트|음식|카페|지하철|버스|기내식|김장|크리스마스|연말|메뉴",
    "사회": r"사건|사고|경찰|체포|구속|화재|사망|숨져|재판|판결|교육청|학교|수능|병원|의사|환자|노조|파업|시위|교사|학생",
}
SEC_ORDER = ["스포츠", "연예", "정치", "경제", "IT", "생활", "사회"]


def sector(kw, news):
    titles = " ".join([kw] + [n.get("t", "") for n in news])
    src = " ".join(n.get("s", "") for n in news)
    # 검색어 자체에 든 말은 3배 (부총리 → 정치)
    sc = {k: len(re.findall(v, titles)) + 2 * len(re.findall(v, kw)) for k, v in SEC_KW.items()}
    if re.search(r"SPOTV|STN|풋볼|베스트일레븐|인터풋볼|점프볼|MHN", src):
        sc["스포츠"] += 1
    if re.search(r"텐아시아|스타뉴스|enews|TV리포트|iMBC|디스패치|뉴스엔|조이뉴스|엑스포츠|마이데일리|OSEN|스포츠조선|스포츠서울|일간스포츠|스포츠경향", src):
        sc["연예"] += 1
    best = max(SEC_ORDER, key=lambda k: (sc[k], -SEC_ORDER.index(k)))
    return best if sc[best] > 0 else "사회"


def sector_more(kw, news, main):
    """두 번째로 어울리는 분야들 (분야 탭 10개 채울 때 씀). 예: 공무원 시험 AI 부정행위 → 사회 + IT"""
    titles = " ".join([kw] + [n.get("t", "") for n in news])
    return [k for k, v in SEC_KW.items() if k != main and re.search(v, titles)]


GNEWS = "https://news.google.com/rss/search?q={q}+when:1d&hl=ko&gl=KR&ceid=KR:ko"
PR = re.compile(r"참가|참여|개최|협약|MOU|업무협약|기부|봉사|캠페인|이벤트|세미나|간담회|위촉|선정|기념|출범식|설명회|박람회|페스타|포토|화보")


def more_news(kw):
    """구글 뉴스에서 그 검색어 최근 하루 기사 제목을 더 받아옴 (키 필요 없음). 실패하면 빈 목록."""
    try:
        q = urllib.parse.quote(f'"{kw}"')
        req = urllib.request.Request(GNEWS.format(q=q), headers={"User-Agent": "Mozilla/5.0 (trend-site)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            root = ET.fromstring(r.read())
        out = []
        for it in root.iter("item"):
            t = (it.findtext("title") or "").strip()
            src = (it.findtext("source") or "").strip()
            if HAN.search(t):
                out.append({"t": t, "s": src})
            if len(out) >= 20:
                break
        return out
    except Exception as ex:
        print("구글 뉴스 실패", kw, type(ex).__name__)
        return []


HANJA = {"韓": "한국", "中": "중국", "美": "미국", "日": "일본", "北": "북한", "與": "여당", "野": "야당", "英": "영국", "佛": "프랑스", "獨": "독일", "露": "러시아", "尹": "윤", "李": "이", "故": "고"}
BAIT = re.compile(r"^(?:경악|충격|대반전|반전|헉|깜짝|속보|단독|무려|결국|드디어|역대급|화제|난리|발칵|기어이|논란|ㄷㄷ+|ㅋㅋ+)\s*[!,.]*\s*|\s*(?:ㄷㄷ+|ㅋㅋ+|ㅠ+|ㅎㅎ+)")
HAPPEN = re.compile(r"대란|지연|결항|마비|중단|먹통|품절|매진|폭등|폭락|급등|급락|오픈런|대박|역대|첫|최초|우승|발표|출시|공개|확정")
IMPER = re.compile(r"(?:라|해|지마|세요|합시다)$")  # '몰래 적어라' 같은 명령·인용 제목은 설명으로 어색 (12/9 기내식)
CUT_END = re.compile(r"(?:지만|는데|더니|면서|으나|인데|라며|이라며|하며|고|에|의|를|을|와|과|로|으로|에서|도|만|는|은|이|가|며)$")


# 한 줄 설명 앞에 붙는 '무슨 일' 꼬리표 — 보자마자 "아 이거구나" 하게 (12/9 사장님 "그냥 보고 오? 할수있게끔")
# 사람 이름 옆에 잘못 붙으면 곤란한 꼬리표(부고·사건·사고·논란·결혼)는 안 씀 — 12/9 '닝닝'에 남의 사망 기사로 '부고'가 붙음
EVENTS = [
    ("우승", r"우승|금메달|신기록|기네스|MVP|골든글러브|GG\b"),
    ("이적", r"이적|FA|재계약|영입|방출|트레이드"),
    ("큰돈", r"인수|수주|조원|억원|상한가|하한가|급등|급락|폭등|폭락"),
    ("신상", r"출시|첫선|컴백|신곡|개봉|론칭|발매|신차"),
    ("발표", r"발표|확정|시행|개정|인상|인하|지원금|합격자"),
]


def event(t):
    for name, pat in EVENTS:
        if re.search(pat, t or ""):
            return name
    return ""


def tidy(p):
    """기사 제목 조각을 읽기 편하게: 한자 약칭 풀기, 낚시 말 빼기, 남은 기호 정리."""
    for k, v in HANJA.items():
        p = p.replace(k, v)
    for _ in range(2):
        p = BAIT.sub("", p).strip()
    p = re.sub(r"[!?~]+$", "", p)
    p = re.sub(r"\s*[,·]\s*$", "", p)
    p = re.sub(r"\s{2,}", " ", p)
    return p.strip(" ,·-")


def clean(t):
    t = re.sub(r"\[[^\]]*\]|【[^】]*】|<[^>]*>|\([^)]*\)", " ", t)      # [단독] (종합) 같은 것
    t = re.sub(r"\s[-|ㅣ]\s[^-|ㅣ]*$", "", t)                              # ' - 언론사' 꼬리
    t = re.sub(r"[\"“”‘’]", "", t).replace("'", "")
    return re.sub(r"\s+", " ", t).strip()


def words(t):
    return {w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", t)}


def headline(kw, news, extra=()):
    """AI 없이 '왜 떴는지' 한 줄.
    12/9 개선: 검색어가 든 기사만 후보 → 기사 여러 개가 같이 말하는 내용(겹치는 낱말이 많은 제목)을 고름.
    행사·홍보성 제목은 깎고, 말줄임(…) 대신 쉼표에서 끊음. 맞는 기사가 없으면 빈칸."""
    toks = [norm(t) for t in re.split(r"[\s·]+", kw) if len(norm(t)) >= 2]
    has = lambda t: norm(kw) in norm(t) or any(k in norm(t) for k in toks)
    allp = [clean(n["t"]) for n in list(news) + list(extra)]
    allp = [t for t in allp if t and has(t)]
    own = [t for t in (clean(n["t"]) for n in news) if t and has(t)]
    # 12/9: 구글 트렌드가 붙여준 기사에 검색어가 있으면 그 기사에서만 고름(더 받은 기사는 '같은 얘기인지' 세는 데만 씀)
    #       — 수면제(신약 출시가 화제인데 다른 사건 기사가 뽑힘) 같은 엉뚱한 설명 막기
    pool = own or allp
    if not pool:
        return {"why": "", "tag": "", "by": "기사"}
    kwset = words(kw)
    ws = [words(t) - kwset for t in pool]
    wa = [words(t) - kwset for t in allp]
    best, bs = "", -99
    for i, t in enumerate(pool):
        q = "?" in t
        parts = [p.strip(" ,.?!") for p in re.split(r"…|\.\.\.|·{2,}|⋯|\s/\s|>|→|\.\.", t) if p.strip(" ,.?!")]
        if not parts:
            continue
        p = next((x for x in parts if norm(kw) in norm(x)), None) or next((x for x in parts if has(x)), parts[0])
        cands = [p]
        k = parts.index(p)
        if k + 1 < len(parts):  # 말줄임(…) 앞뒤가 한 얘기: '기내식 대란…지연율 60%' → 이어 붙인 것도 후보
            cands.append(p + ", " + parts[k + 1])
        cl = [c.strip() for c in p.split(",") if c.strip()]
        if len(cl) > 1:  # 쉼표로 나눈 절: 검색어 든 절 / 그 절 + 다음 절
            for j, c in enumerate(cl):
                if has(c):
                    cands.append(c)
                    if j + 1 < len(cl):
                        cands.append(c + ", " + cl[j + 1])
        agree = min(3, sum(len(ws[i] & w) > 0 for w in wa if w is not wa[allp.index(t)]))   # 같은 얘기 하는 기사 수(최대 3)
        first = 4 if own and t == own[0] else 0   # 구글 트렌드가 첫 번째로 붙인 기사 = 왜 떴는지 제일 가까움
        for c in cands:
            c = tidy(c)
            if len(c) < 8:
                continue
            cut = False
            if len(c) > 40:  # 그래도 길면 낱말에서 끊되, 어색한 끝은 감점
                c = c[:38].rsplit(" ", 1)[0]
                cut = True
            sc = agree * 2 + (3 if norm(kw) in norm(c) else 0) - (4 if PR.search(c) else 0) + (2 if own else 0) + first + (2 if HAPPEN.search(c) else 0) + (1 if re.search(r"\d", c) else 0)
            sc -= (3 if CUT_END.search(c) else 0) + (3 if cut else 0) + (1 if q else 0) + (4 if IMPER.search(c) else 0)
            sc -= max(0, len(c) - 30) * 0.1 + (2 if len(c) < 12 else 0)
            if sc > bs:
                best, bs = c, sc
    src = " ".join(n.get("s", "") for n in news)
    tag = "스포츠" if SPORT.search(src) else ("연예" if ENT.search(src) else "")
    return {"why": best, "tag": tag, "by": "기사", "g": 1 if extra else 0, "ev": event(best), "topic": name(kw, best, [clean(n["t"]) for n in news], sector_hint(news))}


TOPIC_NO = {"출신", "발표", "앞둔", "바뀐", "위한", "관련", "결혼", "신인", "우승", "최초", "단독", "속보", "종합", "포토", "영상", "이게", "그", "또", "확", "결국", "갑자기", "벌써", "다시", "모두", "이번", "올해", "내년", "오늘", "내일"}
STOP_END = re.compile(r"(은|는|이|가|을|를|에|의|로|와|과|한|된|던|운|인|게|고|서|며|면|만|까지|부터|에서|했다|하는|할|던|냐|요|어|해|!|\?|,|”|\"|')$")


def sector_hint(news):
    src = " ".join(n.get("s", "") for n in news)
    return "스포츠" if SPORT.search(src) else ("연예" if ENT.search(src) else "")


PARTICLE = re.compile(r"(으로|에서|에게|까지|부터|이다|의|에|을|를|은|는|와|과)$")
TAIL = re.compile(r"^(와|과|의|에|에서|서|씨|아|야|이|가|은|는|을|를|도|로|으로|위한|들|님|까지|만|처럼|보다|이랑|랑|에게|한테)$")
SURNAME = set("김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예경봉사부가복태목형피두감음빈동온호범좌팽승간상갈단견당화창")


VERBISH = re.compile(r"(다|른|린|진|아|었|았|쳤|겠|며|던|는|ㄴ|ㄹ|↑|↓)$")


def name(kw, why, titles, hint=""):
    out = _name(kw, why, titles, hint)
    m = re.search(re.escape(kw), why or "", re.I)
    return out.replace(kw, m.group(0)) if out and m else out  # lng선 → LNG선


def _name(kw, why, titles, hint=""):
    """12/9 사장님 "둠스데이인데 둠이라고 키워드 잡고 있고, 체포 이런 식이면 이상하잖아. 예전 실시간 검색 같은 느낌으로"
    → 실검판에 보일 이름. ① 검색어가 더 긴 낱말의 일부면 그 낱말로(둠 → 어벤져스 둠스데이)
    ② 체포·방화 같은 일반 낱말이면 기사들이 같이 쓰는 낱말을 붙여 '민주당 폭파 협박 체포' 처럼
    ③ 사람 이름(연예·스포츠)은 앞 낱말 하나(치어리더 안지현). 못 만들면 빈칸 = 검색어 그대로."""
    if not why:
        return ""
    k = norm(kw)
    # ① 더 긴 낱말 속 검색어
    for raw in re.split(r"[\s,·…\"'“”‘’\[\]()]+", why):
        if k and k in norm(raw) and norm(raw) != k:
            parts = [p for p in re.split(r"[:：]", raw) if p]
            word = next((p for p in parts if k in norm(p)), raw)
            rest = norm(word).replace(k, "", 1)
            if TAIL.match(rest) or len(rest) < 2 or len(word) > 10:  # 김민재'와', 조창조'씨' 같은 조사·호칭은 늘린 게 아님
                continue
            word = re.sub(r"(위한|관련|하는)$", "", PARTICLE.sub("", word))
            full = " ".join(parts) if len(parts) > 1 and len(" ".join(parts)) <= 12 else word
            return full
    if " " in kw or len(kw) > 5:
        return ""
    if hint in ("연예", "스포츠") or (2 <= len(kw) <= 3 and kw[0] in SURNAME and re.fullmatch(r"[가-힣]+", kw)):
        return topic(kw, why)  # 사람 이름일 수 있으면 낱말 이어 붙이지 않음(황정민 + 구속 처럼 잘못 읽힐 수 있음)
    # ② 일반 낱말: 기사들이 같이 쓰는 낱말(또는 사건 낱말)을 검색어 가까운 순으로 3개까지
    toks = [t for t in re.split(r"[\s,·…\"'“”‘’\[\]()]+", why) if t]
    others = [norm(t) for t in titles if norm(t) != norm(why)]
    idx = next((i for i, t in enumerate(toks) if k in norm(t)), None)
    if idx is None:
        return topic(kw, why)
    cand = []
    for i, t in enumerate(toks):
        if i == idx:
            continue
        w = PARTICLE.sub("", t) if len(t) > 2 else t
        if not 2 <= len(w) <= 6 or re.search(r"\d", w) or w in TOPIC_NO or STOP_END.search(t) or VERBISH.search(w) or (w.endswith("도") and len(w) < 4) or k in norm(w) or norm(w) in k:
            continue
        shared = sum(norm(w) in o for o in others)
        if shared:
            cand.append((abs(i - idx) - shared * 0.5 + (0 if i < idx else 0.6), i, w))
    if not cand:
        return topic(kw, why)
    pick = sorted(sorted(cand)[:3], key=lambda x: x[1])
    words = [w for _, i, w in pick if i < idx] + [kw] + [w for _, i, w in pick if i > idx]
    out = " ".join(words)
    while len(out) > 14 and len(words) > 2:
        far = max((x for x in pick), key=lambda x: abs(x[1] - idx))
        pick.remove(far)
        words = [w for _, i, w in pick if i < idx] + [kw] + [w for _, i, w in pick if i > idx]
        out = " ".join(words)
    return out


def topic(kw, why):
    """12/9 사장님 "방화 수면제 이렇게만 있으면 내용을 잘 모르잖아" → 한 줄 설명에서 검색어 바로 앞 낱말 1~2개를 붙여
    '부산 도시철도 방화', '에스파 닝닝' 처럼 무슨 얘기인지 보이는 이름을 만듦. 못 만들면 빈칸(검색어 그대로)."""
    if not why or " " in kw or len(kw) > 6:
        return ""
    i = why.find(kw)
    if i <= 0:
        return ""
    pre = why[:i]
    if pre and not pre.endswith(" "):
        return ""
    toks = pre.split()
    got = []
    for t in reversed(toks[-2:]):
        if STOP_END.search(t) or t in TOPIC_NO or re.search(r"\d", t) or not re.search(r"[가-힣A-Za-z]", t) or not 2 <= len(t) <= 9:
            break
        got.insert(0, t)
    if not got:
        return ""
    name = " ".join(got + [kw])
    return name if len(name) <= 13 else ""


AI_OK = [True]

# ── 12/9 제미나이(사장님 무료 키 여러 개, Secrets GEMINI_KEYS 에 쉼표·줄바꿈으로) ──
# 30분마다 '아직 AI 이름이 없는 검색어'만 한 번에 묶어서 1번 부름 → 하루 50번 안팎.
# 키가 없거나 한도·고장이면 지금 방식(기사 제목 다듬기)이 그대로 남음.
GEM_KEYS = [k.strip() for k in re.split(r"[,\s]+", os.environ.get("GEMINI_KEYS", "")) if k.strip()]
GEM_PROMPT = """너는 한국 '실시간 검색어' 편집자야. 검색어마다 기사 제목을 보고 두 가지를 써.
1) name: 예전 네이버 실검처럼 무슨 일인지 바로 보이는 이름. 4~14자. 명사로 끝냄.
   예) 둠 → 어벤져스 둠스데이 예매 / 체포 → 민주당 폭파 협박범 체포 / 기내식 → 대한항공 기내식 대란 / 방화 → 부산 지하철 방화 시도
   사람 이름이면 이름을 꼭 넣고 짧은 설명만(예: 신구 건강 근황, 김정근 배우 데뷔). 기사에 없는 죄·사건을 사람 이름에 붙이지 마.
2) why: 왜 떴는지 한 문장. 15~40자. '~했대요/~래요/~예요'로 끝냄. 기사 제목에 있는 사실만. 숫자·이름은 기사에 있는 것만.
기사들이 서로 다른 얘기면 검색어가 들어간 첫 번째 기사 기준. 모르겠으면 name 과 why 를 빈 문자열로.
3) sec: 이 일이 속한 분야 하나. 연예·스포츠·정치·경제·사회·IT·생활 중에서만.
   운동선수·경기는 스포츠, 배우·가수·방송은 연예, 국회·정당·정부 정책은 정치, 기업·주식·부동산·환율은 경제,
   AI·반도체·앱·통신·로봇은 IT, 날씨·음식·여행·쇼핑·건강·축제는 생활, 사건·사고·재판·교육·노동은 사회.
4) sec2: 그 기사가 정말 다른 분야 뉴스로도 읽힐 때만 0~2개 배열. 애매하면 []. (야구 선수 이적은 스포츠만, 정치 아님)
5) 불륜·이혼·소송·재판·범죄·마약·성범죄·폭행·사망·자살 같은 얘기에 사람 이름이 나오면 그 사람이 당사자인지,
   증인·장소 주인·방송에서 일화를 말한 사람인지 기사 그대로 구분해. '연루' 같은 애매한 말은 쓰지 마.
   당사자가 아니면 name 에 그 사람 이름과 불륜·소송 같은 낱말을 같이 붙이지 마. (예: 송은이 사옥 CCTV 일화)
6) img: 이 일과 연관된 사진 찾기용. {"t":"person","q":"한국어 위키백과 문서 이름"} 또는 {"t":"thing","q":"영어 검색어 2~4단어"}.
   유명인 한 명이 주인공이고 5)번 같은 민감한 얘기가 아닐 때만 person. 그 외(민감한 얘기 포함)는 thing 으로
   상황을 나타내는 평범한 사진 검색어(예: courtroom, olympic stadium, winter fur jacket, kart racing game). 사람 이름은 thing 에 넣지 마.
JSON 배열로만 답해: [{"kw":"검색어","name":"...","why":"...","sec":"...","sec2":[],"img":{"t":"thing","q":"..."}}]"""


def gem_model(key):
    """쓸 수 있는 모델 중 flash-lite(가볍고 무료 한도 큼) → flash 순으로 고름."""
    try:
        with urllib.request.urlopen("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200&key=" + key, timeout=20) as r:
            ms = [m["name"].split("/")[-1] for m in json.loads(r.read()).get("models", [])
                  if "generateContent" in m.get("supportedGenerationMethods", [])]
    except Exception as e:
        print("제미나이 모델 목록 실패:", type(e).__name__)
        return None
    ok = [m for m in ms if m.startswith("gemini") and not re.search(r"image|tts|live|audio|embedding|exp|thinking|computer", m)]
    def rank(m):
        v = re.search(r"gemini-(\d+(?:\.\d+)?)", m)
        return (("flash-lite" in m) * 2 + ("flash" in m), "preview" not in m, float(v.group(1)) if v else 0)
    ok.sort(key=rank, reverse=True)
    return ok[0] if ok else None


def gemini_batch(rows):
    """rows: [(kw, [기사 제목])] → {kw: (name, why)}. 키를 돌아가며 씀."""
    if not GEM_KEYS or not rows:
        return {}
    body_txt = "\n\n".join(f"검색어: {kw}\n" + "\n".join("- " + t for t in ts[:4]) for kw, ts in rows)
    start = int(datetime.now().timestamp() // 1800) % len(GEM_KEYS)
    for n in range(len(GEM_KEYS)):
        key = GEM_KEYS[(start + n) % len(GEM_KEYS)]
        model = gem_model(key)
        if not model:
            continue
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
            data=json.dumps({"contents": [{"parts": [{"text": GEM_PROMPT + "\n\n" + body_txt}]}],
                             "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
            txt = j["candidates"][0]["content"]["parts"][0]["text"]
            arr = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
            print(f"제미나이 {model} 키{(start + n) % len(GEM_KEYS) + 1}: {len(arr)}개")
            return {str(a.get("kw", "")).strip(): (str(a.get("name", "")).strip(), str(a.get("why", "")).strip(),
                    str(a.get("sec", "")).strip(), [x for x in (a.get("sec2") or []) if isinstance(x, str)],
                    a.get("img") if isinstance(a.get("img"), dict) else {})
                    for a in arr if isinstance(a, dict)}
        except urllib.error.HTTPError as e:
            print("제미나이 실패", e.code, "→ 다음 키")   # 429 = 한도
        except Exception as e:
            print("제미나이 실패", type(e).__name__, "→ 다음 키")
    return {}


def page_meta(url):
    """기사 페이지에서 요약(og:description)과 대표 사진(og:image)만 읽음. 실패하면 빈 값."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ttudung-bot)"})
        with urllib.request.urlopen(req, timeout=8) as r:
            raw = r.read(300000)
        html = raw.decode("utf-8", "ignore")
        if "charset=euc-kr" in html[:3000].lower():
            html = raw.decode("euc-kr", "ignore")
        def meta(*names):
            for nm in names:
                m = re.search(r'<meta[^>]+(?:property|name)=["\']' + re.escape(nm) + r'["\'][^>]*content=["\']([^"\']+)', html, re.I) \
                    or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\']' + re.escape(nm) + r'["\']', html, re.I)
                if m:
                    return unescape(m.group(1)).strip()
            return ""
        img = meta("og:image", "twitter:image")
        if img.startswith("//"):
            img = "https:" + img
        return {"d": re.sub(r"\s+", " ", meta("og:description", "description"))[:400], "img": img if img.startswith("https://") else ""}
    except Exception:
        return {"d": "", "img": ""}


STORY_PROMPT = """너는 한국 실검 사이트 '뚜둥'의 뉴스 정리 담당이야. 검색어마다 여러 언론사 기사 제목이 있어.
(기사 요약문이 같이 있으면 그것도 써.) 이걸 읽고 30초 안에 읽히는 '무슨 일인지' 정리를 써. 사람들이 다른 사이트로 안 가도 알 수 있게.
- 3~5문장, 전체 150~300자(재료가 적으면 최소 3문장). 한 문장은 짧게(40자 안팎). 순서: 무슨 일 → 왜 화제 → 앞으로 볼 것(기사에 있을 때만).
- 말투는 '~했어요 / ~래요 / ~예요'.
- 기사 제목에 나온 사실만 써. 숫자·이름·날짜는 제목에 있는 것만. 짐작·평가·감정·비난은 쓰지 마.
- 사람 이름이 나오면 기사에 나온 사실만, 기사에 없는 죄·사건·소문을 붙이지 마.
- 불륜·소송·범죄·사망 같은 얘기면 그 사람이 당사자인지, 증인·장소 주인·일화를 말한 사람인지 분명히 써. '연루' 같은 애매한 말은 쓰지 마.
- 꼭 '한 줄 설명'과 같은 사건 하나만 써. 같은 검색어라도 다른 사건 기사(예: 모기 → 다른 나라 환자 이야기)는 섞지 마. 부족하면 문장 수를 줄여(최소 2문장).
- 숫자는 기사 제목에 적힌 모양 그대로(1,000억이면 1,000억).
JSON 배열로만 답해: [{"kw":"검색어","story":"..."}]"""


def gemini_story(rows):
    """rows: [(kw, 한줄설명, [기사 제목 여러 개])] → {kw: story}. 12/10 사장님 "30초 정도로 기사를 재구성… 다른데로 유입을 뺏기는게 별로" """
    if not GEM_KEYS or not rows:
        return {}
    body_txt = "\n\n".join(f"검색어: {kw}\n한 줄 설명: {wy}\n" + "\n".join("- " + t for t in ts[:20]) for kw, wy, ts in rows)
    start = int(datetime.now().timestamp() // 1800 + 1) % len(GEM_KEYS)
    for n in range(len(GEM_KEYS)):
        key = GEM_KEYS[(start + n) % len(GEM_KEYS)]
        model = gem_model(key)
        if not model:
            continue
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
            data=json.dumps({"contents": [{"parts": [{"text": STORY_PROMPT + "\n\n" + body_txt}]}],
                             "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                j = json.loads(r.read())
            txt = j["candidates"][0]["content"]["parts"][0]["text"]
            arr = json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
            print(f"30초 정리 {model}: {len(arr)}개")
            return {str(a.get("kw", "")).strip(): re.sub(r"\s+", " ", str(a.get("story", ""))).strip() for a in arr if isinstance(a, dict)}
        except urllib.error.HTTPError as e:
            print("30초 정리 실패", e.code, "→ 다음 키")
        except Exception as e:
            print("30초 정리 실패", type(e).__name__, "→ 다음 키")
    return {}


def story_ok(story, titles):
    """지어낸 숫자·영문이 없고 길이가 맞는지."""
    src = norm(" ".join(titles))
    if not (45 <= len(story) <= 380) or len(re.findall(r"[.!?]", story)) < 2 or "연루" in story:
        return False
    for tok in re.findall(r"\d[\d.,]*", story):
        if norm(tok.rstrip(".,")) not in src:
            return False
    for tok in re.findall(r"[A-Za-z]{2,}", story):
        if norm(tok) not in src:
            return False
    return True


def ai_ok(kw, name, why, titles):
    """AI 가 지어낸 건 버림: 길이, 숫자·영문 이름이 기사에 있는지."""
    src = norm(" ".join(titles))
    if not (2 <= len(name) <= 18 and 8 <= len(why) <= 60):
        return False
    if "연루" in name + why:   # 12/15 '송은이 불륜 소송 연루' — 당사자인지 흐리는 말은 안 씀
        return False
    for tok in re.findall(r"\d[\d.,]*", name + " " + why):
        if norm(tok.rstrip(".,")) not in src:
            return False
    for tok in re.findall(r"[A-Za-z]{2,}", name + " " + why):
        if norm(tok) not in src:
            return False
    return True


def explain(kw, news):
    """GitHub Models(무료, 액션 기본 토큰)로 '왜 떴는지' 한 줄. 실패하면 None."""
    tok = os.environ.get("GITHUB_TOKEN")
    if not tok or not AI_OK[0]:
        return None
    body = {
        "model": "openai/gpt-4.1-mini",
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": "검색어: " + kw + "\n기사 제목:\n" + "\n".join("- " + n["t"] for n in news)},
        ],
    }
    req = urllib.request.Request(MODEL_URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": "Bearer " + tok, "Content-Type": "application/json",
        "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "tenpm-trend"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            raw = r.read().decode("utf-8", "replace")
        if not raw.startswith("{"):
            AI_OK[0] = False  # 무료 AI가 막혀 있음(12/8: 'OK'만 옴) → 이번엔 기사 제목으로
            return None
        txt = json.loads(raw)["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", txt, re.S)
        j = json.loads(m.group(0)) if m else {}
        why = re.sub(r"\s+", " ", str(j.get("why", ""))).strip().strip('"\'')
        tag = j.get("tag") if j.get("tag") in TAGS else "기타"
        if not (5 <= len(why) <= 60):
            return {"why": "", "tag": tag}
        return {"why": why, "tag": tag}
    except urllib.error.HTTPError as e:
        print("설명 실패:", kw, e.code, e.read()[:200])
        return None
    except Exception as e:
        print("설명 실패:", kw, type(e).__name__, str(e)[:120])
        return None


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


UA = {"User-Agent": "ttudung-bot/1.0 (https://ttudung.com)"}


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=12) as r:
        return json.loads(r.read())


def free_image(iq):
    """12/15 사장님 "연관만 되면 크게 상관 없어" → 저작권 걱정 없는 사진 먼저.
    person = 한국어 위키백과 대표 사진(자유 이용 사진만), thing = Openverse(상업 이용 가능한 CC 사진).
    돌려줌: {"u": 큰 사진, "s": 작은 사진, "by": 지은이, "lic": 라이선스, "src": 원본 쪽} 또는 {}. 429 면 None."""
    q = (iq or {}).get("q", "").strip()
    if not q:
        return {}
    try:
        if iq.get("t") == "person":
            j = _get("https://ko.wikipedia.org/w/api.php?action=query&format=json&redirects=1&prop=pageimages"
                     "&piprop=name&pilicense=free&titles=" + urllib.parse.quote(q))
            name_ = next((pg.get("pageimage") for pg in j.get("query", {}).get("pages", {}).values() if pg.get("pageimage")), "")
            if not name_:
                return {}
            j = _get("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url|extmetadata"
                     "&iiurlwidth=900&titles=" + urllib.parse.quote("File:" + name_))
            ii = next(iter(j.get("query", {}).get("pages", {}).values()), {}).get("imageinfo", [{}])[0]
            em = ii.get("extmetadata", {})
            by = re.sub(r"<[^>]+>", "", em.get("Artist", {}).get("value", "")).strip()[:40]
            u = ii.get("thumburl") or ii.get("url", "")
            if not u:
                return {}
            return {"u": u, "s": u, "by": by, "lic": em.get("LicenseShortName", {}).get("value", "")[:20],
                    "src": ii.get("descriptionurl", "")}
        j = _get("https://api.openverse.org/v1/images/?format=json&license_type=commercial&mature=false&page_size=10&q="
                 + urllib.parse.quote(q))
        rs = [r for r in j.get("results", []) if (r.get("width") or 0) >= 600 and r.get("url", "").startswith("https://")]
        rs.sort(key=lambda r: ((r.get("width") or 0) >= (r.get("height") or 0), r.get("width") or 0), reverse=True)  # 가로 사진 먼저
        if not rs:
            return {}
        r = rs[0]
        lic = ("CC " + str(r.get("license", "")).upper() + " " + str(r.get("license_version", "") or "")).strip()
        return {"u": r["url"], "s": r.get("thumbnail") or r["url"], "by": str(r.get("creator") or "")[:40],
                "lic": lic.replace("CC CC0", "CC0").replace("CC PDM", "PD"), "src": r.get("foreign_landing_url", "")}
    except urllib.error.HTTPError as e:
        print("무료 사진 실패", e.code, q)
        return None if e.code == 429 else {}
    except Exception as e:
        print("무료 사진 실패", type(e).__name__, q)
        return {}


def main():
    prev, prev_items = {}, []
    if OUT.exists():
        try:
            prev_items = json.loads(OUT.read_text(encoding="utf-8")).get("items", [])
            for i, x in enumerate(prev_items):
                prev[x["kw"]] = i + 1
        except Exception:
            pass
    items = parse(fetch())[:20]
    why = {}
    if OUT.exists():
        try:
            why = json.loads(OUT.read_text(encoding="utf-8")).get("why", {})
        except Exception:
            pass
    asked = 0
    for x in items:
        w = why.get(x["kw"])
        # 처음 보거나, 지난번에 설명을 못 만든 건 기사가 바뀌었을 수 있으니 다시 (한 번에 최대 12개)
        if (w is None or w.get("by") == "기사" or (not w.get("why") and w.get("n", 0) < 3)) and asked < 20:
            r = explain(x["kw"], x["news"]) or headline(x["kw"], x["news"], more_news(x["kw"]))
            asked += 1
            if r is not None:
                r["n"] = (w or {}).get("n", 0) + 1
                if (w or {}).get("ai"):
                    r["ai"] = w["ai"]   # AI 검사에서 떨어진 횟수는 이어감 (다시 세면 빠졌던 게 또 나옴 — 광주fc)
                why[x["kw"]] = r
    keep = {x["kw"] for x in items}
    why = dict([(k, v) for k, v in why.items() if k not in keep][-600:] + [(k, why[k]) for k in keep if k in why])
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
    # 최근 12시간 검색어 모음 (날짜가 바뀌어도 이어짐) — 10개 채우기용
    recent = []
    if OUT.exists():
        try:
            recent = json.loads(OUT.read_text(encoding="utf-8")).get("recent", [])
        except Exception:
            pass
    cut = (now - timedelta(hours=72)).strftime("%Y-%m-%d %H:%M")  # 12/9 사장님 "10개를 무조건 채워줘야지" → 분야 탭 채우기용으로 3일치
    stamp = now.strftime("%Y-%m-%d %H:%M")
    rk = {r["kw"]: r for r in recent if r["at"] >= cut}
    for x in items:
        rk[x["kw"]] = {"kw": x["kw"], "news": x["news"], "at": stamp}
    recent = list(rk.values())
    day = [d for d in day if HAN.search(d["kw"]) and any(HAN.search(n.get("t", "")) for n in d.get("news", []))]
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
    # 걸러내서 10개가 안 되면, 오늘 먼저 올라왔던 검색어 중 최근 것으로 10개 채움 (12/9 사장님)
    if len(items) < 10:
        have = {x["kw"] for x in items}
        rest = sorted([d for d in day if d["kw"] not in have], key=lambda d: (d["last"], -d["best"]), reverse=True)
        for d in rest[: 10 - len(items)]:
            items.append({"kw": d["kw"], "traffic": "", "news": d.get("news", []), "mark": "down"})
            have.add(d["kw"])
        for x in sorted(recent, key=lambda r: r["at"], reverse=True):  # 자정 직후엔 최근 12시간 목록에서
            if len(items) >= 10:
                break
            if x["kw"] not in have:
                items.append({"kw": x["kw"], "traffic": "", "news": x["news"], "mark": "down"})
                have.add(x["kw"])
    # 순위 변동 몇 계단(d: +는 올라감) + 분야 (12/9 사장님 "몇계단 올라갔는지 내려갔는지")
    for i, x in enumerate(items):
        rank = i + 1
        before = prev.get(x["kw"])
        if before is None and x.get("mark") == "down":
            x["d"] = 0
        else:
            x["mark"] = "new" if before is None else ("up" if before > rank else ("down" if before < rank else "same"))
            x["d"] = (before - rank) if before else 0
        x["sec"] = sector(x["kw"], x.get("news", []))
    for d in day:
        d["sec"] = sector(d["kw"], d.get("news", []))
        d["sec2"] = sector_more(d["kw"], d.get("news", []), d["sec"])
    for r_ in recent:
        r_["sec"] = sector(r_["kw"], r_.get("news", []))
        r_["sec2"] = sector_more(r_["kw"], r_.get("news", []), r_["sec"])
    g = 0
    for d in day:  # 순위에서 빠진 오늘 검색어도 한 줄 설명 (구글 뉴스 더 받기는 한 번에 30개까지, 한 번 받은 건 다시 안 받음)
        w = why.get(d["kw"])
        if w is None or (w.get("by") == "기사" and not w.get("g")):
            ex = more_news(d["kw"]) if g < 30 else []
            g += 1
            why[d["kw"]] = headline(d["kw"], d.get("news", []), ex)
    for d in day:  # 실검판 이름은 매번 다시(분야까지 보고: 연예·스포츠 = 사람 이름일 수 있어 앞 낱말만)
        w = why.get(d["kw"])
        if w and w.get("by") == "기사":
            w["topic"] = name(d["kw"], w.get("why", ""), [clean(n["t"]) for n in d.get("news", [])], d.get("sec", ""))
    # 12/9 AI 이름·한 줄 (제미나이 키가 있을 때만). 아직 AI 글이 없는 오늘 검색어, 높이 오른 순으로 한 번에 20개까지
    if GEM_KEYS:
        now_rank = {x["kw"]: i for i, x in enumerate(items)}   # 지금 실검판에 떠 있는 것부터
        todo = [d for d in sorted(day, key=lambda d: (now_rank.get(d["kw"], 99), d.get("best", 99)))
                if ((why.get(d["kw"]) or {}).get("by") != "AI" or not (why.get(d["kw"]) or {}).get("sec")
                     or (d["kw"] in now_rank and now_rank[d["kw"]] < 10 and not (why.get(d["kw"]) or {}).get("iq")
                         and not (why.get(d["kw"]) or {}).get("iqt")))   # 12/15 사진 검색어가 없는 지금 10개도 한 번 다시
                and (why.get(d["kw"]) or {}).get("ai", 0) < 3
                and any(re.search(r"[가-힣]", n.get("t", "")) for n in d.get("news", []))][:20]
        got = gemini_batch([(d["kw"], [clean(n["t"]) for n in d.get("news", [])]) for d in todo])
        for d in todo:
            w = why.setdefault(d["kw"], {"why": "", "tag": "", "by": "기사"})
            if got:
                w["iqt"] = 1
            nm, wy, sc, sc2, iq = (list(got.get(d["kw"], ())) + ["", "", "", [], {}])[:5]
            titles = [clean(n["t"]) for n in d.get("news", [])]
            if got and nm and wy and ai_ok(d["kw"], nm, wy, titles):
                why[d["kw"]] = {"why": wy, "topic": nm, "tag": w.get("tag", ""), "by": "AI", "ev": event(wy),
                                "sec": sc if sc in SEC_ORDER else "", "sec2": [x for x in sc2 if x in SEC_ORDER and x != sc][:2]}
                for k_ in ("img", "imgs", "imgu", "imgt", "p", "fi", "ft", "iqt", "story", "sd", "st"):   # 사진 찾은 기록은 그대로 둠
                    if k_ in w:
                        why[d["kw"]][k_] = w[k_]
                if iq.get("t") in ("person", "thing") and str(iq.get("q", "")).strip():
                    why[d["kw"]]["iq"] = {"t": iq["t"], "q": str(iq["q"]).strip()[:40]}
            elif got:
                w["ai"] = w.get("ai", 0) + 1   # AI 가 못 쓰거나 검사에서 떨어짐 → 3번까지만 다시
        # 12/9 사장님 "그래 그렇게 하자" → 분야도 AI 가 정한 걸로 (낱말로 나누면 정치 탭에 야구 선수가 섞였음)
        for d in list(day) + list(recent) + list(items):
            w = why.get(d["kw"]) or {}
            if w.get("by") == "AI" and w.get("sec") in SEC_ORDER:
                d["sec"] = w["sec"]
                d["sec2"] = w.get("sec2", [])
        # 12/9 사장님 "신뢰도가 없는 자료는 그냥 제외해버리고, 다음 걸로 채우는게 맞지 않아?"
        # → AI 가 못 쓰거나 검사(기사에 없는 숫자·영문)에서 떨어진 검색어는 실검판에서 빼고, AI 글이 있는 다음 검색어로 10개 채움
        bad = lambda k: (why.get(k) or {}).get("by") != "AI" and (why.get(k) or {}).get("ai", 0) >= 1
        if True:   # AI 를 이번에 안 불렀어도 늘 거름
            drop = [x["kw"] for x in items if bad(x["kw"])]
            seen_n, keep = set(), []
            for x in items:   # '래미안 원베일리'·'래미안원베일리' 처럼 띄어쓰기만 다른 건 하나만
                if not bad(x["kw"]) and norm(x["kw"]) not in seen_n:
                    keep.append(x)
                    seen_n.add(norm(x["kw"]))
            items[:] = keep
            have = {x["kw"] for x in items}
            for d in sorted(day, key=lambda d: (d["last"], -d.get("best", 99)), reverse=True):
                if len(items) >= 10:
                    break
                if d["kw"] not in have and norm(d["kw"]) not in seen_n and (why.get(d["kw"]) or {}).get("by") == "AI":
                    seen_n.add(norm(d["kw"]))
                    items.append({"kw": d["kw"], "traffic": "", "news": d.get("news", []), "mark": "down", "d": 0, "sec": d.get("sec", "")})
                    have.add(d["kw"])
            if drop:
                print("믿기 어려워 뺀 검색어:", ", ".join(drop))
        # 12/10 30초 정리: 지금 실검판에 떠 있고 AI 한 줄이 있는데 정리가 없는 것, 한 번에 10개까지 (두 번 실패하면 그만)
        st_todo = [x for x in items if (why.get(x["kw"]) or {}).get("by") == "AI" and (not why[x["kw"]].get("story") or why[x["kw"]].get("sd") != today)
                   and (why[x["kw"]].get("st", 0) < 2 or why[x["kw"]].get("sd") != today)][:10]
        if st_todo:
            rows = []
            for x in st_todo:
                ts = [clean(n["t"]) for n in x.get("news", [])]
                # 12/10 사장님 "30초 분량의 기사 재구성이 안되어 있네" → 제목만으론 짧아서 기사 요약문(og:description)도 재료로, 대표 사진도 같이
                w0 = why[x["kw"]]
                for n in x.get("news", [])[:3]:
                    m = page_meta(n["u"])
                    if m["d"]:
                        ts.append(clean(m["d"]))
                    if m["img"] and not w0.get("img"):
                        w0["img"], w0["imgs"], w0["imgu"] = m["img"], n.get("s", ""), n["u"]
                ts += [clean(n["t"]) for n in more_news(x["kw"]) if clean(n["t"]) not in ts]
                x["_ts"] = ts
                rows.append((x["kw"], why[x["kw"]].get("why", ""), ts))
            sts = gemini_story(rows)
            for x in st_todo:
                w = why[x["kw"]]
                stv = sts.get(x["kw"], "")
                if stv and story_ok(stv, x["_ts"]):
                    w["story"], w["sd"], w["st"] = stv, today, 0
                elif sts:
                    if stv:
                        print("30초 정리 뺌:", x["kw"], stv[:80])
                    if w.get("sd") != today:
                        w.pop("story", None)
                        w["st"] = 0
                    w["st"] = w.get("st", 0) + 1
                    w["sd"] = today
                x.pop("_ts", None)
            print("30초 정리:", sum(1 for x in st_todo if why[x["kw"]].get("story")), "/", len(st_todo))
        for x in items[:10]:   # 30초 정리를 안 거친 검색어도 대표 사진은 한 번 찾아봄
            w = why.get(x["kw"])
            if w and not w.get("img") and not w.get("imgt") and x.get("news"):
                n = x["news"][0]
                m = page_meta(n["u"])
                w["imgt"] = 1
                if m["img"]:
                    w["img"], w["imgs"], w["imgu"] = m["img"], n.get("s", ""), n["u"]
        print("AI 이름 예:", " / ".join(f'{d["kw"]}→{why[d["kw"]].get("topic")}' for d in todo[:8] if why.get(d["kw"], {}).get("by") == "AI"))
    # 12/15 무료 사진(위키백과·Openverse) 먼저 — 지금 실검판 10개 중 아직 안 찾은 것, 한 번에 6개까지, 검색어마다 한 번만
    fcnt = 0
    for x in items[:10]:
        w = why.get(x["kw"])
        if fcnt >= 6 or not w or w.get("fi") or w.get("ft") or not w.get("iq"):
            continue
        fcnt += 1
        fi = free_image(w["iq"])
        if fi is None:   # 한도(429) → 다음 차례에
            break
        w["ft"] = 1
        if fi:
            w["fi"] = fi
    if fcnt:
        print("무료 사진 찾기:", fcnt, "개")
    # 12/10 분야 탭의 지난 검색어도 사진이 나오게: 실검판에 있을 때 구글 기사 작은 사진을 why 에 남겨 둠
    for x in items:
        pic = next((n.get("p") for n in (x.get("news") or []) if n.get("p")), "")
        if pic and why.get(x["kw"]) is not None and not why[x["kw"]].get("p"):
            why[x["kw"]]["p"] = pic
    # 12/10 사장님 "기사 하나에는 사진이 있지않겠어..?" → 실검판에서 내려간 검색어도 기사 대표 사진(og:image)을 찾아 둠. 한 번에 25개, 검색어마다 한 번만
    tried = 0
    for x in list(day) + list(recent):
        w = why.get(x["kw"])
        if tried >= 25 or not w or w.get("img") or w.get("p") or w.get("imgt") or not x.get("news"):
            continue
        w["imgt"] = 1
        for n in x["news"][:2]:
            tried += 1
            m = page_meta(n["u"])
            if m["img"]:
                w["img"], w["imgs"], w["imgu"] = m["img"], n.get("s", ""), n["u"]
                break
    print("지난 검색어 사진 찾기:", tried, "개 기사 확인")
    print("한 줄 설명 예:", " / ".join(f'{d["kw"]}={why.get(d["kw"], {}).get("why", "")}' for d in day[:15]))
    uniq = {}
    for x in items:   # 12/31 같은 검색어는 저장 전에 하나로
        uniq.setdefault(norm(x["kw"]), x)
    items = list(uniq.values())
    data = {
        "date": today,
        "day": day,
        "why": why,
        "recent": recent,
        "hits": hits_for([d["kw"] for d in day]),
        "updated": now.strftime("%Y-%m-%d %H:%M"),
        "source": {"t": "구글 트렌드 한국 급상승 검색어", "u": "https://trends.google.co.kr/trending?geo=KR"},
        "items": items,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)}개 저장: " + ", ".join(re.sub(r"\s+", " ", x["kw"]) for x in items[:10]))


if __name__ == "__main__":
    main()
