"""가로로 긴 사진을 4:5 세로 판에 얹기 (12/1~). 쓰레드는 사진 여러 장이면 옆을 잘라버려서.
  python tools/pad45.py images/office_3.jpg  → images/office_3_45.jpg"""
import sys
from PIL import Image, ImageFilter
for p in sys.argv[1:]:
    im = Image.open(p).convert("RGB")
    W = im.width; H = int(W * 5 / 4)
    bg = im.resize((H * im.width // im.height, H)).filter(ImageFilter.GaussianBlur(30))
    bg = bg.crop(((bg.width - W) // 2, 0, (bg.width - W) // 2 + W, H))
    bg.paste(im, (0, (H - im.height) // 2))
    out = p.rsplit(".", 1)[0] + "_45.jpg"
    bg.save(out, quality=92); print(out)
