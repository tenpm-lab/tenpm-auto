"""단위 없는 분량의 단위를 설명란 원문에서 찾아 채움 (12/31). AI 없이 글자 비교만, 원문은 저장하지 않는다.
① 그 재료 이름 바로 뒤에 같은 숫자+단위가 있고, 단위가 한 가지뿐일 때
② 설명란에 '밥숟가락 기준'처럼 숟가락 하나로만 계량한다고 적혀 있을 때(셀 수 없는 양념, 10 이하)"""
import json, re
from collect import DATA, YT, yt
from verify import norm, flat, names
from unit import unknown

U = r"(큰술|작은술|밥숟가락|숟가락|숟갈|스푼|수저|종이컵|컵|국자|tbsp|tsp|ts|T|t|kg|g|ml|cc|L|개|알|대|줌|꼬집|쪽|장|마리|모|봉지|봉|팩|캔|공기|뿌리|송이|토막)"
SPOON = r"(밥숟가락|어른숟가락|숟가락|숟갈|스푼|큰술)"
DECL = re.compile(rf"(?:계량[^\n]{{0,12}}?{SPOON}|{SPOON}[^\n]{{0,6}}?(?:계량|기준))[^\n]{{0,12}}")


def from_line(name, q, text):
    lines = [flat(x) for x in re.split(r"[\n,▶■●•·|+]+", norm(text)) if x.strip()]
    num, found = re.escape(flat(q)), set()
    for k in names(name):
        # flat() 은 소문자로 바꾸므로 T(큰술)와 t(작은술)는 원문 대소문자를 따로 본다
        pat = re.compile(re.escape(k) + r"[^\d]{0,6}?(?<![\d./~])" + num + U.lower() + r"(?![a-z])")
        for ln in lines:
            for m in pat.finditer(ln):
                u = m.group(1)
                if u == "t":
                    raw = re.search(r"\s*".join(map(re.escape, k)) + r"[^\d\n]{0,6}?" + r"\s*".join(map(re.escape, flat(q))) + r"\s*([Tt])(?![A-Za-z])", norm(text), re.I)
                    if not raw:
                        continue
                    u = "큰술" if raw.group(1) == "T" else "작은술"
                found.add({"tbsp": "큰술", "tsp": "작은술", "ts": "작은술", "l": "L"}.get(u, u))
    return found.pop() if len(found) == 1 else None


def declared(text):
    hits = [m.group(0) for m in DECL.finditer(norm(text))]
    if not hits or any("컵" in h or "작은" in h or "티스푼" in h for h in hits):
        return None
    words = {w for h in hits for w in re.findall(SPOON, h)}
    return "큰술" if words == {"큰술"} else "숟가락"


def main():
    todo = {}
    for p in sorted(DATA.glob("*.json")):
        for r in json.loads(p.read_text(encoding="utf-8"))["recipes"]:
            if not r.get("ux") and any(unknown(x) for x in r["ing"]):
                todo.setdefault(r["id"], []).append(p)
    ids, desc = list(todo), {}
    for i in range(0, len(ids), 50):
        for it in yt("videos", part="snippet", id=",".join(ids[i:i + 50])).get("items", []):
            desc[it["id"]] = it["snippet"].get("description", "")
    by_line = by_decl = left = 0
    for vid, paths in todo.items():
        if vid not in desc:
            continue
        for p in paths:
            d = json.loads(p.read_text(encoding="utf-8"))
            r = next(x for x in d["recipes"] if x["id"] == vid)
            spoon = declared(desc[vid])
            for x in r["ing"]:
                if not unknown(x):
                    continue
                q = str(x["q"]).strip()
                u = from_line(x["n"], q, desc[vid])
                if u:
                    by_line += 1
                elif spoon and max(float(n) for n in re.findall(r"\d+(?:\.\d+)?", q)) <= 10:
                    u, by_decl = spoon, by_decl + 1
                else:
                    left += 1
                    continue
                x["q"] = q + u if not re.match(r"[가-힣]{2}", u) or u in ("큰술",) else f"{q} {u}"
            r["ux"] = 1
            p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"레시피 {len(todo)} · 재료 줄에서 찾음 {by_line} · 숟가락 기준 {by_decl} · 못 찾음 {left}")


if __name__ == "__main__":
    if not YT:
        raise SystemExit("RECIPE_YOUTUBE_KEY 없음")
    main()
