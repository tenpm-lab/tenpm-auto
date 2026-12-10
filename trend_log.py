"""실검 기록장: 날마다 그날 실검에 올랐던 검색어를 한 페이지로 남긴다 (12/9 사장님 고른 것).

trend_live.py 다음에 돌면서 docs/trend/live.json 을 읽어
  - docs/trend/log/YYYY-MM-DD.json : 그날 검색어 기록 (다음 날에도 남음)
  - docs/trend/log/YYYY-MM-DD.html : '12월 9일 실검 순위' 페이지 (검색에 걸리게)
  - docs/trend/log/index.html      : 날짜 목록
  - docs/trend/sitemap.xml         : 기록장 주소 추가
를 만든다. Claude 사용량 0.
"""
import json, os, re
from datetime import date
from trend_build import SITE, BASE, TAG, CSS, HEAD_FONTS, ICON, NAV, e

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "trend")
LOG = os.path.join(ROOT, "log")
WD = "월화수목금토일"

LCSS = """.days{display:flex;justify-content:space-between;gap:8px;margin:0 0 18px;font-size:14px;font-weight:700}
.days a{text-decoration:none;border:2px solid var(--ink);border-radius:10px;padding:6px 10px;background:#fff}
.sum{font-size:16px;line-height:1.7;margin:0 0 18px;color:#33324a}
.sec{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 18px}.sec span{background:#fff;border:1.5px solid var(--line);border-radius:999px;padding:4px 10px;font-size:13px;font-weight:700}
.lg{list-style:none;margin:0;padding:0;background:#fff;border:3px solid var(--ink);border-radius:18px;box-shadow:5px 5px 0 var(--ink);overflow:hidden}
.lg li{padding:0;border-bottom:1px solid var(--line)}
.lg summary{display:grid;grid-template-columns:44px 1fr 18px;gap:4px 10px;padding:14px 16px;cursor:pointer;list-style:none}.lg summary::-webkit-details-marker{display:none}
.lg summary:after{content:"";grid-column:3;grid-row:1;width:9px;height:9px;border-right:2px solid var(--mute);border-bottom:2px solid var(--mute);transform:rotate(45deg);margin-top:8px}
.lg details[open] summary:after{transform:rotate(-135deg);margin-top:12px}
.lg .dt{padding:0 16px 18px 70px}
.lg .chips{display:flex;flex-wrap:wrap;gap:6px;margin:2px 0 12px}.lg .chips span{background:var(--paper);border-radius:999px;padding:3px 10px;font-size:12.5px;font-weight:700;color:#55546b}
.lg .src{background:var(--paper);border-radius:14px;padding:6px 14px;margin:0 0 12px}
.lg .src a{display:flex;gap:10px;align-items:baseline;justify-content:space-between;padding:10px 0;border-bottom:1px solid #e4e2ee;text-decoration:none;color:var(--ink)}.lg .src a:last-child{border:0}
.lg .src a span{font-size:14.5px;line-height:1.5;font-weight:600;word-break:keep-all;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.lg .src a small{flex:none;font-size:12px;color:var(--mute);white-space:nowrap}
.lg .nv{font-size:13.5px;font-weight:700;color:#55546b;text-underline-offset:3px}.lg li:last-child{border:0}
.lg .rn{font-family:var(--display);font-size:22px;text-align:center;line-height:1.2}.lg li.t .rn{color:var(--ddeum)}
.lg .kw{font-size:18px;font-weight:800;word-break:keep-all}
.ev{font-style:normal;display:inline-block;font-size:12px;font-weight:800;background:var(--ink);color:#fff;border-radius:6px;padding:1px 7px;margin-right:6px;vertical-align:1px}
.lg .w b{font-weight:800}
.lg .w{grid-column:2;grid-row:2;font-size:15px;line-height:1.55;color:#33324a;word-break:keep-all}
.lg .m{grid-column:2;font-size:12.5px;color:var(--mute)}.lg .m a{color:var(--ink);text-underline-offset:3px}
.cal{list-style:none;margin:0;padding:0}.cal li{border-bottom:1px solid var(--line)}
.cal a{display:block;padding:14px 2px;text-decoration:none}.cal b{font-size:17px}.cal small{display:block;color:#55546b;font-size:14px;margin-top:3px;word-break:keep-all}"""


def numb(t):
    """숫자(73배·5000만원·20년 만·2.5배)는 굵게 — 눈에 먼저 걸리게."""
    return t  # 12/9 사장님: 숫자·금액 강조 전부 없앰


SP = os.path.join(ROOT, "s")


def slug(d, kw):
    """12/10 실검마다 '○○ 왜 실검?' 페이지 주소 (s/2026-12-10-검색어.html)."""
    return d + "-" + re.sub(r"[^0-9A-Za-z가-힣]+", "-", kw).strip("-")[:40]


def has_page(r):
    return bool(r.get("why"))


def kw_page(d, r, others):
    from urllib.parse import quote
    name = r.get("topic") or r["kw"]
    url = f"{BASE}s/{quote(slug(d, r['kw']))}.html"
    title = f"{name} 왜 실검? {kday(d)} 무슨 일인지 30초 정리"
    desc = (r.get("why", "") + " " + r.get("story", ""))[:150]
    ns = [n for n in (r.get("news") or []) if n.get("u")][:1]
    news = "".join(f'<a href="{e(n["u"])}" target="_blank" rel="noopener nofollow"><span>{e(re.sub(r"^\[[^]]{1,6}\]\s*", "", n.get("t", "")))}</span><small>{e(n.get("s", ""))}</small></a>' for n in ns)
    tm = r["first"] if r["first"] == r["last"] else f'{r["first"]}~{r["last"]}'
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": title, "datePublished": d,
                     "description": desc, "mainEntityOfPage": url, "publisher": {"@type": "Organization", "name": SITE}}, ensure_ascii=False)
    oth = "".join(f'<li><a href="{quote(slug(d, o["kw"]))}.html"><b>{e(o.get("topic") or o["kw"])}</b><small>{e(o.get("why", ""))}</small></a></li>' for o in others[:8])
    return head(title, desc, url).replace("</head>", f'<meta property="og:title" content="{e(name)}, 왜 실검?"><meta property="og:description" content="{e(r.get("why", ""))}"><meta property="og:image" content="{BASE}og/site.jpg"><meta property="og:url" content="{url}"><meta name="twitter:card" content="summary_large_image"><script type="application/ld+json">{ld}</script></head>', 1) + f"""<article>
<div class="meta">{kday(d)} 실검 · {e(r.get("sec") or "사회")} · 최고 {r["best"]}위 · {tm}</div>
<h1><span>{e(name)}, 왜 실검?</span></h1>
<p class="sum" style="font-size:18px;font-weight:800;color:var(--ink)">{e(r.get("why", ""))}</p>
""" + (f'<div class="why3"><b>30초 정리</b><p>{e(r["story"])}</p></div>' if r.get("story") else "") + (f'<div class="lg" style="box-shadow:none;border-width:2px"><div class="src" style="margin:0">{news}</div></div>' if news else "") + f"""
<p style="margin:22px 0"><a class="b1" href="../">지금 실검 보러 가기</a> <a class="b2" href="../log/{d}.html">{kday(d)} 실검 전체</a></p>
</article>
""" + (f'<h2>같은 날 뜬 실검</h2><ul class="cal">{oth}</ul>' if oth else "") + f"""
<footer>구글 트렌드 한국 급상승 검색어를 30분마다 모아, 기사를 바탕으로 정리해요.<br>만든 사람 <a href="https://www.threads.com/@tenpm.lab" target="_blank" rel="noopener">@tenpm.lab</a></footer>
</div></body></html>
"""


def kday(d):
    y, m, dd = map(int, d.split("-"))
    return f"{m}월 {dd}일 ({WD[date(y, m, dd).weekday()]})"


def head(title, desc, url):
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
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
{LCSS}</style></head><body><div class="wrap">
{NAV}
"""


def day_page(d, rows, prev_d, next_d):
    from urllib.parse import quote
    url = f"{BASE}log/{d}.html"
    top = [r.get("topic") or r["kw"] for r in rows[:5]]
    title = f"{kday(d)} 실검 순위 — 그날 뜬 검색어 {len(rows)}개"
    desc = f"{kday(d)} 실시간 검색어 기록. " + ", ".join(top) + " 등 왜 떴는지 한 줄씩."
    secs = {}
    for r in rows:
        secs[r.get("sec") or "사회"] = secs.get(r.get("sec") or "사회", 0) + 1
    sec = "".join(f"<span>{e(k)} {v}</span>" for k, v in sorted(secs.items(), key=lambda x: -x[1]))
    # 12/9 사장님 "한줄 요약 내용 넣고. 눌러보면 좀 상세 내용 나오는식" — 누르면 펼쳐지는 칸
    li = []
    for i, r in enumerate(rows):
        ev = ""  # 12/9 사장님 "큰돈 표기 이런것도 다 없애줘"
        w = f'<span class="w">{ev}{numb(e(r["why"]))}</span>' if r.get("why") else ""
        tm = r["first"] if r["first"] == r["last"] else f'{r["first"]}~{r["last"]}'
        # 12/9 사장님 "그 아래가 너무 눈에 안들어오는데" → 작은 알약(분야·최고 순위·시간) + 회색 상자 안 기사(한 줄 설명과 같은 얘기 먼저, 다른 얘기는 뺌)
        why_w = {w for w in re.findall(r"[가-힣A-Za-z0-9]{2,}", r.get("why", "")) if w not in r["kw"]}
        def hit(n):
            t = n.get("t", "")
            return sum(1 for w in why_w if w[:2] in t)
        ns = [n for n in (r.get("news") or []) if n.get("u")]
        ns.sort(key=hit, reverse=True)
        if ns and hit(ns[0]) >= 2:
            ns = [n for n in ns if hit(n) >= 2]
        ns = ns[:1]  # 12/10 동기들 피드백 "뉴스 기사는 1개면 충분"
        news = "".join(f'<a href="{e(n["u"])}" target="_blank" rel="noopener nofollow"><span>{e(re.sub(r"^\[[^]]{1,6}\]\s*", "", n.get("t", "")))}</span><small>{e(n.get("s", ""))}</small></a>' for n in ns)
        more = (f'<div class="dt"><div class="chips"><span>{e(r.get("sec") or "사회")}</span><span>그날 최고 {r["best"]}위</span><span>{tm}</span></div>'
                + (f'<p class="st" style="margin:10px 0;padding:12px 14px;background:#FFF9DB;border-radius:12px;font-size:15px;line-height:1.75">{e(r["story"])}</p>' if r.get("story") else "")
                + (f'<div class="src">{news}</div>' if news else "")
                + (f'<a class="nv" href="../s/{quote(slug(d, r["kw"]))}.html">이 실검 따로 보기 ›</a>' if has_page(r) else "")
                + '</div>')  # 12/10 사장님 "괜히 네이버로 유도하고 이런게.." → 네이버 링크 뺌
        li.append(f'<li class="{"t" if i < 3 else ""}"><details><summary><span class="rn">{i + 1}</span><span class="kw">{e(r.get("topic") or r["kw"])}</span>{w}</summary>{more}</details></li>')
    nav = (f'<a href="{prev_d}.html">← {kday(prev_d)}</a>' if prev_d else "<span></span>") + \
          (f'<a href="{next_d}.html">{kday(next_d)} →</a>' if next_d else '<a href="../">오늘 실검 →</a>')
    return head(title, desc, url) + f"""<article>
<div class="meta">실검 기록장</div>
<h1><span>{kday(d)} 실검</span></h1>
<p class="sum">이날 검색 급상승에 오른 검색어 {len(rows)}개를 높이 올라간 순서로 모았어요. 칸마다 그날 가장 높았던 순위와 떠 있던 시간을 적었어요.</p>
<nav class="days">{nav}</nav>
<div class="sec">{sec}</div>
<ol class="lg">{"".join(li)}</ol>
</article>
<h2>다른 날 실검</h2><p><a class="b2" href="./">날짜별로 보기</a> <a class="b1" href="../">지금 실검 보기</a></p>
<footer>구글 트렌드 한국 급상승 검색어를 30분마다 모아 남겨요. 한 줄 설명은 기사 제목을 줄인 거예요.<br>만든 사람 <a href="https://www.threads.com/@tenpm.lab" target="_blank" rel="noopener">@tenpm.lab</a></footer>
</div></body></html>
"""


def index_page(days):
    li = "".join(f'<li><a href="{d}.html"><b>{kday(d)} 실검 {n}개</b><small>{e(", ".join(top))}</small></a></li>' for d, n, top in days)
    return head("실검 기록장 — 날짜별 실시간 검색어", "그날그날 뜬 실시간 검색어를 날짜별로 모아 둔 기록장.", f"{BASE}log/") + f"""<article>
<div class="meta">실검 기록장</div>
<h1><span>그날 뭐가 떴더라?</span></h1>
<p class="sum">날마다 검색 급상승에 오른 검색어를 남겨 둬요. 날짜를 누르면 그날 순위와 왜 떴는지 볼 수 있어요.</p>
<ul class="cal">{li}</ul>
</article>
<footer><a href="../">지금 실검 보기</a><br>만든 사람 <a href="https://www.threads.com/@tenpm.lab" target="_blank" rel="noopener">@tenpm.lab</a></footer>
</div></body></html>
"""


def match_news(kw, news):
    """12/9 검색어가 들어간 기사만(신구 → 故이호재 기사 섞임). 하나도 없으면 그대로."""
    nz = lambda t: re.sub(r"\s", "", (t or "").lower())
    tk = [nz(t) for t in re.split(r"[\s·]+", kw) if len(nz(t)) >= 2]
    hit = [n for n in news if nz(kw) in nz(n.get("t")) or any(k in nz(n.get("t")) for k in tk)]
    return hit or news


def main():
    live = json.load(open(os.path.join(ROOT, "live.json"), encoding="utf-8"))
    os.makedirs(LOG, exist_ok=True)
    d = live.get("date")
    if d and live.get("day"):
        why = live.get("why", {})
        rows = [{"kw": x["kw"], "best": x.get("best", 99), "first": x.get("first", ""), "last": x.get("last", x.get("first", "")),
                 "sec": x.get("sec", ""), "why": (why.get(x["kw"]) or {}).get("why", ""), "ev": (why.get(x["kw"]) or {}).get("ev", ""),
                 "topic": (why.get(x["kw"]) or {}).get("topic", ""),
                 "story": (why.get(x["kw"]) or {}).get("story", "") if (why.get(x["kw"]) or {}).get("sd") == d else "", "news": match_news(x["kw"], x.get("news") or [])[:3]}
                for x in live["day"]
                if not ((why.get(x["kw"]) or {}).get("by") != "AI" and (why.get(x["kw"]) or {}).get("ai", 0) >= 1)]  # AI 검사에서 떨어진 건 기록장에서도 뺌
        rows.sort(key=lambda r: (r["best"], r["first"]))
        json.dump({"date": d, "rows": rows}, open(os.path.join(LOG, f"{d}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    dates = sorted(f[:-5] for f in os.listdir(LOG) if re.match(r"\d{4}-\d\d-\d\d\.json$", f))
    days = []
    for i, dd in enumerate(dates):
        rows = json.load(open(os.path.join(LOG, f"{dd}.json"), encoding="utf-8"))["rows"]
        # 오늘·어제 페이지만 다시 씀 (이전 날 '다음 날' 링크 때문에 어제도)
        if i >= len(dates) - 2 or not os.path.exists(os.path.join(LOG, f"{dd}.html")):
            with open(os.path.join(LOG, f"{dd}.html"), "w", encoding="utf-8") as f:
                f.write(day_page(dd, rows, dates[i - 1] if i else None, dates[i + 1] if i + 1 < len(dates) else None))
            os.makedirs(SP, exist_ok=True)
            pg = [r for r in rows if has_page(r)]
            for r in pg:
                with open(os.path.join(SP, slug(dd, r["kw"]) + ".html"), "w", encoding="utf-8") as f:
                    f.write(kw_page(dd, r, [o for o in pg if o is not r]))
        days.append((dd, len(rows), [r.get("topic") or r["kw"] for r in rows[:3]]))
    with open(os.path.join(LOG, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_page(days[::-1]))
    # sitemap 에 기록장 주소 (trend_build.py 가 다시 만들 때도 넣음)
    sp = os.path.join(ROOT, "sitemap.xml")
    if os.path.exists(sp):
        s = open(sp, encoding="utf-8").read()
        s = re.sub(r"<url><loc>[^<]*/(log|s)/[^<]*</loc>.*?</url>\n?", "", s)
        add = "".join(f"<url><loc>{u}</loc><lastmod>{m}</lastmod></url>\n" for u, m in log_urls(dates))
        s = s.replace("</urlset>", add + "</urlset>")
        open(sp, "w", encoding="utf-8").write(s)
    print("기록장", len(dates), "일")


def log_urls(dates=None):
    if dates is None:
        dates = sorted(f[:-5] for f in os.listdir(LOG) if re.match(r"\d{4}-\d\d-\d\d\.json$", f)) if os.path.isdir(LOG) else []
    from urllib.parse import quote
    out = [(f"{BASE}log/", dates[-1])] if dates else []
    out += [(f"{BASE}log/{d}.html", d) for d in dates]
    for d in dates:  # 12/10 실검별 페이지도 검색에 걸리게
        rows = json.load(open(os.path.join(LOG, f"{d}.json"), encoding="utf-8"))["rows"]
        out += [(f"{BASE}s/{quote(slug(d, r['kw']))}.html", d) for r in rows if has_page(r)]
    return out


if __name__ == "__main__":
    main()
