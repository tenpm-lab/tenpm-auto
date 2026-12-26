"""올해의 키워드 페이지 만들기 (12/9 사장님 "나만의 올해의 키워드를 선정해야할것 같은데").

docs/trend/year/<연도>.json 의 결산 출처 목록 + 뚜둥 사전(data.json) + 실검 기록장(log/*.json)으로
'뚜둥 지수'를 계산해서 docs/trend/year/<연도>.html, year/index.html 을 만든다.
  결산·집계에 꼽힘 2점 / 연초 예측 1점 / 뚜둥 사전에 있음 1점 / 그해 실검 기록장에 오른 날 1점(최대 3) / bonus
Claude 사용량 0.
"""
import glob, json, math, os, re
from trend_build import SITE, BASE, TAG, CSS, HEAD_FONTS, ICON, NAV, e, key

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "trend")
YD = os.path.join(ROOT, "year")
norm = lambda s: re.sub(r"[\s·\-'()]", "", (s or "").lower())

YCSS = """.sum p{margin:0 0 4px;font-size:16px;line-height:1.7;color:#33324a}
.how{background:#fff;border:2px solid var(--line);border-radius:14px;padding:14px 16px;margin:18px 0 26px}
.how b{display:block;font-size:13px;color:var(--mute);margin-bottom:6px}.how p{margin:0 0 3px;font-size:14.5px;line-height:1.6}
.tl{list-style:none;margin:0;padding:0}
.tl li{display:grid;grid-template-columns:48px 1fr;gap:2px 12px;padding:16px 4px;border-bottom:1px solid var(--line)}
.tl .n{font-family:var(--display);font-size:30px;line-height:1.1;text-align:center}.tl li:nth-child(-n+3) .n{color:var(--ddeum)}
.tl .k{font-size:20px;font-weight:800;text-decoration:none}.tl .k span{background:linear-gradient(transparent 60%,var(--hl) 60%)}
.tl .o{grid-column:2;font-size:15px;line-height:1.55;color:#33324a;margin:2px 0 6px}
.bd{grid-column:2;display:flex;flex-wrap:wrap;gap:5px;align-items:center}
.bd i{font-style:normal;font-size:12px;font-weight:700;border:1.5px solid var(--line);background:#fff;border-radius:999px;padding:2px 9px}
.bd i.pr{border-style:dashed}.bd i.me{background:var(--ink);color:#fff;border-color:var(--ink)}
.bd em{font-style:normal;font-size:12px;font-weight:800;color:var(--ddeum);margin-left:auto}
.grp2{list-style:none;margin:0;padding:0}.grp2 li{padding:10px 2px;border-bottom:1px solid var(--line);font-size:15px}
.grp2 a{font-weight:800;text-decoration:none}.grp2 small{color:var(--mute);margin-left:6px}
.pend{list-style:none;margin:0;padding:0}.pend li{padding:10px 2px;font-size:14.5px;border-bottom:1px dashed var(--line)}.pend small{display:block;color:var(--mute)}
.yrs{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 14px}.yrs a{border:2px solid var(--ink);border-radius:10px;padding:5px 12px;font-weight:800;font-size:14px;text-decoration:none;background:#fff}.yrs a.on{background:var(--ink);color:#fff}
.tl b.k{text-decoration:none}
.srcd{margin-top:36px;font-size:13px;color:var(--mute)}.srcd summary{cursor:pointer}
.srcl{font-size:13px;color:var(--mute);line-height:1.9}.srcl a{color:#55546b}"""


TYPE_W = {"search": 3.0, "media": 2.0, "dict": 1.5, "pred": 1.0}  # 국내 검색 결산 > 국내 매체·집계 > 해외 사전 > 연초 예측
RANK_B = lambda r: 1.5 if r == 1 else 1.0 if r == 2 else 0.7 if r == 3 else 0.4 if r <= 5 else 0.2 if r <= 10 else 0


def build(path, items, log_counts, years=()):
    Y = json.load(open(path, encoding="utf-8"))
    yr = Y["year"]
    byid = {i["id"]: i for i in items}
    inw = set(byid)  # 뚜둥 사전에 있는 것 (항목 페이지로 링크)
    for k, v in Y.get("items", {}).items():  # 사전에 없는 지난 해 키워드는 연도 파일에 직접
        byid.setdefault(k, {"id": k, **v})
    # 뚜둥 지수 (12/9 사장님 "디테일하게 정교하게… 비슷한 점수가 많이 나올거 같아")
    # 출처 종류별 무게 × (후보면 절반) + 그 출처 안 순위 + 여러 종류에서 겹치면 + 뚜둥 데이터 → 그해 1등을 100으로
    sc = {}
    for s in Y["sources"]:
        base = TYPE_W.get(s.get("type") or ("pred" if s["kind"] == "예측" else "media"), 2.0)
        for tok in s["words"]:
            m = re.match(r"([^:@]+)(?::([\d.]+))?(?:@(\d+))?$", tok)
            w, wt, rk = m.group(1), m.group(2), m.group(3)
            d = sc.setdefault(w, {"p": 0.0, "b": [], "t": set(), "n": 0})
            cand = wt == "1"
            pts = float(wt) if wt and not cand else (base * 0.5 if cand else base)
            if rk:  # 종합 순위(main)는 분야별 순위보다 두 배
                pts += RANK_B(int(rk)) * (2 if s.get("main") else 1)
                d["rs"] = d.get("rs", 0) + 1 / int(rk)
            d.setdefault("pl", {}).setdefault(s.get("plat", s["id"]), []).append(pts)  # 같은 곳(구글 종합+분야별)은 겹쳐 세지 않음
            d["n"] += 1
            d["t"].add(s.get("type") or s["kind"])
            d["b"].append((s["name"] + (f" {rk}위" if rk else "") + (" 후보" if cand and s["kind"] == "결산" else ""), "예측" if cand or s["kind"] == "예측" else s["kind"]))
    for w, d in sc.items():
        pl = d.get("pl", {})
        d["p"] += sum(max(v) + 0.3 * (len(v) - 1) for v in pl.values())
        d["p"] += 0.8 * (len(d["t"]) - 1) + 0.4 * max(0, len(pl) - 1) + 0.05 * d.get("rs", 0)
        if w in inw:
            d["p"] += 0.5 + 0.2 * min(len(byid[w].get("src", [])), 3)
            d["b"].append(("뚜둥 사전", "me"))
        if w in byid:
            n = log_counts.get(norm(key(byid[w]["name"])), 0)
            if n:
                d["p"] += min(2.0, 0.6 * math.log2(1 + n))
                d["b"].append((f"뚜둥 실검 {n}일", "me"))
        bo = Y.get("bonus", {}).get(w)
        if bo:
            d["p"] += bo["p"]
            d["b"].append((bo["why"], "결산"))
    mx = max([d["p"] for d in sc.values()] or [1])
    for d in sc.values():
        d["i"] = max(1, round(100 * d["p"] / mx))
    rank = sorted([w for w in sc if w in byid], key=lambda w: (-sc[w]["p"], -len(sc[w]["b"]), -len(byid[w].get("src", [])), byid[w]["name"]))
    top, rest = rank[:10], rank[10:]

    def badges(w):  # 12/9 사장님 "구글 올해의 검색어 2025 이런거는 다 빼줘" — 남의 결산 이름은 안 보이고 뚜둥 자체 기록만
        out = [f'<i class="me">{e(nm)}</i>' for nm, k in sc[w]["b"] if k == "me" and nm.startswith("뚜둥 실검")]
        return "".join(out) + f'<em>뚜둥 지수 {sc[w]["i"]}</em>'

    lk = lambda w, c="k": (f'<a class="{c}" href="../w/{e(w)}.html"><span>{e(byid[w]["name"])}</span></a>' if w in inw else f'<b class="{c}"><span>{e(byid[w]["name"])}</span></b>')
    rk_of = lambda w: 1 + sum(1 for x in top if sc[x]["i"] > sc[w]["i"])  # 지수가 같으면 공동 순위
    li = "".join(f'<li><span class="n">{rk_of(w)}</span>{lk(w)}'
                 f'<p class="o">{e(byid[w]["one"])}</p><div class="bd">{badges(w)}</div></li>' for w in top)
    grp = ""
    for g in Y["groups"]:
        L = [w for w in rest if byid[w]["cat"] in g["cats"]]
        if L:
            grp += f'<h2>{e(g["t"])}</h2><ul class="grp2">' + "".join(
                f'<li>{lk(w, "")}<small>{e(byid[w]["one"])}</small></li>' for w in L) + "</ul>"
    pend = "".join(f'<li><a href="{e(p["u"])}" target="_blank" rel="noopener nofollow">{e(p["name"])}</a><small>{e(p["when"])} · 나오면 점수에 넣어요</small></li>' for p in Y.get("pending", []))
    srcl = " · ".join(f'<a href="{e(s["u"])}" target="_blank" rel="noopener nofollow">{e(s["name"])}</a>' for s in Y["sources"])
    yrs = " ".join(f'<a href="{y}.html" class="{"on" if int(y) == yr else ""}">{y}</a>' for y in years) + ' <a href="./">전체 연도</a>'
    url = f"{BASE}year/{yr}.html"
    title = f"{yr} 올해의 키워드 TOP 10"
    desc = f"{yr}년을 정리한 결산 {len(Y['sources'])}곳을 모아 뽑은 올해의 키워드. " + ", ".join(key(byid[w]["name"]) for w in top[:5]) + " 등."
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><script src="/kx.js"></script>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)} | {SITE}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="article"><meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}og/site.jpg"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#FF3D6E"><link rel="icon" href="{ICON}">
{HEAD_FONTS}
<style>{CSS}
{YCSS}</style></head><body><div class="wrap">
{NAV}
<article>
<div class="meta">올해의 키워드</div>
<h1><span>{yr} 올해의 키워드</span></h1>
<p class="yrs">{yrs}</p>
<h2>TOP 10</h2>
<ol class="tl">{li}</ol>
{grp}
{f'<h2>아직 발표 전</h2><ul class="pend">{pend}</ul>' if pend else ''}
<details class="srcd"><summary>참고한 자료</summary><p class="srcl">{srcl}</p></details>
<div class="acts"><button class="b1 kk" id="sh">친구한테 보내기</button><a class="b2" href="../">지금 실검 보기</a></div>
</article>
<footer>내 말로 다시 정리했어요. 빠진 말은 '제보·의견'으로 알려주세요.<br>만든 사람 <a href="https://www.threads.com/@tenpm.lab" target="_blank" rel="noopener">@tenpm.lab</a></footer>
</div><div class="toast" id="t" role="status"></div>
<script defer src="https://t1.kakaocdn.net/kakao_js_sdk/2.8.5/kakao.min.js" crossorigin="anonymous"></script><script src="/kko.js"></script>
<script>
document.getElementById("sh").onclick=async()=>{{const u=location.href,t="{yr} 올해의 키워드 1위는 '{e(key(byid[top[0]]['name']))}'. 몇 개나 알아?";
if(window.kko&&kko(t,u))return;
if(navigator.share){{try{{await navigator.share({{text:t,url:u}});return}}catch(x){{if(x.name==="AbortError")return}}}}
try{{await navigator.clipboard.writeText(t+" "+u)}}catch(x){{}}const s=document.getElementById("t");s.textContent="링크를 복사했어요";s.classList.add("on");setTimeout(()=>s.classList.remove("on"),1800)}};
</script></body></html>
""", (yr, [key(byid[w]["name"]) for w in top[:3]])


INDEX = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><script src="/kx.js"></script>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>올해의 키워드 — 연도별 모음 | {SITE}</title>
<meta name="description" content="해마다 여러 결산을 모아 뽑은 올해의 키워드를 연도별로 모았어요.">
<link rel="canonical" href="{BASE}year/">
<meta name="theme-color" content="#FF3D6E"><link rel="icon" href="{ICON}">
{HEAD_FONTS}
<style>{CSS}
.cal{{list-style:none;margin:0;padding:0}}.cal li{{border-bottom:1px solid var(--line)}}.cal a{{display:block;padding:16px 2px;text-decoration:none}}.cal b{{font-size:19px}}.cal small{{display:block;color:#55546b;font-size:14px;margin-top:4px}}</style></head><body><div class="wrap">
{NAV}
<article>
<div class="meta">결산</div>
<h1><span>올해의 키워드</span></h1>
<p class="lede">해마다 여러 결산을 모아 뚜둥이 다시 뽑았어요.</p>
<ul class="cal">{LI}</ul>
</article>
<footer>만든 사람 <a href="https://www.threads.com/@tenpm.lab" target="_blank" rel="noopener">@tenpm.lab</a></footer>
</div></body></html>
"""


def year_urls():
    return [(f"{BASE}year/", "2026-12-09")] + [(f"{BASE}year/{os.path.basename(p)[:-5]}.html", f"{os.path.basename(p)[:-5]}-12-31") for p in sorted(glob.glob(os.path.join(YD, "[0-9][0-9][0-9][0-9].json")))]


def main():
    items = json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8"))["items"]
    made = []
    paths = sorted(glob.glob(os.path.join(YD, "[0-9][0-9][0-9][0-9].json")), reverse=True)
    years = [os.path.basename(p)[:-5] for p in paths]
    for p in paths:
        yr = os.path.basename(p)[:-5]
        cnt = {}
        for lp in glob.glob(os.path.join(ROOT, "log", f"{yr}-*.json")):
            for r in json.load(open(lp, encoding="utf-8"))["rows"]:
                cnt[norm(r["kw"])] = cnt.get(norm(r["kw"]), 0) + 1
        h, info = build(p, items, cnt, years)
        open(os.path.join(YD, f"{yr}.html"), "w", encoding="utf-8").write(h)
        made.append(info)
    li = "".join(f'<li><a href="{y}.html"><b>{y} 올해의 키워드</b><small>{e(" · ".join(t))} …</small></a></li>' for y, t in made)
    open(os.path.join(YD, "index.html"), "w", encoding="utf-8").write(INDEX.format(SITE=SITE, BASE=BASE, TAG=e(TAG), CSS=CSS, HEAD_FONTS=HEAD_FONTS, ICON=ICON, NAV=NAV, LI=li))
    sp = os.path.join(ROOT, "sitemap.xml")
    if os.path.exists(sp):
        x = open(sp, encoding="utf-8").read()
        x = re.sub(r"<url><loc>[^<]*/year/[^<]*</loc>.*?</url>\n?", "", x)
        x = x.replace("</urlset>", "".join(f"<url><loc>{u}</loc><lastmod>{m}</lastmod></url>\n" for u, m in year_urls()) + "</urlset>")
        open(sp, "w", encoding="utf-8").write(x)
    print("올해의 키워드", made)


if __name__ == "__main__":
    main()
