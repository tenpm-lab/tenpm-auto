"""사진 없는 요리의 영상 장면을 모아 photo-check 브랜치에 올림(12/27 사장님 "없는 거 바로 먼저 못 채워주나").
Claude 가 눈으로 보고 photos.json 에 직접 넣는다. 제미나이·Cloudflare 한도를 안 씀."""
import io, json, subprocess
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
import collect as c
import pick_photo as p

COLS, ROWS, CELL = 6, 6, 200
SKIP = 6
done = json.loads(p.OUT.read_text(encoding="utf-8"))
ai = set(json.loads((p.OUT.parent / "ai.json").read_text(encoding="utf-8")))
used = {v.split("/")[0] for v in done.values() if v}


def cands(d):
    flat = d["menu"].replace(" ", "")
    rs = sorted(d["recipes"], key=lambda r: (flat not in r["title"].replace(" ", ""), -r["views"]))
        urls = [f"{r['id']}/{k}" for k in ("mqdefault", "mq3", "mq2", "mq1") for r in rs[:14]]
    out = []
    for u in urls:
        pic = p.square(f"https://i.ytimg.com/vi/{u}.jpg")
        if pic:
            title = next(r["title"] for r in rs if r["id"] == u.split("/")[0])
            out.append((u, pic, title))
        if len(out) == SKIP + COLS:
            break
    return d["menu"], out[SKIP:]   # 앞의 SKIP 장은 먼저 본 것


dishes = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(c.DATA.glob("*.json"))]
dishes = [d for d in dishes if d["recipes"] and not done.get(d["menu"]) and d["menu"] not in ai]
dishes.sort(key=lambda d: -max(r["views"] for r in d["recipes"]))
with ThreadPoolExecutor(8) as ex:
    rows = list(ex.map(cands, dishes))
index, files = [], []
for s in range(0, len(rows), ROWS):
    im = Image.new("RGB", (COLS * CELL + 60, ROWS * CELL), "white")
    dr = ImageDraw.Draw(im)
    for y, (name, found) in enumerate(rows[s:s + ROWS]):
        dr.text((10, y * CELL + 90), str(s + y), fill="black", font_size=24)
        for x, (u, pic, title) in enumerate(found):
            im.paste(Image.open(io.BytesIO(pic)).resize((CELL - 4, CELL - 4)), (60 + x * CELL, y * CELL))
        index.append({"n": s + y, "m": name, "c": [[u, t] for u, _, t in found]})
    f = f"/tmp/s{s // ROWS:02d}.jpg"
    im.save(f, quality=85)
    files.append(f)
open("/tmp/index.json", "w", encoding="utf-8").write(json.dumps(index, ensure_ascii=False))
files.append("/tmp/index.json")
tree = "".join(f"100644 blob {subprocess.check_output(['git', 'hash-object', '-w', f], text=True).strip()}\t{f[5:]}\n" for f in files)
t = subprocess.run(["git", "mktree"], input=tree, capture_output=True, text=True, check=True).stdout.strip()
commit = subprocess.check_output(["git", "commit-tree", t, "-m", "sheets"], text=True).strip()
subprocess.run(["git", "push", "-qf", "origin", commit + ":refs/heads/photo-check"], check=True)
print(len(rows), "요리", len(files) - 1, "장")
