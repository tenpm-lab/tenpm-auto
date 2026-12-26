# '요즘 말 뜻' 블로그 그림 (뚜둥 색). 사용법: python3 blog/make_word_cards.py 원고.py [번호...]
# 원고 파일의 POSTS 목록을 읽어 blog/thumbs/wN.jpg(표지) + wN_1~3.jpg(카드)를 만든다.
import sys, runpy
from PIL import Image, ImageDraw, ImageFont
B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
f = lambda p, s: ImageFont.truetype(p, s, index=1)
PINK, HL, INK, PAPER, SUB, LINE = "#FF3D6E", "#FFE45C", "#1B1A33", "#F5F4FA", "#6E6A86", "#E2E0EE"
W = 1080

def fit(d, text, font_path, size, maxw, minsize=40):
    while size > minsize and d.textlength(text, font=f(font_path, size)) > maxw:
        size -= 4
    return f(font_path, size)

def wrap(d, text, font, maxw):
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=font) > maxw and cur:
            sp = cur.rfind(" ")
            if sp > 0:
                lines.append(cur[:sp]); cur = cur[sp + 1:] + ch
            else:
                lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    return lines

def tile(d, x, y, s=120):
    # 기운 핑크 타일 로고 대신 단순 둥근 타일
    d.rounded_rectangle((x, y, x + s, y + s), radius=28, fill=PINK)
    d.text((x + s / 2, y + s / 2), "뚜둥", font=f(B, int(s * 0.32)), fill="#fff", anchor="mm")

def footer(d):
    d.text((80, W - 90), "뚜둥 · 요즘 말 뜻", font=f(R, 30), fill=SUB)
    d.text((W - 80, W - 90), "tenpm.lab", font=f(R, 30), fill=SUB, anchor="ra")

def cover(post, out):
    im = Image.new("RGB", (W, W), PAPER); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 18), fill=PINK)
    lab = post.get("lab") or f"요즘 말 뜻 #{post['n']}"
    lf = f(R, 38); lw = d.textlength(lab, font=lf)
    d.rounded_rectangle((80, 110, 80 + lw + 56, 180), radius=35, fill=INK)
    d.text((108, 118), lab, font=lf, fill="#fff")
    tile(d, W - 200, 90)
    word = post["word"]
    wf = fit(d, word, B, 190, W - 160, 80)
    nl = len(wrap(d, word, wf, W - 160))
    blockh = nl * (wf.size + 40) + 150 + 180
    y = max(250, int(250 + (W - 140 - 250 - blockh) / 2))
    for ln in wrap(d, word, wf, W - 160):
        bb = d.textbbox((80, y), ln, font=wf)
        d.rectangle((bb[0] - 6, bb[1] + (bb[3] - bb[1]) * 0.55, bb[2] + 6, bb[3] + 10), fill=HL)
        d.text((80, y), ln, font=wf, fill=INK); y = bb[3] + 30
    d.text((80, y + 10), "뜻", font=f(B, 110), fill=PINK)
    sub = post["title"].split(",", 1)[-1].strip()
    sf = f(R, 40)
    yy = y + 170
    for ln in wrap(d, sub, sf, W - 160)[:3]:
        d.text((80, yy), ln, font=sf, fill=SUB); yy += 58
    footer(d)
    im.save(out, quality=92)

def card(kicker, title, rows, out):
    im = Image.new("RGB", (W, W), PAPER); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 18), fill=PINK)
    d.text((80, 90), kicker, font=f(R, 38), fill=PINK)
    tf = fit(d, title, B, 68, W - 160, 44)
    d.text((80, 145), title, font=tf, fill=INK)
    n = len(rows)
    top, bottom = 300, W - 140
    gap = 30
    h = min(230, (bottom - top - gap * (n - 1)) // n)
    y = top
    for big, small in rows:
        d.rounded_rectangle((80, y, W - 80, y + h), radius=30, fill="#ffffff", outline=LINE, width=3)
        d.rounded_rectangle((80, y, 98, y + h), radius=9, fill=PINK)
        bf = fit(d, big, B, 54 if n <= 3 else 44, W - 260, 32)
        sf = f(R, 36 if n <= 3 else 30)
        sl = wrap(d, small, sf, W - 260)[:2 if n <= 3 else 1]
        th = bf.size + 18 + len(sl) * (sf.size + 10)
        ty = y + (h - th) / 2 - 6
        d.text((130, ty), big, font=bf, fill=INK)
        yy = ty + bf.size + 18
        for ln in sl:
            d.text((130, yy), ln, font=sf, fill=SUB); yy += sf.size + 10
        y += h + gap
    footer(d)
    im.save(out, quality=92)

if __name__ == "__main__":
    posts = runpy.run_path(sys.argv[1])["POSTS"]
    only = {int(x) for x in sys.argv[2:]}
    for p in posts:
        if only and p["n"] not in only: continue
        n = p["n"]
        cover(p, f"blog/thumbs/w{n}.jpg")
        for i, (k, t, rows) in enumerate(p["cards"], 1):
            card(k, t, rows, f"blog/thumbs/w{n}_{i}.jpg")
        print("ok", n)
