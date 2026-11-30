"""부계정 영상 카운트다운 글용: 상품 사진 여러 장 → 세로 영상 (11/30 실험 A형)
잘 되는 살림 계정들이 영상 + 번호 + 마지막 반전 형식을 써서 시험해봄.

  python tools/deal_slideshow.py 결과.mp4 "윗줄 문구" 사진1.jpg 사진2.jpg 사진3.jpg
  (사진 경로는 images/ 기준, 결과도 images/ 기준)
"""
import glob
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1350
SEC = 2.6


def font(size):
    f = (sorted(glob.glob("/usr/share/fonts/**/NotoSansCJK*Bl*.tt*", recursive=True)) +
         sorted(glob.glob("/usr/share/fonts/**/NotoSansCJK*Bold*.tt*", recursive=True)))[0]
    return ImageFont.truetype(f, size, index=1 if f.endswith("ttc") else 0)


def frame(src, hook, n, total, out):
    im = Image.open(src).convert("RGB")
    side = max(im.size)
    sq = Image.new("RGB", (side, side), "white")
    sq.paste(im, ((side - im.size[0]) // 2, (side - im.size[1]) // 2))
    sq = sq.resize((1000, 1000))
    bg = Image.new("RGB", (W, H), (250, 246, 238))
    bg.paste(sq, (40, 300))
    d = ImageDraw.Draw(bg)
    f = font(64)
    lines = hook.split("|")
    y = 60
    for l in lines[:2]:
        w = d.textlength(l, font=f)
        d.text(((W - w) / 2, y), l, font=f, fill=(30, 30, 30))
        y += 90
    # 번호 동그라미
    label = str(n)
    d.ellipse((60, 330, 220, 490), fill=(255, 90, 60))
    fb = font(96)
    w = d.textlength(label, font=fb)
    d.text((140 - w / 2, 345), label, font=fb, fill="white")
    bg.save(out, quality=92)


def main(out, hook, *imgs):
    tmp = tempfile.mkdtemp()
    parts = []
    for i, p in enumerate(imgs, 1):
        fr = os.path.join(tmp, f"f{i}.jpg")
        frame(os.path.join(HERE, "images", p), hook, i, len(imgs), fr)
        clip = os.path.join(tmp, f"c{i}.mp4")
        vf = (f"scale={int(W*1.2)}:{int(H*1.2)},zoompan=z='min(zoom+0.0008,1.06)':d={int(SEC*30)}"
              f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,format=yuv420p")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", fr, "-vf", vf, "-t", str(SEC),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", clip], check=True)
        parts.append(clip)
    lst = os.path.join(tmp, "l.txt")
    open(lst, "w").write("".join(f"file '{c}'\n" for c in parts))
    dst = os.path.join(HERE, "images", out)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-c:v", "copy", "-c:a", "aac", "-b:a", "64k",
                    "-shortest", "-movflags", "+faststart", dst], check=True)
    print("만듦", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
