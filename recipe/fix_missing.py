"""원문 대조(verify.py)에서 '빠진 재료 의심'인 레시피를 다시 뽑아 채움 (12/29).
AI 가 뽑고, 글자 대조로 확인된 재료만 더한다. 있던 재료는 지우지 않는다. 원문은 저장하지 않음.
하루 FIX_MAX 개(8개씩 한 번에 물어봄)."""
import json, os, sys
import collect as C
from verify import check, names

vf = C.ROOT / "verify.json"
if not (C.YT and C.GEM and vf.exists()):
    sys.exit("키 또는 verify.json 없음")
V = json.loads(vf.read_text(encoding="utf-8"))
limit = int(os.environ.get("FIX_MAX") or 80)
todo = []
for p in sorted(C.DATA.glob("*.json")):
    d = json.loads(p.read_text(encoding="utf-8"))
    for r in d["recipes"]:
        if V.get(r["id"], {}).get("m") and not r.get("fx"):
            todo.append((r.get("views") or 0, p, d["menu"], r["id"]))
todo.sort(key=lambda x: -x[0])
added = filled = done = 0
for i in range(0, min(limit, len(todo)), 8):
    part = todo[i:i + 8]
    j = C.yt("videos", part="snippet", id=",".join(x[3] for x in part))
    desc = {it["id"]: (it["snippet"].get("title", ""), it["snippet"].get("description", "")) for it in j.get("items", [])}
    vids = [{"id": v, "menu": m, "title": desc[v][0], "_desc": desc[v][1][:3000]} for _, _, m, v in part if v in desc]
    got = C.extract("", vids) if vids else {}
    if got is None:
        print("제미나이 응답 없음 → 내일 이어서")
        break
    for _, p, _, vid in part:
        a = got.get(vid)
        if not a or vid not in desc:
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        r = next(x for x in d["recipes"] if x["id"] == vid)
        res, _ = check({"ing": a.get("ing") or []}, "\n".join(desc[vid]))
        for x, s in res:
            if s == "이름없음" or not x.get("n"):
                continue
            old = next((o for o in r["ing"] if names(o["n"]) & names(x["n"])), None)
            if not old:
                if s != "일치":
                    x["q"] = ""
                r["ing"].append(x)
                added += 1
            elif not old.get("q") and x.get("q") and s == "일치":
                old["q"] = x["q"]
                filled += 1
        r["fx"] = 1
        done += 1
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"다시 확인 {done} · 재료 더함 {added} · 분량 채움 {filled} · 남음 {len(todo) - done}")
