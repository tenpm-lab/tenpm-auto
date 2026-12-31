"""recipe/data/*.json → docs/kkinipick/data.json (끼니픽 화면용). 자체 점수는 싣지 않고 유튜브 수치는 그대로만."""
import json, glob, pathlib
import mixed
import unit
import unit
here = pathlib.Path(__file__).parent
src = here / "data"
out = here.parent / "docs" / "kkinipick" / "data.json"
# 채널 이름이 본인 채널일 때만 유명 셰프 표시 (제목에 이름만 들어간 영상은 제외)
CHEF = {"김대석 셰프TV", "백종원 PAIK JONG WON", "정호영의 오늘도 요리 Kitchen Caden", "이연복의 복주머니", "1분요리 뚝딱이형"}
rows, steps = [], {}
# 원문 대조(verify.py)에서 설명란과 숫자가 안 맞은 분량, '빈칸'·'None' 같은 글자는 싣지 않음(화면에 '영상 확인')
vf = here / "verify.json"
V = json.load(open(vf, encoding="utf-8")) if vf.exists() else {}
JUNK = {"빈칸", "None", "null", "평량", "원문 참조", "선택", "추가", "배달 불가"}
def qty(rid, x):
    q = str(x.get("q") or "").strip()
    if q in JUNK: return ""
    if not x.get("qv") and x.get("n") in V.get(rid, {}).get("w", []) and any(c.isdigit() for c in q): return ""
    if unit.bare(q):   # 단위 없는 '1'·'1/2': 셀 수 있으면 개·대·모, 양념은 짐작하지 않고 표시만
        u = unit.counter(x.get("n"), q)
        return q + u if u else q + " (단위 확인)"
    return q
# 첫 화면이 빨리 뜨게 만드는 순서는 steps.json 으로 나눔(data.json 에는 개수 ns 만)
docs = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(str(src / "*.json")))]
keep = mixed.clean([(d["menu"], d["recipes"]) for d in docs])   # 다른 요리 영상 섞인 것 빼기
for d in docs:
    rs = []
    for r in keep[d["menu"]]:
        ing = [[x.get("n", "").replace("무우", "무"), qty(r["id"], x), 0 if x.get("r") == 0 else 1, 1 if x.get("b") == 1 else 0] for x in r.get("ing") or []]
        if not ing: continue
        o = {"id": r["id"], "t": r["title"], "ch": r["ch"].strip(), "v": r.get("views") or 0, "l": r.get("likes") or 0,
             "g": ing, "ns": len(r.get("steps") or [])}
        if r.get("steps"): steps[r["id"]] = r["steps"]
        if r.get("servings"): o["p"] = r["servings"]
        if r.get("sv"): o["sv"] = 1
        if any(x.get("qv") for x in r.get("ing") or []): o["vq"] = 1   # 영상에서 AI 가 읽은 분량이 섞임
        if o["ch"] in CHEF: o["c"] = 1
        rs.append(o)
    if rs: rows.append({"m": d["menu"], "u": d.get("updated", ""), "r": rs})
out.write_text("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in rows) + "\n]\n", encoding="utf-8")
(out.parent / "steps.json").write_text(json.dumps(steps, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(rows), "요리", sum(len(x["r"]) for x in rows), "레시피", sum(1 for x in rows for r in x["r"] if r.get("c")), "셰프")

import pages
pages.build()
