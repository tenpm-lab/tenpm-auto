"""시험(12/29): 영상에서 분량 읽기 — 지금 방식(저화질+순서 겸용) vs 분량 전용(기본 화질).
설명란에 분량이 적힌 레시피의 분량을 가리고 물어본 뒤 맞는지 비교. 저장 안 함."""
import json, random, re, time, urllib.request, urllib.error
import collect as C

NEW = """이 요리 영상에서 재료별 분량만 찾아. 말로 한 것과 화면 자막·글자를 모두 확인해.
재료: {ing}
- 영상에서 실제로 말하거나 보여준 분량만. 추측 금지. 없으면 그 재료는 빼.
- 재료 이름은 위에 적힌 그대로 써.
JSON으로만 답해: {{"qty":{{"재료이름":"양"}}}}"""


def ask(mdl, vid, text, low):
    cfg = {"temperature": 0.1, "responseMimeType": "application/json"}
    if low:
        cfg["mediaResolution"] = "MEDIA_RESOLUTION_LOW"
    body = {"contents": [{"parts": [{"file_data": {"file_uri": f"https://www.youtube.com/watch?v={vid}"}}, {"text": text}]}], "generationConfig": cfg}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={C.GEM}",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                j = json.loads(r.read())
            o = json.loads(re.search(r"\{.*\}", j["candidates"][0]["content"]["parts"][0]["text"], re.S).group(0))
            return o.get("qty") or {}, j.get("usageMetadata", {})
        except urllib.error.HTTPError as e:
            print("   ", mdl, e.code)
            if e.code == 429:
                return "quota", {}
            time.sleep(20)
        except Exception as e:
            print("   ", type(e).__name__)
            return None, {}
    return None, {}


def nums(q):
    q = str(q).replace("½", "1/2").replace("반", "0.5").replace("한", "1").replace("두", "2").replace("세", "3")
    return re.findall(r"\d+(?:[./]\d+)?", q.replace(",", "."))


recs = {}
for p in sorted(C.DATA.glob("*.json")):
    for r in json.loads(p.read_text(encoding="utf-8"))["recipes"]:
        m = re.match(r"PT(?:(\d+)M)?(?:\d+S)?$", r.get("dur") or "")
        good = [x for x in r["ing"] if x.get("q") and not x.get("qv") and re.search(r"\d", x["q"])]
        if m and int(m.group(1) or 0) < 10 and len(good) >= 5:
            recs[r["id"]] = good
random.seed(7)
pick = random.sample(sorted(recs), 20)
C.model()
models = [m for m in C._model[1] if "flash" in m][:6]
tot = {"old": [0, 0, 0, 0, 0], "new": [0, 0, 0, 0, 0]}   # 물은 수, 답한 수, 숫자 같음, 입력토큰, 영상수
mi = done = 0
for vid in pick:
    if done >= 12 or mi >= len(models):
        break
    ing = recs[vid]
    names = ", ".join(x["n"] for x in ing)
    got = {}
    for key, text, low in (("old", C.STEP_PROMPT.format(ing=names), True), ("new", NEW.format(ing=names), False)):
        while mi < len(models):
            q, u = ask(models[mi], vid, text, low)
            if q != "quota":
                break
            mi += 1
        else:
            break
        got[key] = (q, u)
    if len(got) < 2 or any(v[0] is None for v in got.values()):
        continue
    done += 1
    for key, (q, u) in got.items():
        t = tot[key]
        t[0] += len(ing)
        for x in ing:
            a = q.get(x["n"])
            if a:
                t[1] += 1
                t[2] += bool(set(nums(a)) & set(nums(x["q"])))
                if not set(nums(a)) & set(nums(x["q"])):
                    print(f"    다름[{key}] {x['n']}: 설명란 {x['q']} / 영상 {a}")
        t[3] += u.get("promptTokenCount", 0)
        t[4] += u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
    print(f"  {done}: {vid} 모델 {models[min(mi, len(models) - 1)]}", flush=True)
for k, t in tot.items():
    n = max(done, 1)
    print(f"결과 {k}: 영상 {done} · 물음 {t[0]} · 답 {t[1]} · 맞음 {t[2]} · 영상당 입력 {t[3] // n} 출력 {t[4] // n} 토큰")
print("모델 순서", models, "한도 다 쓴 모델 수", mi)
