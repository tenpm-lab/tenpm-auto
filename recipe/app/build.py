"""recipe/data/*.json → recipe/app/index.html (시험판, 데이터 넣어 한 파일로)."""
import json, glob, pathlib, datetime
here = pathlib.Path(__file__).parent
keep = ["id", "title", "ch", "score", "cn", "good", "ing", "steps", "servings", "sv"]
data = []
for f in sorted(glob.glob(str(here.parent / "data" / "*.json"))):
    d = json.load(open(f, encoding="utf-8"))
    rs = [{k: r.get(k) for k in keep} for r in d["recipes"]]
    data.append({"menu": d["menu"], "recipes": rs})
html = (here / "template.html").read_text(encoding="utf-8")
built = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%m/%d %H:%M")
html = html.replace("/*DATA*/[]", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")).replace("/*BUILT*/", built)
(here / "index.html").write_text(html, encoding="utf-8")
print(len(data), "요리", sum(len(d["recipes"]) for d in data), "레시피")
