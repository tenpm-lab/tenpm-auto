"""레시피마다 걸리는 시간(분)·인분을 어림해 docs/kkinipick/meta.json 에 채움 (12/25 사장님 "아쉬운 점 다 좋은데?").
영상에 적힌 인분은 data.json 값이 먼저이고, 여기 값은 화면에 '약'만 붙인다(12/30 'AI 어림' 문구 뺌). 하루 한도(429)가 나면 멈추고 다음 날 이어서."""
import json, re, sys, time, pathlib, urllib.request, urllib.error
import collect as C

here = pathlib.Path(__file__).parent
docs = here.parent / "docs" / "kkinipick"
OUT = docs / "meta.json"
BATCH = 40
PROMPT = """아래 레시피마다 집에서 만들 때 걸리는 시간(분, 재료 손질부터 완성까지)과 몇 인분인지 어림해.
- 재료의 양과 만드는 순서를 보고 판단해. 불리기·재우기·숙성이 있으면 그 시간도 넣어.
- m: 5~600 사이 정수(5분 단위), s: 1~10 사이 정수. 판단할 근거가 전혀 없으면 null.
JSON 배열로만 답해: [{"i":번호,"m":30,"s":2}]"""


MODELS = []   # 영상 읽기가 앞의 flash-lite 2개를 쓰므로 여기는 그다음 것부터 (12/29)


def ask(rows):
    if not MODELS:
        MODELS.extend([m for m in C._alts() if "flash-lite" in m][2:] + [C.model()])
    body = "\n\n".join(f"번호 {i}\n요리: {m} / {r['t'][:60]}\n재료: " + ", ".join(f"{g[0]} {g[1]}".strip() for g in r["g"][:20])
                       + "\n순서: " + " / ".join(r["s"]) for i, (m, r) in enumerate(rows))
    def request():
        return urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODELS[0]}:generateContent?key={C.GEM}",
        data=json.dumps({"contents": [{"parts": [{"text": PROMPT + "\n\n" + body}]}],
                         "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    for i in range(8):
        try:
            with urllib.request.urlopen(request(), timeout=180) as r:
                txt = json.loads(r.read())["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(re.search(r"\[.*\]", txt, re.S).group(0))
        except urllib.error.HTTPError as e:
            print("  제미나이", MODELS[0], e.code)
            if e.code in (404, 429) and len(MODELS) > 1:
                MODELS.pop(0)
                continue
            if e.code not in (429, 500, 502, 503, 504):
                return None
            time.sleep(20 * (i + 1))
        except Exception as e:
            print("  실패", type(e).__name__)
            time.sleep(5)
    return None


def main():
    if not C.GEM:
        sys.exit("키 없음: RECIPE_GEMINI_KEY")
    data = json.loads((docs / "data.json").read_text(encoding="utf-8"))
    meta = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    steps = json.loads((docs / "steps.json").read_text(encoding="utf-8"))   # 순서는 12/26부터 따로 저장
    for d in data:
        for r in d["r"]:
            r["s"] = steps.get(r["id"]) or []
    # 인기 있는 것부터
    todo = sorted(((d["m"], r) for d in data for r in d["r"] if r["id"] not in meta and r["s"]), key=lambda x: -x[1]["v"])
    todo = list({r["id"]: (m, r) for m, r in todo}.values())
    print(f"남은 레시피 {len(todo)}개, 모델 {C.model()}")
    fails, start = 0, time.time()
    for k in range(0, len(todo), BATCH):
        if time.time() - start > 45 * 60:  # 작업 제한시간(60분) 전에 저장하고 끝냄
            break
        rows = todo[k:k + BATCH]
        out = ask(rows)
        if out is None:
            fails += 1
            if fails >= 2:
                print("제미나이 한도·오류 → 오늘은 여기까지")
                break
            continue
        fails = 0
        for o in out:
            try:
                _, r = rows[int(o["i"])]
            except (KeyError, ValueError, IndexError, TypeError):
                continue
            m, s = o.get("m"), o.get("s")
            meta[r["id"]] = [m if isinstance(m, int) and 5 <= m <= 600 else 0, s if isinstance(s, int) and 1 <= s <= 10 else 0]
        OUT.write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")
        print(f"  {len(meta)}개 채움")
        time.sleep(6)


if __name__ == "__main__":
    main()
