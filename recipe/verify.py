"""레시피를 유튜브 설명란 원문과 대조 (12/29 사장님 "틀린데 없는지 검증하는 프로세스").
AI 를 쓰지 않고 글자로만 비교한다. 원문은 저장하지 않는다. videos.list 50개에 1점(전체 약 90점).
재료: 이름이 원문에 있나 / 분량 숫자가 그 재료 줄에 있나 / 원문의 '이름 분량' 줄 중 목록에 빠진 것."""
import json, re, sys, collections
from collect import DATA, ROOT, YT, yt

UNIT = r"(?:kg|g|ml|L|l|cc|T|t|Ts|ts|tbsp|tsp|큰술|작은술|스푼|숟가락|숟갈|컵|종이컵|개|알|대|줌|꼬집|쪽|장|마리|모|봉|봉지|팩|캔|공기|근|뿌리|송이|토막|인분)"
AMT = re.compile(r"(\d+(?:[./~-]\d+)*)\s*" + UNIT + r"(?![A-Za-z])")
SYN = [("계란", "달걀"), ("소고기", "쇠고기"), ("돼지고기", "돼지"), ("다진마늘", "마늘"), ("진간장", "간장"), ("고춧가루", "고추가루"),
       ("후추", "후춧"), ("참깨", "깨"), ("통깨", "깨"), ("파", "대파"), ("청양고추", "청량고추"), ("케첩", "케찹"), ("소시지", "소세지")]


def norm(s):
    s = str(s or "")
    for a, b in (("½", "1/2"), ("⅓", "1/3"), ("¼", "1/4"), ("⅔", "2/3"), ("¾", "3/4"), ("～", "~"), ("∼", "~")):
        s = s.replace(a, b)
    return s


def flat(s):
    return re.sub(r"\s+", "", norm(s)).lower()


def names(n):
    n = re.sub(r"\(.*?\)", "", n).strip()
    out = {flat(n)}
    parts = n.split()
    out |= {flat(p) for p in (parts[:1] + parts[-1:]) if len(p) >= 2}
    for x in list(out):
        x2 = re.sub(r"^(다진|간|채썬|썬|삶은|불린|볶은|국산|냉동|손질한?)", "", x)
        if x2:
            out.add(x2)
        for a, b in SYN:
            if a in x:
                out.add(x.replace(a, b))
            if b in x:
                out.add(x.replace(b, a))
    return {x for x in out if x}


def check(rec, text):
    lines = [flat(x) for x in re.split(r"[\n,/▶■●•·|]+(?!\d)", norm(text)) if x.strip()]
    whole = flat(text)
    res = []
    for i in rec.get("ing") or []:
        ks, q = names(i.get("n", "")), flat(i.get("q"))
        if not any(k in whole for k in ks):
            res.append((i, "이름없음"))
            continue
        if not q:
            res.append((i, "분량빔"))
            continue
        nums = re.findall(r"\d+(?:[./]\d+)?", q)
        at = [j for j, ln in enumerate(lines) if any(k in ln for k in ks)]
        near = "".join(lines[j] + (lines[j + 1] if j + 1 < len(lines) else "") for j in at)
        if q in near or (nums and all(x in near for x in nums)):
            res.append((i, "일치"))
        elif (nums and all(x in whole for x in nums)) or q in whole:
            res.append((i, "다른줄"))
        else:
            res.append((i, "분량불일치"))
    have = [k for i in rec.get("ing") or [] for k in names(i.get("n", ""))]
    lost = []
    for ln in norm(text).split("\n"):
        for piece in re.split(r"[,/+·|]\s*(?!\d)", ln):
            m = re.match(r"^[\s\-*▶■●•✔️]*([가-힣][가-힣 ]{0,11}?)\s*[:：]?\s*" + AMT.pattern, piece)
            if not m:
                continue
            f = flat(m.group(1))
            if re.search(r"계량|종이컵|숟가락|레시피|재료|양념$|님$|때$|있다면|끓|목록|^파우더$", f) or re.search(r"분|초|도|약|총|각|씩|후|물$|정도|기준|만$|불$", f) or any(k in f or f in k for k in have):
                continue
            lost.append(f)
    return res, lost


def main():
    if not YT:
        sys.exit("키 없음: RECIPE_YOUTUBE_KEY")
    recs = {}
    for p in sorted(DATA.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for r in d["recipes"]:
            recs.setdefault(r["id"], (d["menu"], r))
    ids, desc = list(recs), {}
    for i in range(0, len(ids), 50):
        j = yt("videos", part="snippet", id=",".join(ids[i:i + 50]))
        for it in j.get("items", []):
            desc[it["id"]] = it["snippet"].get("title", "") + "\n" + it["snippet"].get("description", "")
    tot, out, samp = collections.Counter(), {}, collections.defaultdict(list)
    for vid, (menu, r) in recs.items():
        if vid not in desc:
            tot["영상없음"] += 1
            continue
        res, lost = check(r, desc[vid])
        video = "sv" if r.get("sv") else "글"
        for i, s in res:
            tot[video + " " + s] += 1
            if s in ("이름없음", "분량불일치"):
                samp[video + " " + s].append(f'{menu}|{i.get("n")}|{i.get("q")}|{vid}')
        for i, s in res:
            if s == "분량불일치" and not r.get("sv") and re.search(r"\d", str(i.get("q"))):
                ks = names(i.get("n", ""))
                near = [x.strip()[:60] for x in norm(desc[vid]).split("\n") if any(k in flat(x) for k in ks)]
                tot["숫자불일치(글)"] += 1
                samp["숫자불일치(글)"].append(f'{i.get("n")}|{i.get("q")}|원문: {" / ".join(near[:3])}')
        bad = [i.get("n") for i, s in res if s == "이름없음"]
        wrong = [i.get("n") for i, s in res if s == "분량불일치" and not r.get("sv")]
        empty = sum(1 for i, s in res if s == "분량빔" and i.get("r") != 0 and i.get("b") != 1)
        tot["레시피"] += 1
        tot["문제없음"] += not (bad or wrong or lost or empty)
        tot["빠진재료 의심 레시피"] += bool(lost)
        tot["빠진재료 줄"] += len(lost)
        if lost:
            samp["빠진재료"].append(f"{menu}|{' '.join(lost[:6])}|{vid}")
        out[vid] = {"x": bad, "w": wrong, "m": lost[:8], "e": empty}
    print(json.dumps(tot, ensure_ascii=False, indent=1))
    for k, v in samp.items():
        print(f"\n## {k} {len(v)}")
        print("\n".join(v[::max(1, len(v) // 25)][:25]))
    (ROOT / "verify.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main()
