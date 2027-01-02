"""트렌드 사이트 정적 페이지 만들기.

docs/trend/data.json 을 읽어서
  - docs/trend/w/<id>.html   : 항목마다 한 페이지 (검색에 '○○ 뜻'으로 걸리게)
  - docs/trend/og/<id>.jpg   : 링크 미리보기 그림 (카톡·쓰레드에 붙일 때 보이는 그림)
  - docs/trend/og/site.jpg   : 사이트 대표 그림
  - docs/trend/sitemap.xml   : 검색엔진에 알려줄 주소 목록
  - docs/trend/index.html    : <!--ALL-->…<!--/ALL--> 사이에 전체 목록 링크
를 만든다. 사이트 이름·주소는 맨 위 두 줄만 바꾸면 된다.
"""
import html, json, os, re, sys
from datetime import date, datetime, timedelta

SITE = "뚜둥"
BASE = "https://ttudung.com/"
TAG = "요즘 뭐 뜸? 넘겨보면 앎"  # 12/17 사장님 슬로건(이전: 실검이 돌아왔다)

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "trend")
# 12/9 사장님 "멘트가 좀 별로… 후킹되서 눌러보면 좋을듯" → 미리보기는 답을 숨기고 궁금하게
OG_VER = "2"
HOOK_IMG = "이게 무슨 뜻인지 알아? 눌러서 3초 만에 확인"
HOOK_D = "아는 사람만 아는 요즘 그거. 눌러서 3초 만에 확인 👀"
SHARE_T = "이거 알아? 👀"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
ST = {"hot": "요즘 대세", "rising": "떠오르는 중", "steady": "꾸준히 씀", "fading": "지난 유행"}
e = lambda s: html.escape(str(s or ""), quote=True)


def eff(it, today=None):
    """화면과 같은 '저절로 식는' 규칙: 끝난 행사·두 달 조용 → 지난 유행, 3주 조용한 지금 뜸 → 뜨는 중."""
    s = it.get("status")
    if s in ("steady", "fading"):
        return s
    today = today or date.today().isoformat()
    if it.get("until") and it["until"] < today:
        return "fading"
    try:
        a = (date.fromisoformat(today) - date.fromisoformat(it.get("seen", today))).days
    except ValueError:
        a = 0
    if a > 60:
        return "fading"
    if s == "hot" and a > 21:
        return "rising"
    return s


def key(name):
    """'캥 (유료캥·블루투스캥)' -> '캥'. 검색어로 쓸 핵심 이름."""
    return re.split(r"\s[\(（]", name)[0].strip()


def og_image(path, title, sub, chip):
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    if not os.path.exists(FONT):
        return False
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), "#F5F4FA")
    d = ImageDraw.Draw(im)
    big = lambda s: ImageFont.truetype(FONT, s, index=1)
    reg = lambda s: ImageFont.truetype(FONT_R, s, index=1)
    # 로고 타일
    tile = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    td.rounded_rectangle((0, 0, 119, 119), 34, fill="#FF3D6E")
    td.text((60, 58), SITE, font=big(40), fill="white", anchor="mm")
    tile = tile.rotate(4, resample=Image.BICUBIC, expand=True)
    im.paste(tile, (64, 58), tile)
    d.text((210, 92), SITE, font=big(44), fill="#1B1A33", anchor="lm")
    d.text((210, 140), "뜻까지 알려주는 요즘 쇼츠", font=reg(28), fill="#8A8AA3", anchor="lm")
    # 분류 칩
    if chip:
        f = big(26)
        w = d.textlength(chip, font=f)
        d.rounded_rectangle((W - 64 - w - 36, 72, W - 64, 124), 14, outline="#1B1A33", width=4, fill="white")
        d.text((W - 64 - w / 2 - 18, 98), chip, font=f, fill="#1B1A33", anchor="mm")
    # 제목: 길면 줄이기
    size = 108
    while size > 56 and d.textlength(title, font=big(size)) > W - 140:
        size -= 6
    f = big(size)
    tw = d.textlength(title, font=f)
    y = 330
    d.rectangle((64, y + size * 0.18, 64 + min(tw, W - 128) + 12, y + size * 0.62), fill="#FFE45C")
    d.text((70, y), title, font=f, fill="#1B1A33", anchor="lm")
    # 한 줄 설명 (두 줄까지)
    f = reg(34)
    words, lines, cur = list(sub), [], ""
    for ch in words:
        if d.textlength(cur + ch, font=f) > W - 140:
            lines.append(cur); cur = ""
            if len(lines) == 2:
                break
        cur += ch
    if len(lines) < 2 and cur:
        lines.append(cur)
    elif len(lines) == 2 and cur:
        lines[1] = lines[1][:-1] + "…"
    for i, ln in enumerate(lines[:2]):
        d.text((70, 448 + i * 50), ln, font=f, fill="#3C3B52", anchor="lm")
    d.rectangle((0, H - 18, W, H), fill="#FF3D6E")
    im.save(path, "JPEG", quality=82, optimize=True)
    return True


def lines(t):
    import re as _re
    return "".join(f"<p>{e(x)}</p>" for x in _re.split(r"(?<=[.!?])\s+", t or "") if x.strip())

CSS = """figure.card{margin:18px 0 6px}figure.card img{width:100%;max-width:300px;margin:0 auto;height:auto;border-radius:14px;display:block;border:1px solid #E4E2EE}figure.card figcaption{font-size:12px;color:#8A8AA3;margin-top:6px;text-align:center}
:root{--ink:#1B1A33;--paper:#F5F4FA;--ddeum:#FF3D6E;--hl:#FFE45C;--mute:#8A8AA3;--line:#E4E2EE;--display:"Black Han Sans","SUIT",sans-serif;--body:"SUIT",-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif}
*{box-sizing:border-box}html,body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);-webkit-font-smoothing:antialiased}
a{color:inherit}:focus-visible{outline:3px solid var(--ddeum);outline-offset:2px;border-radius:6px}
.wrap{max-width:720px;margin:0 auto;padding:0 18px 72px}
.sub{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:8px;margin:0 -18px 22px;padding:10px 18px;background:var(--paper);border-bottom:1px solid var(--line)}
.sub .bk,.sub .hm{border:2px solid var(--ink);background:#fff;color:var(--ink);border-radius:12px;padding:8px 14px;font:800 14px/1 var(--body);cursor:pointer;text-decoration:none}
.sub .sl{margin:0 auto;text-decoration:none}.sub .logo{width:auto;height:34px;padding:0 10px;font-size:15px;border-radius:11px}
.top{display:flex;align-items:center;gap:12px;margin:6px 0 26px;text-decoration:none}
.logo{width:42px;height:42px;border-radius:13px;background:var(--ddeum);color:#fff;display:grid;place-items:center;font-family:var(--display);font-size:15px;letter-spacing:-.5px;transform:rotate(-4deg);flex:none}
.brand{font-family:var(--display);font-size:22px}.tag{font-size:12px;color:var(--mute)}
.meta{font-size:13px;color:var(--mute);margin-bottom:6px}
h1{font-family:var(--body);font-weight:800;font-size:36px;letter-spacing:-.8px;line-height:1.25;margin:4px 0 12px;word-break:keep-all}
h1 span{background:linear-gradient(transparent 58%,var(--hl) 58%)}
.lede{font-size:19px;font-weight:800;line-height:1.5;margin:0 0 16px}.aka{font-size:13px;color:var(--mute);margin:-8px 0 16px}
.ex{background:#fff;border-radius:12px;padding:12px 14px;margin:0 0 16px;font-size:16px;border:2px solid var(--line)}
.why3+.why3{margin-top:-6px}.why3.og{background:#FFF1F5;border-left-color:var(--ddeum)}.why3.og b{color:#C2185B}.why3.us{background:#F1F0F8;border-left-color:var(--ink)}.why3.us b{color:var(--ink)}.why3 .say{display:inline-block;background:#fff;border:1.5px solid #D9D7E8;border-radius:16px 16px 16px 4px;padding:9px 14px;font-weight:700;line-height:1.55}
.txt{font-size:16px;line-height:1.8;color:#33324a}
/* 12/11 사장님 "설명이랑 예시 있는 부분 문구나 디자인이 좀 ai 같대" → 색 상자 3개 대신 사전처럼: 이름 밑 회색 유래, 카톡 말풍선 예문, 선 하나 아래 본문 */
.ety{font-size:14px;color:var(--mute);margin:-4px 0 12px;line-height:1.55;word-break:keep-all}
.chat{display:flex;justify-content:flex-end;margin:2px 0 18px}
.bub{max-width:85%;margin:0;background:var(--hl);color:var(--ink);font-size:15.5px;line-height:1.5;padding:10px 14px;border-radius:18px 18px 4px 18px;word-break:keep-all}
.wb{border-top:1px solid var(--line);padding-top:14px;margin:0 0 16px}
.wb h4{margin:0 0 6px;font-size:13px;font-weight:700;color:var(--mute)}
.wb p{margin:0 0 6px;font-size:17px;line-height:1.75;color:#2b2a40;word-break:keep-all}.wb p:last-child{margin:0}
.wmore{margin:-6px 0 16px}.wmore summary{list-style:none;cursor:pointer;display:inline-flex;align-items:center;gap:4px;font-size:13.5px;font-weight:700;color:var(--mute);padding:4px 0}.wmore summary::-webkit-details-marker{display:none}.wmore summary::after{content:"▾";font-size:11px;transition:transform .15s}.wmore[open] summary::after{transform:rotate(180deg)}.wmore summary:focus-visible{outline:2px solid var(--ddeum);outline-offset:2px;border-radius:4px}
.wmore .mb{padding:6px 0 0 12px;border-left:2px solid var(--line);margin-top:4px}.wmore .mb p{margin:0 0 6px;font-size:16.5px;line-height:1.75;color:#2b2a40;word-break:keep-all}.wmore .mb p:last-child{margin:0}
.why3{background:#FFFBEA;border-left:4px solid var(--hl);border-radius:0 14px 14px 0;padding:16px 18px;margin:8px 0 18px}
.why3 b{display:block;font-size:13px;font-weight:800;color:#8a6d00;margin-bottom:8px}
.why3 p{margin:0 0 10px;font-size:17px;line-height:1.75;color:#2b2a40;word-break:keep-all}.why3 p:last-child{margin:0}
.boss{border-left:4px solid var(--hl);background:#FFFBEA;border-radius:0 12px 12px 0;padding:12px 14px;margin:18px 0;font-size:16px;line-height:1.6}
.boss b{display:block;font-size:13px;margin-bottom:2px}
.srcs{font-size:13px;color:var(--mute);line-height:2}.srcs a{color:var(--ink);margin-right:12px;text-underline-offset:3px}
.acts{display:flex;gap:8px;margin:22px 0 0;flex-wrap:wrap}
.b1,.b2{border:2px solid var(--ink);border-radius:12px;padding:11px 16px;font-size:15px;font-weight:800;cursor:pointer;text-decoration:none;display:inline-block;font-family:inherit}
.b1{background:var(--ddeum);color:#fff;border-color:var(--ddeum)}.b2{background:#fff;color:var(--ink)}
h2{font-family:var(--display);font-weight:400;font-size:22px;margin:40px 0 8px}
.rel{list-style:none;margin:0;padding:0}.rel li{border-bottom:1px solid var(--line)}
.rel a{display:block;padding:12px 2px;text-decoration:none}.rel b{font-size:16px}.rel small{display:block;color:#55546b;font-size:14px;margin-top:2px}
footer{margin-top:40px;font-size:12px;color:var(--mute);line-height:1.8}
.toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);background:var(--ink);color:#fff;padding:10px 16px;border-radius:12px;font-size:14px;opacity:0;transition:opacity .2s;pointer-events:none}.toast.on{opacity:1}"""

# 12/9 사장님 "창 들어가면 홈이랑 뒤로가기가 있어야할거 같은데" — 하위 페이지 위쪽 고정 막대
MOVE = '<script>/* 12/10 주소 이사: 옛 주소로 오면 ttudung.com 으로 */if(/github\\.io$/.test(location.hostname))location.replace("https://ttudung.com"+location.pathname.replace(/^\\/tenpm-auto\\/trend/,"")+location.search+location.hash)</script>'
# 12/11 방문자 수 세기(GoatCounter, 쿠키·개인정보 없음). 코드 ttudung
GC = '<script data-goatcounter="https://ttudung.goatcounter.com/count" async src="/gc.js"></script>'
NAV = (MOVE + GC + '<nav class="sub"><button class="bk" type="button" onclick="(document.referrer.indexOf(location.host)>-1&&history.length>1)?history.back():location.href=\'../\'">← 뒤로</button>'
       f'<a class="sl" href="../" aria-label="{SITE} 홈"><span class="logo">{SITE}</span></a><a class="hm" href="../">홈</a></nav>'
       + '<script>/* 문장마다 줄바꿈 (12/10 사장님 "문장별로 끊어져 보이면") */(function(){var S="p,.txt,.one,.o,small,dd,.why",R=/(?<=[가-힣A-Za-z0-9)\\]\'"’”][.?!])\\s+(?=\\S)/;function f(r){if(!r||r.nodeType!==1)return;var L=[].slice.call(r.querySelectorAll(S));if(r.matches(S))L.unshift(r);L.forEach(function(el){if(el.closest("button,label,h1,h2,h3,.nobr"))return;[].slice.call(el.childNodes).forEach(function(n){if(n.nodeType!==3||!R.test(n.data))return;var fr=document.createDocumentFragment();n.data.split(R).forEach(function(t,i){if(i)fr.appendChild(document.createElement("br"));fr.appendChild(document.createTextNode(t))});n.replaceWith(fr)})})}function go(){f(document.body);new MutationObserver(function(m){m.forEach(function(x){x.addedNodes.forEach(f)})}).observe(document.body,{childList:true,subtree:true})}document.readyState=="loading"?document.addEventListener("DOMContentLoaded",go):go()})();</script>')

# 12/10 탭 4개: 신조어(말·키워드·말로 쓰는 밈 word=1) / 요즘(나머지)
def isch(it): return bool(it.get("ch")) or "챌린지" in it.get("name", "")
def isw(it): return not isch(it) and (it.get("cat") in ("말", "키워드") or bool(it.get("word")))   # 12/15 말이면 '이게 뭔 말', 것이면 '이게 뭔데'
def lbl(it):
    if isw(it): return {"말": "유행어", "키워드": "트렌드 용어"}.get(it["cat"], "밈")
    if isch(it) or it.get("cat") == "온라인": return "SNS·챌린지"
    return it.get("cat", "")


HEAD_FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
              '<link href="https://fonts.googleapis.com/css2?family=Black+Han+Sans&display=swap" rel="stylesheet">'
              '<link href="https://cdn.jsdelivr.net/gh/sun-typeface/SUIT@2/fonts/static/woff2/SUIT.css" rel="stylesheet">')
ICON = "/favicon.ico?v=2"   # 12/13 data: 아이콘은 구글 검색 결과에 안 떠서(지구본) 실제 파일로


UNIT = re.compile(r"(\d+)\s*(일|개|번|명|살|년|월|시간|분|초|가지|위|등|호|차|대|권|장|층|평|원|만원)(?=\s|$)")


def others(name, alt):
    """화면에 보일 다른 이름: 이름에 이미 들어 있거나 띄어쓰기·가운뎃점만 다른 것은 뺌(같은 말이 반복돼 보임)"""
    norm = lambda s: re.sub(r"[\s·]", "", s)
    out, seen = [], {norm(name)}
    for a in alt:
        if norm(a) not in seen and norm(a) not in norm(name):
            seen.add(norm(a))
            out.append(a)
    return out


def variants(it):
    """12/11 사장님 "366일 스트랩 이라고 정확히 검색해야 나오는데 366 스트랩 이런식으로 검색해도 뚜둥에서 보이면 좋겠는데"
    → 숫자 뒤 단위 뺀 이름·띄어쓰기 없는 이름·aka(직접 넣은 다른 이름)를 '이렇게도 불러요'로 페이지에 적음"""
    n = it["name"]
    out = list(it.get("aka") or [])
    out.append(UNIT.sub(r"\1", n))
    if " " in n:
        out.append(n.replace(" ", ""))
    res, seen = [], {n}
    for v in out:
        v = re.sub(r"\s+", " ", v).strip()
        if v and v not in seen:
            res.append(v)
            seen.add(v)
    return res


# 1/2 검색 색인이 621→107 로 줄어듦: 내용이 짧은 페이지는 검색에서 뺌(noindex·sitemap 제외, 페이지는 그대로 열림).
# 남기는 기준 = '왜 떴냐면' + 유래나 예문 + 본문 80자 이상, 또는 검색에 이미 잡힌 페이지.
SEARCHED = {"dootalchul", "366strap", "igamdong", "nopnop", "aljal", "urbandict", "chillguy", "ohasa", "muhangame"}


def rich(it):
    return it["id"] in SEARCHED or bool(it.get("why") and (it.get("org") or it.get("example")) and len(it.get("body", "")) >= 80)


def page(it, related, has_og):
    k = key(it["name"])
    url = f"{BASE}w/{it['id']}.html"
    alt = variants(it)
    title = f"{k} 뜻 — {it['one']}"
    t_alt = [a for a in alt if a.replace(" ", "") not in (k.replace(" ", ""), it["name"].replace(" ", ""))]
    if "(" in it["name"] and it["name"].replace(" ", "") != k.replace(" ", ""):   # 이름에 괄호 설명이 있으면 그대로 (케데헌(케이팝데몬헌터스) 뜻)
        title = f"{re.sub(r'\s*\(', '(', it['name'])} 뜻 — {it['one']}"
    elif t_alt:   # 12/15 '67 (식스세븐)' 제목이 '67(67(식스세븐)) 뜻'으로 겹쳤음 → 이름과 띄어쓰기만 다른 건 제목에 안 붙임
        title = f"{k}({t_alt[0]}) 뜻 — {it['one']}"
    desc = (it["one"] + ". " + it["body"])[:150]
    og = f"{BASE}og/{it['id']}.jpg" if has_og else f"{BASE}og/site.jpg"
    ld = {"@context": "https://schema.org", "@type": "DefinedTerm", "name": k, "description": it["one"],
          "inDefinedTermSet": {"@type": "DefinedTermSet", "name": f"{SITE} 트렌드 사전", "url": BASE}, "url": url, "image": og}
    if alt:
        ld["alternateName"] = alt
    srcs = " ".join(f'<a href="{e(s["u"])}" target="_blank" rel="noopener nofollow">{e(s["t"])}</a>' for s in it.get("src", []))
    rel = "".join(f'<li><a href="{e(r["id"])}.html"><b>{e(r["name"])}</b><small>{e(r["one"])}</small></a></li>' for r in related)
    # 12/10 사장님 "유래가 뭔지도… 실 사례 예시도 하나정도씩"
    ety = f'<p class="ety">{e(it["org"])}</p>' if it.get("org") else ""
    ex = f'<div class="chat"><p class="bub">{e(it["example"])}</p></div>' if it.get("example") else ""
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><script src="/kx.js"></script>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)} | {SITE}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{e(k)}, 이거 뭔지 알아?">
<meta property="og:description" content="{HOOK_D}">
<meta property="og:type" content="article"><meta property="og:url" content="{url}">
<meta property="og:image" content="{og}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#FF3D6E"><link rel="icon" href="{ICON}" sizes="48x48"><link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png?v=2"><link rel="apple-touch-icon" href="/icon-180.png?v=2"><meta name="robots" content="{'max-image-preview:large' if rich(it) else 'noindex,follow'}">
{HEAD_FONTS}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{CSS}</style></head><body><div class="wrap">
{NAV}
<article>
<div class="meta">{e(lbl(it))} · {ST.get(eff(it), '')} · {e(it.get('since'))}</div>{'<p style="margin:6px 0 0;font-size:13px;color:#2F7A55">🌱 막 뜬 말이에요. 아직 소개한 곳이 많지 않아요.</p>' if it.get('fresh') and (it.get('first') or it.get('added') or '') >= (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d') else ''}
<h1><span>{e(it['name'])}</span></h1>
{ety}<p class="lede">{e(it['one'])}</p>
{('<p class="aka">이렇게도 불러요 · ' + e(', '.join(others(k, alt))) + '</p>') if others(k, alt) else ''}
{ex}
<div class="why3"><b>왜 떴냐면</b>{('<p>' + e(it['why']) + '</p>') if it.get('why') else lines(it['body'])}</div>
{('<details class="wmore" open><summary>좀 더 자세히</summary><div class="mb">' + lines(it['body']) + '</div></details>') if it.get('why') else ''}
<figure class="card"><img src="{og}" alt="{e(k)} 뜻 카드" width="1200" height="630" loading="lazy"><figcaption>친구한테 보내면 이 카드가 떠요</figcaption></figure>
<div class="srcs">출처 {srcs}</div>
<div class="acts"><button class="b1 kk" id="sh">친구한테 보내기</button><a class="b2" href="../#t={'word' if isw(it) else 'dict'}">{'이게 뭔 말 더 보기' if isw(it) else '이게 뭔데 더 보기'}</a></div>
</article>
<h2>같이 보면 좋은 것</h2><ul class="rel">{rel}<li><a href="../moeum.html"><b>요즘 신조어 뜻 모음</b><small>자주 헷갈리는 말을 한 화면에서</small></a></li></ul>
<footer>마지막 확인 {e(it.get('seen'))} · 출처를 내 말로 다시 정리했어요. 틀린 내용은 알려주세요.<br>만든 사람 <a href="https://www.threads.com/@tenpm.lab" target="_blank" rel="noopener">@tenpm.lab</a></footer>
</div><div class="toast" id="t" role="status"></div>
<script defer src="https://t1.kakaocdn.net/kakao_js_sdk/2.8.5/kakao.min.js" crossorigin="anonymous"></script><script src="/kko.js"></script>
<script>
document.getElementById("sh").onclick=async()=>{{const u=location.href,t="{SHARE_T}";
if(window.kko&&kko(t,u,false,document.querySelector('meta[property="og:image"]').content))return;
if(navigator.share){{try{{await navigator.share({{text:t,url:u}});return}}catch(x){{if(x.name==="AbortError")return}}}}
try{{await navigator.clipboard.writeText(t+" "+u)}}catch(x){{}}const s=document.getElementById("t");s.textContent="링크를 복사했어요";s.classList.add("on");setTimeout(()=>s.classList.remove("on"),1800)}};
</script></body></html>
"""


def moeum(items):
    """12/26 "뚜둥 유입 늘리자": 뜻을 한 화면에 모은 페이지(검색 '신조어 뜻 모음'·카톡에 링크 하나로 보내기). 대상 = 12/26 에 채운 '꾸준히 쓰는 말'."""
    lst = sorted([x for x in items if x.get("added") == "2026-12-26" and x.get("status") == "steady"], key=lambda x: x["name"])
    n = len(lst)
    url = f"{BASE}moeum.html"
    title = f"요즘 신조어 뜻 모음 {n}개 — 아이·후배 말이 알쏭달쏭할 때"
    desc = " · ".join(key(x["name"]) for x in lst[:12]) + " 뜻을 한 줄씩 바로 보여드려요."
    rows = "".join(f'<li><a href="w/{e(x["id"])}.html"><b>{e(x["name"])}</b><small>{e(x["one"])}</small></a></li>' for x in lst)
    with open(os.path.join(ROOT, "moeum.html"), "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><script src="/kx.js"></script>
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)} | {SITE}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="article"><meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}og/site3.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#FF3D6E"><link rel="icon" href="{ICON}" sizes="48x48"><link rel="apple-touch-icon" href="/icon-180.png?v=2">
{HEAD_FONTS}
<style>{CSS}</style></head><body><div class="wrap">
{NAV.replace("href=\'../\'", "href=\'./\'").replace("location.href=\'../\'", "location.href=\'./\'").replace('href="../"', 'href="./"')}
<h1><span>요즘 신조어 뜻 모음</span></h1>
<p class="lede">아이나 후배 말이 알쏭달쏭할 때, {n}개를 한 줄씩 볼 수 있어요.</p>
<div class="acts" style="margin:0 0 18px"><a class="b1" href="./?d">몇 개나 아는지 풀어보기</a></div>
<ul class="rel">{rows}</ul>
<footer>단어를 누르면 예문과 출처가 나와요.<br>만든 사람 <a href="https://www.threads.com/@tenpm.lab" target="_blank" rel="noopener">@tenpm.lab</a></footer>
</div></body></html>
""")
    return url


def related_of(it, items):
    """'같이 보면 좋은 것' 6개. 12/26: 최근 것만 골랐더니 1043쪽 중 35쪽만 링크를 받아 구글이 나머지를 안 담음
    → 같은 분류를 id 순 고리로 이어 다음 4개(모든 쪽이 4곳 이상에서 링크받음) + 최근 것 2개."""
    ring = sorted([x for x in items if x["cat"] == it["cat"]], key=lambda x: x["id"])
    i = next(n for n, x in enumerate(ring) if x["id"] == it["id"])
    out = [ring[(i + k) % len(ring)] for k in range(1, 5) if k < len(ring)]
    used = {it["id"]} | {x["id"] for x in out}
    out += sorted([x for x in items if x["id"] not in used], key=lambda x: x.get("seen", ""), reverse=True)[:6 - len(out)]
    return out


def main():
    d = json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8"))
    items = d["items"]
    os.makedirs(os.path.join(ROOT, "w"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "og"), exist_ok=True)
    only_new = "--fast" in sys.argv
    vf = os.path.join(ROOT, "og", ".ver")
    if not os.path.exists(vf) or open(vf).read().strip() != OG_VER:
        only_new = False  # 그림 모양이 바뀌면 전부 다시
        open(vf, "w").write(OG_VER)
    for _f in ("site.jpg", "site2.jpg"):  # site3.jpg 는 recipe/brand/ttudung_mascot.py
        og_image(os.path.join(ROOT, "og", _f), "요즘 뭐 뜸? 넘겨보면 앎", "요즘 뜨는 말·장소·먹거리, 영상 보고 뜻까지 3초", "")
    ids = set()
    for it in items:
        ids.add(it["id"])
        jp = os.path.join(ROOT, "og", f"{it['id']}.jpg")
        has = os.path.exists(jp)
        if not (only_new and has):
            has = og_image(jp, key(it["name"]), HOOK_IMG, it["cat"]) or has
        related = related_of(it, items)
        with open(os.path.join(ROOT, "w", f"{it['id']}.html"), "w", encoding="utf-8") as f:
            f.write(page(it, related, has))
    # 지워진 항목 페이지 정리
    for fn in os.listdir(os.path.join(ROOT, "w")):
        if fn.endswith(".html") and fn[:-5] not in ids:
            os.remove(os.path.join(ROOT, "w", fn))
    # sitemap
    today = date.today().isoformat()
    urls = [f"<url><loc>{BASE}</loc><lastmod>{today}</lastmod></url>"]
    def img(it):
        return (f"<image:image><image:loc>{BASE}og/{it['id']}.jpg</image:loc></image:image>"
                if os.path.exists(os.path.join(ROOT, "og", f"{it['id']}.jpg")) else "")
    urls += [f"<url><loc>{BASE}w/{it['id']}.html</loc><lastmod>{it.get('seen', today)}</lastmod>{img(it)}</url>" for it in items if rich(it)]
    from trend_log import log_urls  # 실검 기록장 주소도
    urls += [f"<url><loc>{u}</loc><lastmod>{m}</lastmod></url>" for u, m in log_urls()]
    from trend_year import year_urls  # 올해의 키워드 주소도
    urls += [f"<url><loc>{u}</loc><lastmod>{m}</lastmod></url>" for u, m in year_urls()]
    urls.append(f"<url><loc>{moeum(items)}</loc><lastmod>{today}</lastmod></url>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + "\n".join(urls) + "\n</urlset>\n")
    # RSS (12/14: 네이버 서치어드바이저 'RSS 제출'용 — 새 말이 들어오면 네이버가 더 빨리 가져감)
    from email.utils import format_datetime
    def rdate(d):
        try: return format_datetime(datetime.fromisoformat(d[:10]).replace(hour=9))
        except Exception: return format_datetime(datetime.now())
    fresh = sorted(items, key=lambda x: x.get("added") or x.get("seen") or "", reverse=True)[:50]
    ritems = "".join(f"<item><title>{e(key(x['name']))} 뜻</title><link>{BASE}w/{e(x['id'])}.html</link><guid>{BASE}w/{e(x['id'])}.html</guid>"
                     f"<description>{e(x.get('one', ''))}</description><pubDate>{rdate(x.get('added') or x.get('seen') or '')}</pubDate></item>" for x in fresh)
    with open(os.path.join(ROOT, "rss.xml"), "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{SITE} — 요즘 뜨는 말</title><link>{BASE}</link>'
                f'<description>실검과 요즘 뜨는 말, 뜻까지</description><language>ko</language>{ritems}</channel></rss>\n')
    # index.html 전체 목록 (가나다순, 검색엔진도 링크를 따라갈 수 있게)
    ip = os.path.join(ROOT, "index.html")
    s = open(ip, encoding="utf-8").read()
    byname = sorted(items, key=lambda x: x["name"])
    links = " ".join(f'<a href="w/{e(x["id"])}.html">{e(key(x["name"]))}</a>' for x in byname)
    block = f'<!--ALL--><details class="all"><summary>가나다순 전체 목록 ({len(items)}개)</summary><p>{links}</p></details><!--/ALL-->'
    if "<!--ALL-->" in s:
        s = re.sub(r"<!--ALL-->.*?<!--/ALL-->", lambda m: block, s, flags=re.S)
    else:
        s = s.replace("  <footer>", "  " + block + "\n\n  <footer>", 1)
    if 'href="moeum.html"' not in s:
        s = s.replace("<!--ALL-->", '<p><a href="moeum.html">요즘 신조어 뜻 모음</a></p><!--ALL-->', 1)
    open(ip, "w", encoding="utf-8").write(s)
    print("pages", len(items))


if __name__ == "__main__":
    main()
