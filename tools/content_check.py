# -*- coding: utf-8 -*-
"""내용 점검 로봇 (제미나이 무료 한도). 12/26 사장님 "내용중에 잘못된게 없는지 … 앞으로 발생하지 않게".
① 밥판사: 제목에 요리 이름이 안 보이는 영상이 정말 그 요리인지 확인 → 아니면 그 요리에서 뺌.
② 뚜둥: 로봇(auto)이 쓴 말 설명을 출처 원문과 다시 대조 → 원문과 다르면 고침(원문 근거 문장이 실제로 있을 때만),
   확인 못 하면 목록에만 올림(지우지 않음). 같은 출처에서 같은 것을 두 번 넣었으면 하나로 합침.
한 번 본 것은 표시해 두고 다시 안 봄. 한도가 끝나면 다음 날 이어서. 결과는 stats/company/content.md."""
import glob, html, json, os, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone(timedelta(hours=9)))
KEYS = [k.strip() for k in re.split(r"[,\s]+", os.environ.get("GEMINI_KEYS", "")) if k.strip()]
RKEY = os.environ.get("RECIPE_GEMINI_KEY", "").strip()
DATA = "docs/trend/data.json"
_models = {}


def load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return d


def models(key):
    if key not in _models:
        with urllib.request.urlopen("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200&key=" + key, timeout=20) as r:
            ms = [m["name"].split("/")[-1] for m in json.load(r).get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
        ok = [m for m in ms if re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-lite)?", m)]
        ok.sort(key=lambda m: float(re.search(r"\d+(\.\d+)?", m).group(0)), reverse=True)
        _models[key] = ok[:4]
    return _models[key]


DEADLINE = time.time() + int(os.environ.get("CHECK_MIN") or 25) * 60   # 시간이 다 되면 저장하고 다음 날 이어서
DEAD = set()   # 한도가 끝난 (키, 모델)은 다시 부르지 않음


def ask(keys, prompt):
    """JSON 배열 답. 모든 키·모델이 막히거나 시간이 다 되면 None."""
    if time.time() > DEADLINE:
        return None
    for key in keys:
        try:
            ms = models(key)
        except Exception as e:
            print("모델 목록 실패", type(e).__name__)
            continue
        for m in ms:
            if (key, m) in DEAD or time.time() > DEADLINE:
                continue
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}",
                data=json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                                 "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    txt = json.load(r)["candidates"][0]["content"]["parts"][0]["text"]
                time.sleep(5)
                return json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
            except Exception as e:
                print("제미나이 실패", m, type(e).__name__, getattr(e, "code", ""), flush=True)
                if getattr(e, "code", 0) in (403, 404, 429):
                    DEAD.add((key, m))
                time.sleep(3)
    return None


# ── 밥판사 ──
DISH_PROMPT = """요리 영상이 분류된 요리에 맞는지 검사해. 줄마다 번호 | 요리 이름 | 영상 제목 | 재료.
그 영상이 '그 요리'(같은 요리의 다른 이름·변형 포함. 예: 달걀찜=계란찜, 콩자반=검은콩조림, 감자 고로케=크로켓)를 만드는 영상이면 ok true,
다른 요리를 만드는 영상이면(예: 파스타 칸에 리조또, 무나물 칸에 무생채) ok false. 제목만으로 모르면 재료로 판단하고, 그래도 모르면 true.
JSON 배열로만: [{"i":0,"ok":true}]
"""


def flat(s):
    return re.sub(r"[^가-힣a-zA-Z]", "", s).lower()


def recipe(report):
    files = {p: load(p) for p in sorted(glob.glob("recipe/data/*.json"))}
    todo = [(p, r) for p, d in files.items() for r in d["recipes"] if not r.get("mc") and flat(d["menu"]) not in flat(r["title"])]
    done = cut = 0
    block = load("recipe/menu_block.json", {})
    for s in range(0, len(todo), 40):
        part = todo[s:s + 40]
        lines = "\n".join(f"{i} | {files[p]['menu']} | {r['title'][:90]} | {', '.join(x['n'] for x in r.get('ing') or [])[:150]}" for i, (p, r) in enumerate(part))
        ans = ask([RKEY] if RKEY else KEYS[:1], DISH_PROMPT + lines)
        if ans is None:
            break
        got = {a.get("i"): a.get("ok") for a in ans if isinstance(a, dict)}
        wrong = [i for i in range(len(part)) if got.get(i) is False]
        if len(wrong) > len(part) * 0.6:
            print("틀림이 너무 많음 → 이 묶음은 안 건드림", len(wrong))
            continue
        for i, (p, r) in enumerate(part):
            if i not in got:
                continue
            done += 1
            r["mc"] = 1
            if i in wrong:
                cut += 1
                menu = files[p]["menu"]
                files[p]["recipes"] = [x for x in files[p]["recipes"] if x is not r]
                block.setdefault(menu, []).append(r["id"])
                report.append(f"| 밥판사 | {menu} | 다른 요리 영상이라 뺌: {r['title'][:60].replace('|', ' ')} |")
        for p in {p for p, _ in part}:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(files[p], f, ensure_ascii=False, indent=1)
    with open("recipe/menu_block.json", "w", encoding="utf-8") as f:
        json.dump(block, f, ensure_ascii=False, sort_keys=True)
    return f"밥판사 영상 {done}개 확인, {cut}개 뺌 (남은 것 {len(todo) - done})"


# ── 뚜둥 ──
FACT_PROMPT = """너는 사실 확인 담당이야. 아래 '원문' 하나에서 뽑아 쓴 사전 항목들을 원문과 대조해.
항목마다 verdict:
- "ok": 원문 내용과 맞음(표현이 달라도 뜻이 같으면 ok).
- "fix": 원문에 적힌 것과 분명히 다름(뜻·유래·대상이 틀림, 원문에 없는 사실을 지어냄). one(25자 안팎, 마침표 없이)·why('~래요/~예요' 45자 이내)·body(2~3문장 '~예요/~해요')를 원문에 있는 내용만으로 다시 쓰고,
  evidence 에 근거가 된 원문 문장 일부(10~40자)를 '글자 그대로' 복사.
- "unsure": 원문에서 그 말을 확인할 수 없음.
여러 항목이 사실 같은 것(같은 유행의 다른 이름)이면 나중 것에 same_as 로 남길 항목의 id 를 써.
JSON 배열로만: [{"id":"..","verdict":"ok","one":"","why":"","body":"","evidence":"","same_as":""}]
"""


def squash(s):
    return re.sub(r"\s+", "", s)


def page(url):
    """본문을 읽을 수 있는 출처만(뉴스 모음 주소·영상은 못 읽음)."""
    if re.search(r"news\.google\.com|youtu", url):
        return ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ttudung)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            h = r.read().decode("utf-8", "ignore")
    except Exception:
        return ""
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def trend(report):
    d = load(DATA)
    items = d["items"]
    by_id = {i["id"]: i for i in items}
    groups = {}
    for i in items:
        if i.get("auto") and not i.get("fc") and i.get("src"):
            groups.setdefault(i["src"][0]["u"], []).append(i)
    # 화면에 많이 보이는 것(새 것)부터
    order = sorted(groups.items(), key=lambda g: (any(x.get("status") != "fading" for x in g[1]), max(x.get("added", "") for x in g[1])), reverse=True)
    done = fixed = merged = unsure = 0
    drop = set()
    def save():
        d["items"] = [i for i in items if i["id"] not in drop]
        with open(DATA, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False, indent=1) + "\n")

    for url, group in order:
        save()
        body = page(url)
        titles = "\n".join(s["t"] for x in group for s in x["src"])
        src = f"{titles}\n{body[:24000]}"
        rows = json.dumps([{k: x.get(k, "") for k in ("id", "name", "one", "why", "body")} for x in group], ensure_ascii=False)
        ans = ask(KEYS, f"{FACT_PROMPT}\n[원문]\n{src}\n\n[항목]\n{rows}")
        if ans is None:
            break
        mine = {x["id"]: x for x in group}
        for a in ans:
            x = mine.get(a.get("id")) if isinstance(a, dict) else None
            if not x:
                continue
            done += 1
            x["fc"] = NOW.strftime("%Y-%m-%d")
            keep = mine.get(a.get("same_as"))
            if keep and keep is not x and keep["id"] not in drop:
                keep["aka"] = sorted(set((keep.get("aka") or []) + [x["name"]]))
                drop.add(x["id"])
                merged += 1
                report.append(f"| 뚜둥 | {x['name']} | '{keep['name']}'과 같은 것이라 합침 |")
            elif a.get("verdict") == "fix":
                ev = squash(str(a.get("evidence", "")))
                new = {k: str(a.get(k, "")).strip() for k in ("one", "why", "body")}
                if body and len(ev) >= 8 and ev in squash(src) and all(new.values()) and len(new["one"]) <= 40:
                    report.append(f"| 뚜둥 | {x['name']} | 고침: {x['one']} → {new['one']} |")
                    x.update(new)
                    x.pop("example", None)
                    fixed += 1
                else:
                    unsure += 1
                    report.append(f"| 뚜둥 | {x['name']} | 틀렸을 수 있음(근거 부족, 사람 확인 필요) |")
            elif a.get("verdict") == "unsure":
                unsure += 1
                report.append(f"| 뚜둥 | {x['name']} | 원문에서 확인 못 함 |")
    save()
    left = sum(1 for i in d["items"] if i.get("auto") and not i.get("fc"))
    return f"뚜둥 자동 항목 {done}개 확인: 고침 {fixed} · 합침 {merged} · 확인 필요 {unsure} (남은 것 {left})"


def main():
    report, heads, errors = [], [], []
    only = sys.argv[1:] or ["recipe", "trend"]
    for fn in (recipe, trend):
        if fn.__name__ not in only:
            continue
        try:
            heads.append(fn(report))
        except Exception as e:
            errors.append(f"{fn.__name__}: {type(e).__name__} {e}")
    os.makedirs("stats/company", exist_ok=True)
    old = ""
    try:
        old = open("stats/company/content.md", encoding="utf-8").read()[:30000]
    except FileNotFoundError:
        pass
    with open("stats/company/content.md", "w", encoding="utf-8") as f:
        f.write(f"## 내용 점검 {NOW:%m/%d %H:%M}\n\n" + "\n".join(f"- {h}" for h in heads + errors)
                + "\n\n| 사이트 | 항목 | 한 일 |\n|---|---|---|\n" + "\n".join(report) + "\n\n" + old)
    print("\n".join(heads + errors))
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
