"""tenpm.lab 전자책 서식으로 마크다운 → PDF.

사용법:  python3 tools/ebook/build.py 원고.md 결과.pdf [--html 미리보기.html]

원고 쓰는 법은 tools/ebook/README.md
"""
import html, re, sys, asyncio, pathlib
import markdown

HERE = pathlib.Path(__file__).parent
CHROME = "/usr/bin/google-chrome"


def esc(s):
    return html.escape(s, quote=False)


def md(text):
    h = markdown.markdown(text, extensions=["tables", "sane_lists"])
    # 그림 사이로 끊긴 번호 목록이 3. 4. 로 이어지게 (CSS 카운터 시작값)
    return re.sub(r'<ol start="(\d+)">', lambda m: '<ol style="counter-reset:step %d">' % (int(m.group(1)) - 1), h)


def front_matter(src):
    meta = {}
    if src.startswith("---"):
        _, fm, src = src.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta, src


def blocks(text, store):
    """특수 블록을 자리표시자로 바꿔 markdown이 건드리지 않게 함."""

    def keep(h):
        store.append(h)
        return f"\n\n@@B{len(store)-1}@@\n\n"

    # ```card 제목 | 태그
    def card(m):
        head, body = m.group(1).strip(), m.group(2).rstrip("\n")
        title, _, tag = head.partition("|")
        when = ""
        lines = body.split("\n")
        if lines and lines[-1].startswith("→ "):
            when = f'<div class="when">{esc(lines[-1][2:])}</div>'
            body = "\n".join(lines[:-1]).rstrip("\n")
        return keep(
            f'<div class="card"><div class="hd"><span>{esc(title.strip())}</span>'
            f'<span class="t">{esc(tag.strip())}<span class="copy">복사해서 쓰세요</span></span></div>'
            f"<pre>{esc(body)}</pre>{when}</div>"
        )

    text = re.sub(r"```card ([^\n]*)\n(.*?)```", card, text, flags=re.S)
    text = re.sub(r"```code\n(.*?)```", lambda m: keep(f'<pre class="code">{esc(m.group(1).rstrip())}</pre>'), text, flags=re.S)

    labels = {"tip": "💡 TIP", "note": "⚠️ 주의", "lock": "🔒 보안"}

    def callout(m):
        kind, body = m.group(1), m.group(2).strip()
        return keep(f'<div class="callout {kind}"><span class="lb">{labels[kind]}</span>{md(body)}</div>')

    text = re.sub(r":::(tip|note|lock)\n(.*?)\n:::", callout, text, flags=re.S)

    def stats(m):
        cells = []
        for line in m.group(1).strip().splitlines():
            big, _, small = line.partition("|")
            cells.append(f"<div><b>{esc(big.strip())}</b>{esc(small.strip()).replace(' / ', '<br>')}</div>")
        return keep('<div class="stats">' + "".join(cells) + "</div>")

    text = re.sub(r":::stats\n(.*?)\n:::", stats, text, flags=re.S)

    def bars(m):
        rows = [[c.strip() for c in l.split("|")] for l in m.group(1).strip().splitlines()]
        top = max(float(r[1].replace(",", "")) for r in rows)
        out = []
        for r in rows:
            w = 105 * float(r[1].replace(",", "")) / top
            note = f'<span class="x">{esc(r[2])}</span>' if len(r) > 2 else ""
            out.append(f'<div class="row"><span class="l">{esc(r[0])}</span><span class="b" style="width:{w:.0f}mm"></span><span class="v">{esc(r[1])}</span>{note}</div>')
        return keep('<div class="bars">' + "".join(out) + "</div>")

    text = re.sub(r":::bars\n(.*?)\n:::", bars, text, flags=re.S)

    def end(m):
        return keep(f'<div class="end">{md(m.group(1).strip())}</div>')

    text = re.sub(r":::end\n(.*?)\n:::", end, text, flags=re.S)
    text = re.sub(r"\[\[shot: ?(.*?)\]\]", lambda m: keep(f'<div class="shot">📸 {esc(m.group(1))}</div>'), text)

    def img(m):
        path, _, cap = m.group(1).partition("|")
        src = pathlib.Path(path.strip()).resolve().as_uri()
        c = f"<figcaption>{esc(cap.strip())}</figcaption>" if cap.strip() else ""
        return keep(f'<figure><img src="{src}">{c}</figure>')

    text = re.sub(r"\[\[img: ?(.*?)\]\]", img, text)
    return text


def render(src):
    meta, src = front_matter(src)
    store = []
    chapters = re.split(r"^# ", src, flags=re.M)[1:]
    toc, body = [], []
    for i, ch in enumerate(chapters, 1):
        title, _, rest = ch.partition("\n")
        lead = ""
        m = re.match(r"\s*\+ (.*)\n", rest)
        if m:
            lead, rest = m.group(1), rest[m.end():]
        inner = md(blocks(rest, store))
        inner = re.sub(r"<p>@@B(\d+)@@</p>", lambda m: store[int(m.group(1))], inner)
        title = title.strip()
        m = re.match(r"(\d+) · (.+)", title)  # "# 03 · 제목" 이면 그 번호를 씀
        if m:
            num, title = m.group(1), m.group(2)
        elif meta.get("numbering") == "title":  # 번호를 제목에서만 쓰는 책: 나머지 장은 번호 없음
            num = "·"
        else:
            num = f"{i:02d}"
        toc.append(f'<li><span class="n">{num}</span><span>{esc(title.strip())}</span></li>')
        body.append(
            f'<section class="chapter"><div class="opener"><div class="num">{num}</div>'
            f"<h1>{esc(title.strip())}</h1>" + (f'<div class="lead">{esc(lead)}</div>' if lead else "")
            + f"</div>{inner}</section>"
        )
    br = lambda s: esc(s).replace(" / ", "<br>")
    cover = (
        f'<section class="cover {meta.get("cover","")}"><span class="tag">{esc(meta.get("tag",""))}</span>'
        f'<div class="title">{br(meta.get("title",""))}</div>'
        f'<div class="subtitle">{br(meta.get("subtitle",""))}</div>'
        f'<div class="deco">{esc(meta.get("deco",""))}</div>'
        f'<div class="author"><b>{esc(meta.get("author",""))}</b><br>{br(meta.get("author_note",""))}</div></section>'
    )
    tocs = '<section class="toc"><h2 class="toc-h">차례</h2><ol>' + "".join(toc) + "</ol></section>"
    css = (HERE / "ebook.css").read_text()
    if len(toc) > 14:  # 장이 많으면 차례를 촘촘하게 (한 쪽에 들어가게)
        css += ".toc li{ padding:1.4mm 0; font-size:10.5pt; } .toc h2.toc-h{ margin-bottom:6mm; }"
    if meta.get("img_h"):  # 그림 최대 높이 (기본 120mm)
        css += "figure img{ max-height:%s; }" % meta["img_h"]
    foot = meta.get("footer", meta.get("author", "")).replace('"', "'")
    if foot:  # 쪽마다 아래 왼쪽에 누구 책인지
        css += '@page{ @bottom-left{ content:"%s"; font-size:8.5pt; color:#6b7280; } } @page cover{ @bottom-left{ content:none; } }' % foot
    return f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>{css}</style></head><body>{cover}{tocs}{"".join(body)}</body></html>'


async def to_pdf(html_path, pdf_path):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)
        pg = await b.new_page()
        await pg.goto(pathlib.Path(html_path).resolve().as_uri())
        await pg.wait_for_timeout(800)
        await pg.pdf(path=pdf_path, format="A4", print_background=True, prefer_css_page_size=True)
        await b.close()


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    h = render(pathlib.Path(src).read_text(encoding="utf-8"))
    hp = sys.argv[sys.argv.index("--html") + 1] if "--html" in sys.argv else str(pathlib.Path(out).with_suffix(".html"))
    pathlib.Path(hp).write_text(h, encoding="utf-8")
    asyncio.run(to_pdf(hp, out))
    print("만듦:", out)
