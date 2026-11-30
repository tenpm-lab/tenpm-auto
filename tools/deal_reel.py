"""부계정 릴스형 영상 (11/30 v2) — 잘 되는 살림 계정 오마주, 사람 손 없이 자동으로 만듦
구성: 표지(큰 훅 2줄) → 상품 카드 N장(번호·한줄 설명·가격) → 마지막 질문 카드. 장면 사이 밀어내기 전환.

  python tools/deal_reel.py spec.json
  spec = {"out": "deal/x.mp4", "hook": ["윗줄", "아랫줄"], "chip": "3가지",
          "items": [{"img": "deal/a.jpg", "line": "자석으로 착 붙음", "price": "13,900원"}, ...],  # price 는 없으면 생략
          "ask": ["너라면 몇 번?", "댓글로 👇"]}
가격은 쿠팡 API로 받은 실제 가격만 넣는다 (지어내기 금지).
"""
import glob
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1350
ACCENT = (255, 92, 53)
INK = (24, 24, 28)


def font(size, black=True):
    pat = "NotoSansCJK*Bl*.tt*" if black else "NotoSansCJK*Bold*.tt*"
    f = sorted(glob.glob(f"/usr/share/fonts/**/{pat}", recursive=True))[0]
    return ImageFont.truetype(f, size, index=1 if f.endswith("ttc") else 0)


def centered(d, y, text, f, fill):
    text = "".join(ch for ch in text if ord(ch) < 0x2600).strip()  # 이모지는 폰트에 없어서 뺌
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill)


def square(path):
    im = Image.open(os.path.join(HERE, "images", path)).convert("RGB")
    side = max(im.size)
    sq = Image.new("RGB", (side, side), "white")
    sq.paste(im, ((side - im.size[0]) // 2, (side - im.size[1]) // 2))
    return sq


def blur_bg(sq):
    bg = sq.resize((H, H)).crop(((H - W) // 2, 0, (H - W) // 2 + W, H)).filter(ImageFilter.GaussianBlur(40))
    return Image.blend(bg, Image.new("RGB", (W, H), (20, 20, 24)), 0.45)


def rounded(im, r):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.size[0], im.size[1]), r, fill=255)
    return m


def cover(spec, first):
    bg = blur_bg(square(first))
    d = ImageDraw.Draw(bg)
    chip = spec.get("chip", "")
    if chip:
        f = font(54)
        w = d.textlength(chip, font=f)
        d.rounded_rectangle(((W - w) / 2 - 36, 380, (W + w) / 2 + 36, 470), 45, fill=ACCENT)
        centered(d, 386, chip, f, "white")
    f = font(112)
    for i, l in enumerate(spec["hook"][:2]):
        centered(d, 540 + i * 150, l, f, "white")
    return bg


def card(spec, it, n, total):
    sq = square(it["img"])
    bg = blur_bg(sq)
    size = 860
    prod = sq.resize((size, size))
    sh = Image.new("RGBA", (size + 60, size + 60), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((30, 40, size + 30, size + 50), 48, fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    x, y = (W - size) // 2, 150
    bg.paste(sh, (x - 30, y - 30), sh)
    bg.paste(prod, (x, y), rounded(prod, 48))
    d = ImageDraw.Draw(bg)
    # 번호
    d.ellipse((x - 30, y - 40, x + 130, y + 120), fill=ACCENT)
    fb = font(100)
    w = d.textlength(str(n), font=fb)
    d.text((x + 50 - w / 2, y - 38), str(n), font=fb, fill="white")
    # 아래 설명 바
    d.rounded_rectangle((60, 1060, W - 60, 1290), 40, fill="white")
    fl = font(64)
    centered(d, 1085, it["line"], fl, INK)
    if it.get("price"):
        fp = font(58)
        centered(d, 1180, it["price"], fp, ACCENT)
    else:
        fs = font(40, black=False)
        centered(d, 1195, f"{n} / {total}", fs, (140, 140, 140))
    return bg


def ask(spec, last):
    bg = blur_bg(square(last))
    d = ImageDraw.Draw(bg)
    f = font(110)
    for i, l in enumerate(spec["ask"][:2]):
        centered(d, 520 + i * 150, l, f, "white")
    return bg


def clip(img, out, sec, zoom=True):
    z = "min(zoom+0.0007,1.05)" if zoom else "1"
    vf = (f"scale={int(W*1.1)}:{int(H*1.1)},zoompan=z='{z}':d={int(sec*30)}:x='iw/2-(iw/zoom/2)'"
          f":y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,format=yuv420p")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", img, "-vf", vf, "-t", str(sec),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out], check=True)


def main(spec_path):
    spec = json.load(open(spec_path, encoding="utf-8"))
    tmp = tempfile.mkdtemp()
    frames = [(cover(spec, spec["items"][0]["img"]), 1.6)]
    for i, it in enumerate(spec["items"], 1):
        frames.append((card(spec, it, i, len(spec["items"])), 2.4))
    frames.append((ask(spec, spec["items"][-1]["img"]), 1.8))
    clips = []
    for i, (im, sec) in enumerate(frames):
        p = os.path.join(tmp, f"{i}.jpg")
        im.save(p, quality=93)
        c = os.path.join(tmp, f"{i}.mp4")
        clip(p, c, sec)
        clips.append((c, sec))
    # 밀어내기 전환으로 이어 붙이기
    T = 0.35
    args, flt, last, off = [], [], "[0:v]", 0.0
    for c, _ in clips:
        args += ["-i", c]
    for i in range(1, len(clips)):
        off += clips[i - 1][1] - T
        lab = f"[v{i}]"
        flt.append(f"{last}[{i}:v]xfade=transition=slideleft:duration={T}:offset={off:.2f}{lab}")
        last = lab
    dst = os.path.join(HERE, "images", spec["out"])
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-filter_complex", ";".join(flt), "-map", last, "-map", f"{len(clips)}:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "64k",
                    "-shortest", "-movflags", "+faststart", dst], check=True)
    print("만듦", spec["out"])


if __name__ == "__main__":
    main(sys.argv[1])
