"""검색으로 들어오는 요리별 페이지: docs/kkinipick/r/*.html + sitemap.xml. site_build.py 가 끝에서 부름(매일 갱신).
영상 제목·채널·조회수는 유튜브 그대로, 자체 점수 없음. 조리 순서는 옮기지 않고 재료 비교만 보여 주며, 영상을 누르면 앱의 레시피 화면으로 간다."""
import json, pathlib, re, shutil, statistics, collections, subprocess
from html import escape as e
from urllib.parse import quote

ROOT = pathlib.Path(__file__).parent.parent / "docs" / "kkinipick"
SITE = "https://bappansa.com"
MIN = 3  # 비교할 레시피가 3개 이상인 요리만 (내용이 얇은 페이지는 안 만듦)

# 재료로 찾는 페이지("두부로 뭐 해먹지"): 레시피 10개 중 6개 이상이 그 재료를 넣는 요리를 모음
ING = {a: re.escape(a) for a in "계란 두부 순두부 감자 고구마 김치 무 당근 오이 양배추 애호박 가지 토마토 콩나물 숙주 부추 깻잎 표고버섯 오징어 새우 참치 스팸 베이컨 식빵 우유 밥".split()}
ING.update({"돼지고기": r"(돼지고기|삼겹살|대패삼겹살?|목살|앞다리살|뒷다리살)( ?.*)?", "소고기": r"(소고기|쇠고기|차돌박이|우삼겹|양지|소불고기)( (?!다시다).*)?",
            "닭고기": r"닭|닭고기|닭다리살?|닭가슴살|닭안심|닭봉|닭날개"})
ING_MIN = 4  # 요리가 4개 이상인 재료만

FEAST_ON, FEAST_FILE = True, "설날-음식-장보기"
FEAST = ["떡국", "만둣국", "갈비찜", "잡채", "동그랑땡", "동태전", "산적", "꼬치전", "육전", "배추전", "호박전", "시금치나물", "고사리나물", "도라지무침", "식혜"]
# 영상마다 이름이 갈려 6할을 못 넘는 주재료는 직접 적음
FEAST_ADD = {"갈비찜": "갈비", "잡채": "당면"}
BASIC = {"물", "소금", "설탕", "후추", "식용유", "깨", "통깨"}

def ro(w): # 두부로 / 계란으로 / 쌀로
    j = (ord(w[-1]) - 0xAC00) % 28
    return "로" if j in (0, 8) else "으로"

def load(n, d):
    try: return json.load(open(ROOT / n, encoding="utf-8"))
    except Exception: return d

def man(v):
    return f"{v/10000:.0f}만" if v >= 100000 else f"{v/10000:.1f}만" if v >= 10000 else f"{v:,}"

def slug(n): return n.replace(" ", "-").replace("/", "-")

HEAD = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<script src="/r/kx.js"></script>
<script async src="/gc.js" data-goatcounter="https://bappansa.goatcounter.com/count"></script>
<title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{url}">
<meta name="robots" content="max-image-preview:large"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:url" content="{url}"><meta property="og:image" content="{img}">
<link rel="icon" href="/favicon.ico?v=2" sizes="48x48"><link rel="stylesheet" href="/r/r.css">
</head><body><main><a class="logo" href="/"><img src="/icon-192.png" alt="">밥판사</a>
"""
FOOT = """<p class="foot">영상·조회수는 유튜브 제공 · <a href="https://www.youtube.com/t/terms" rel="noopener">유튜브 약관</a> · <a href="https://policies.google.com/privacy" rel="noopener">Google 개인정보처리방침</a><br><a href="/r/">요리 전체 보기</a> · <a href="/privacy/">개인정보 처리방침·문의</a></p></main></body></html>
"""
CSS = """body{margin:0;background:#FFFAEB;color:#1E1E1E;font:16px/1.6 system-ui,-apple-system,'Apple SD Gothic Neo',sans-serif;word-break:keep-all}
main{max-width:560px;margin:0 auto;padding:16px 20px 60px}a{color:#C93A21}
.logo{display:flex;align-items:center;gap:8px;font-weight:800;font-size:20px;text-decoration:none;color:#1E1E1E}.logo img{width:32px;height:32px;border-radius:8px}
h1{font-size:26px;line-height:1.35;letter-spacing:-.5px;margin:20px 0 6px}h2{font-size:18px;margin:30px 0 10px}p{margin:6px 0}.sub{color:#5B5348;font-size:14px}
.go{display:block;text-align:center;background:#1E1E1E;color:#fff;border-radius:16px;padding:15px;font-weight:800;text-decoration:none;margin-top:18px}
.box{background:#fff;border:1px solid #EADFCC;border-radius:16px;padding:4px 16px}
.row{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid #F3EBDD}.row:last-child{border:0}.row span:last-child{color:#5B5348;font-size:14px;white-space:nowrap}
.v{display:flex;gap:12px;margin:0 0 14px;text-decoration:none;color:inherit}.v img{width:132px;height:74px;object-fit:cover;border-radius:10px;flex:none;background:#F3EBDD}.v b{display:block;font-size:15px;line-height:1.4}.v small{color:#5B5348}
.all{display:flex;flex-wrap:wrap;gap:8px}.all a{background:#fff;border:1px solid #EADFCC;border-radius:20px;padding:7px 14px;text-decoration:none;color:#1E1E1E;font-size:15px}
.foot{margin-top:40px;font-size:12px;color:#5B5348}
"""
KX = """(function(){try{if(/KAKAOTALK/i.test(navigator.userAgent)&&!sessionStorage.getItem("kx")){sessionStorage.setItem("kx","1");location.href="kakaotalk://web/openExternal?url="+encodeURIComponent(location.href);setTimeout(function(){location.href=/iPhone|iPad|iPod/.test(navigator.userAgent)?"kakaoweb://closeBrowser":"kakaotalk://inappbrowser/close"},800);}}catch(e){}})();
"""

NODE = """
let d='';process.stdin.on('data',c=>d+=c).on('end',()=>{prepare(JSON.parse(d));
process.stdout.write(JSON.stringify(DISH.map(x=>({name:x.name,kinds:x.kinds,rs:x.rs.map(r=>({id:r.id,dish:r.dish,on:r.on,ing:r.ing.map(i=>i.c)}))}))))})
"""

def grouped(rows):
    """재료 이름 통일·섞인 영상 거르기·비슷한 요리 묶기를 화면(app.js)의 코드 그대로 돌림 → 앱과 같은 개수."""
    js = (ROOT / "app.js").read_text(encoding="utf-8")
    code = js[js.index("const SYN"):js.index("/* ---------- 저장")] + js[js.index("/* ---------- 데이터"):]
    end = code.index("\n}\n", code.index("function groupDishes")) + 3
    r = subprocess.run(["node", "-e", code[:end] + NODE], input=json.dumps(rows), capture_output=True, text=True, check=True)
    return json.loads(r.stdout)

def pages_of(rows):
    """data.json 의 요리 이름마다 한 쪽(주소 유지). 묶음 대표는 묶음 전체, 나머지는 자기 것만."""
    raw = {r["id"]: r for d in rows for r in d["r"]}
    upd = {d["m"]: d.get("u", "") for d in rows}
    groups = grouped(rows)
    kimchi = lambda c: "김치" if re.fullmatch(r"(배추|신|묵은|익은|잘익은|신배추)? ?(김치|지)", c) and c != "지" else c
    # 검색 쪽의 재료 세기에서만: 진간장·양조간장은 간장으로 합쳐 셈(국간장은 다른 재료). 나뉘면 '대부분 넣는 재료'에서 빠짐
    same = lambda c: "간장" if c in ("진간장", "양조간장") else kimchi(c)
    out = []
    for m in upd:
        for g in groups:
            rs = g["rs"] if g["name"] == m else [r for r in g["rs"] if r["dish"] == m]
            if rs:
                rs = [dict(raw[r["id"]], ing=[same(c) for c in r["ing"]], on=r.get("on", 1)) for r in rs]
                u = max(upd[x] for x in ([m] + (g["kinds"] if g["name"] == m else [])) if x in upd)
                out.append({"m": m, "u": u, "r": rs})
                break
    return out

def build():
    rows = json.load(open(ROOT / "data.json", encoding="utf-8"))
    meta = load("meta.json", {})
    dishes = [d for d in pages_of(rows) if len(d["r"]) >= MIN]
    if len(dishes) < 50: raise SystemExit("요리가 너무 적어 페이지를 만들지 않음")
    out = ROOT / "r"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    (out / "r.css").write_text(CSS, encoding="utf-8")
    (out / "kx.js").write_text(KX, encoding="utf-8")
    mains = {}  # 요리 → 자주 쓰는 재료
    for d in dishes:
        cnt = collections.Counter()
        name = {}
        for r in d["r"]:
            for k in {c.replace(" ", ""): c for c in r["ing"] if c != "물"}.items():
                cnt[k[0]] += 1
                name[k[0]] = k[1]
        mains[d["m"]] = [(name[k], c) for k, c in cnt.most_common()]
    views = {d["m"]: sum(sorted((r["v"] for r in d["r"]), reverse=True)[:3]) for d in dishes}
    by_ing, of_dish = {}, collections.defaultdict(list)
    for a, pat in ING.items():
        hit = [d for d in dishes if sum(any(re.fullmatch(pat, c) for c in r["ing"]) for r in d["r"]) / len(d["r"]) >= .6]
        if len(hit) < ING_MIN: continue
        by_ing[a] = sorted(hit, key=lambda d: -views[d["m"]])
        for d in hit: of_dish[d["m"]].append(a)
    ing_url = lambda a: f"/r/{quote(a)}-%EC%9A%94%EB%A6%AC.html"
    ing_links = lambda names: '<div class="all">' + "".join(f'<a href="{ing_url(a)}">{e(a)} 요리</a>' for a in names) + "</div>"
    for d in dishes:
        m, n = d["m"], len(d["r"])
        rs = sorted(d["r"], key=lambda r: (-r.get("on", 1), -r["v"]))
        url = f"{SITE}/r/{quote(slug(m))}.html"
        ing = mains[m]
        base = [(a, c) for a, c in ing if c / n >= .6][:14]
        some = [(a, c) for a, c in ing if .25 <= c / n < .6 and c > 1][:12]
        mins = [meta[r["id"]][0] for r in rs if r["id"] in meta and meta[r["id"]][0]]
        desc = f"{m} 유튜브 레시피 {n}개를 비교했어요. 대부분 넣는 재료: {', '.join(a for a, _ in base[:6])}." if base else f"{m} 유튜브 레시피 {n}개의 재료를 비교했어요."
        img = f"https://i.ytimg.com/vi/{rs[0]['id']}/hqdefault.jpg"
        h = [HEAD.format(title=e(f"{m} 레시피 {n}개 재료 비교 | 밥판사"), desc=e(desc), url=url, img=img)]
        h.append(f"<h1>{e(m)} 레시피,<br>{n}개를 비교했어요</h1>")
        h.append(f'<p class="sub">{"보통 걸리는 시간 약 %d분 · " % statistics.median(mins) if mins else ""}레시피 수집 {d.get("u","").replace("-",".")}</p>')
        h.append(f'<a class="go" href="/?d={quote(m)}">내 냉장고 재료로 골라 보기</a>')
        for title, lst in (("대부분 넣는 재료", base), ("집마다 다른 재료", some)):
            if lst:
                h.append(f'<h2>{title}</h2><div class="box">' + "".join(f'<div class="row"><span>{e(a)}</span><span>{n}개 중 {c}개</span></div>' for a, c in lst) + "</div>")
        h.append("<h2>많이 본 레시피 — 누르면 분량·순서</h2>")
        for r in rs[:5]:
            h.append(f'<a class="v" href="/?r={quote(r["id"])}"><img src="https://i.ytimg.com/vi/{quote(r["id"])}/mqdefault.jpg" alt="" loading="lazy"><span><b>{e(r["t"])}</b><small>{e(r["ch"])} · 조회수 {man(r["v"])}회</small></span></a>')
        mine = {a for a, _ in base}
        near = sorted((x["m"] for x in dishes if x["m"] != m), key=lambda x: -len(mine & {a for a, c in mains[x][:8]}))[:8]
        h.append('<h2>비슷한 재료로 되는 요리</h2><div class="all">' + "".join(f'<a href="/r/{quote(slug(x))}.html">{e(x)}</a>' for x in near) + "</div>")
        if of_dish[m]:
            h.append("<h2>재료로 찾기</h2>" + ing_links(of_dish[m]))
        h.append(FOOT)
        (out / f"{slug(m)}.html").write_text("".join(h), encoding="utf-8")
    names = sorted(d["m"] for d in dishes)
    for a, lst in by_ing.items():
        if f"{a}-요리" in {slug(x) for x in names}: raise SystemExit(f"재료 페이지와 요리 페이지 주소가 겹침: {a}")
        url = f"{SITE}/r/{quote(a)}-{quote('요리')}.html"
        top = max(lst[0]["r"], key=lambda r: r["v"])
        h = [HEAD.format(title=e(f"{a}{ro(a)} 뭐 해먹지? {a} 요리 {len(lst)}가지 | 밥판사"),
                         desc=e(f"{a}{ro(a)} 만드는 요리: {', '.join(d['m'] for d in lst[:6])}. 요리마다 유튜브 레시피의 재료를 비교해요."),
                         url=url, img=f"https://i.ytimg.com/vi/{top['id']}/hqdefault.jpg"),
             f'<h1>{e(a)}{ro(a)} 뭐 해먹지?<br>{e(a)} 요리 {len(lst)}가지</h1><p class="sub">많이 본 순서예요. 요리를 누르면 레시피들의 재료를 비교해 볼 수 있어요.</p>',
             '<a class="go" href="/">냉장고에 있는 재료 다 넣고 골라 보기</a><h2>요리</h2>']
        for d in lst:
            m, n = d["m"], len(d["r"])
            best = max(d["r"], key=lambda r: (r.get("on", 1), r["v"]))
            with_ = [x for x, c in mains[m] if c / n >= .6 and not re.fullmatch(ING[a], x) and x not in ("물", "소금", "후추", "설탕", "깨", "식용유")][:4]
            h.append(f'<a class="v" href="/r/{quote(slug(m))}.html"><img src="https://i.ytimg.com/vi/{quote(best["id"])}/mqdefault.jpg" alt="" loading="lazy"><span><b>{e(m)}</b><small>레시피 {n}개{" · 같이 넣는 것: " + e(", ".join(with_)) if with_ else ""}</small></span></a>')
        h.append("<h2>다른 재료</h2>" + ing_links([x for x in by_ing if x != a]) + FOOT)
        (out / f"{a}-요리.html").write_text("".join(h), encoding="utf-8")
    # 명절 장보기 쪽(1/2): 요리마다 대부분(6할 이상) 넣는 재료 + 모아 놓은 장보기 목록. 설이 지나면 FEAST_ON = False
    feast = [d for n in FEAST for d in dishes if d["m"] == n]
    if FEAST_ON and len(feast) >= 5:
        cp, have_, boxes, buy = load("coupang.json", {}), {d["m"] for d in feast}, [], collections.Counter()
        for d in feast:
            m, n = d["m"], len(d["r"])
            base = [a for a, c in mains[m] if c / n >= .6][:10]
            if m in FEAST_ADD and not any(FEAST_ADD[m] in a for a in base): base.insert(0, FEAST_ADD[m])
            buy.update(a for a in base if a not in BASIC)
            boxes.append(f'<h2>{e(m)}</h2><p>{e(", ".join(base))}</p><p><a href="/r/{quote(slug(m))}.html">{e(m)} 레시피 {n}개 비교하기</a></p>')
        row = lambda a: f'<div class="row"><span>{e(a)}</span><span>' + (f'<a href="{e(cp[a])}" target="_blank" rel="noopener sponsored nofollow">쿠팡에서 찾기</a>' if a in cp else "") + "</span></div>"
        url = f"{SITE}/r/{quote(FEAST_FILE)}.html"
        top = max(feast[0]["r"], key=lambda r: r["v"])
        h = [HEAD.format(title="설날 음식 장보기 목록 - 떡국·전·갈비찜·잡채 재료 | 밥판사",
                         desc=e(f"설날 음식 {len(feast)}가지({', '.join(d['m'] for d in feast[:5])})에 들어가는 재료를 한 번에 정리했어요."), url=url, img=f"https://i.ytimg.com/vi/{top['id']}/hqdefault.jpg"),
             f'<h1>설날 음식 장보기,<br>한 번에 정리했어요</h1><p class="sub">유튜브 레시피에서 10개 중 6개 이상이 넣는 재료예요. 집에 있는 건 빼고 사세요.</p>',
             '<p class="sub">이 페이지의 쿠팡 링크는 쿠팡 파트너스 활동의 일환으로, 구매 시 일정액의 수수료를 제공받습니다.</p>',
             f'<h2>장보기 목록</h2><div class="box">{"".join(row(a) for a, _ in buy.most_common())}</div>',
             "<h2>음식별 재료</h2>", "".join(boxes), '<a class="go" href="/">냉장고에 있는 재료로 골라 보기</a>', FOOT]
        (out / f"{FEAST_FILE}.html").write_text("".join(h), encoding="utf-8")
    # 묶이거나 얇아져 없어진 옛 주소는 묶음 쪽으로 넘김(검색에 이미 올라간 주소가 '없는 페이지'가 되지 않게)
    have, groups = set(names), grouped(rows)
    for d in rows:
        if len(d["r"]) < MIN or d["m"] in have: continue
        ids = {r["id"] for r in d["r"]}
        best = max(groups, key=lambda g: len(ids & {r["id"] for r in g["rs"]}))["name"]
        to = f"/r/{quote(slug(best))}.html" if best in have else "/r/"
        (out / f"{slug(d['m'])}.html").write_text(f'<!doctype html><html lang="ko"><meta charset="utf-8"><title>{e(d["m"])} | 밥판사</title><link rel="canonical" href="{SITE}{to}"><meta http-equiv="refresh" content="0; url={to}"><a href="{to}">{e(best)} 레시피 보기</a>', encoding="utf-8")
    h = [HEAD.format(title=f"요리 {len(names)}개 레시피 비교 | 밥판사", desc="요리별 유튜브 레시피의 재료를 비교해 보세요.", url=SITE + "/r/", img=SITE + "/og.jpg"),
         f'<h1>요리 {len(names)}개</h1>' + (f'<a class="go" href="/r/{quote(FEAST_FILE)}.html">설날 음식 장보기 목록</a>' if (out / f"{FEAST_FILE}.html").exists() else '') + f'<h2>재료로 찾기</h2>{ing_links(by_ing)}<h2>전체 요리</h2><p class="sub">이름을 누르면 레시피들의 재료를 비교해 볼 수 있어요.</p><div class="all">',
         "".join(f'<a href="/r/{quote(slug(x))}.html">{e(x)}</a>' for x in names), "</div>", FOOT]
    (out / "index.html").write_text("".join(h), encoding="utf-8")
    locs = [SITE + "/", SITE + "/privacy/", SITE + "/r/"] + [f"{SITE}/r/{quote(slug(x))}.html" for x in names] + [f"{SITE}/r/{quote(a)}-{quote('요리')}.html" for a in by_ing]
    if (out / f"{FEAST_FILE}.html").exists(): locs.append(f"{SITE}/r/{quote(FEAST_FILE)}.html")
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{u}</loc></url>\n" for u in locs) + "</urlset>\n", encoding="utf-8")
    print("요리별 페이지", len(names), "· 재료 페이지", len(by_ing), {a: len(v) for a, v in by_ing.items()})

if __name__ == "__main__":
    build()
