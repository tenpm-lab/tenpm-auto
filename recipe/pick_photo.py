"""끼니픽 요리 대표 사진 고르기 (12/23 사장님 "글자 없이 요리만 딱 있는 사진", "쇼츠처럼 옆에 짤린 모습 말고").

요리마다 영상 몇 개의 썸네일과 장면 컷(mq1~3)을 화면에 보이는 그대로(가운데 정사각형) 잘라 제미나이에게 보여 주고 하나를 고른다.
결과는 docs/kkinipick/photos.json {"요리": "영상id/mq2"}. 맞는 게 없으면 "" (화면은 글자 칸).
이미지는 저장하지 않는다. 수집과 하루 한도를 덜 겹치게 수집이 쓰는 모델은 뒤로 미룬다.
"""
import base64
import io
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

import collect as c

OUT = c.ROOT.parent / "docs" / "kkinipick" / "photos.json"
WIDE = c.ROOT / "photo_wide.json"   # 영상을 넓게(12개까지) 본 요리. 사진 없던 요리는 한 번 더 본다(12/24 사장님 "여러 개 중에 하나는 쓸만한 게 있지 않을까")
PROMPT = """'{dish}' 대표 사진을 고른다. 사진마다 번호가 있다.
모두 맞아야 한다: ① 완성된 '{dish}' 음식이 화면을 크게 채운다 ② 글자·자막·로고가 전혀 없다 ③ 사람 얼굴·손이 주인공이 아니다 ④ 양옆이나 위아래에 흐리거나 검은 띠가 없다 ⑤ 화면이 여러 칸으로 나뉘지 않았다.
조리 중인 재료나 빈 그릇은 안 된다. 가장 먹음직스러운 것 하나의 번호를, 조건에 맞는 게 없으면 -1.
JSON으로만 답해: {{"n":0}}"""


def cut_off(im):
    """쇼츠처럼 양옆에 띠가 있거나 위아래가 검은 사진(정사각형으로 자른 뒤 기준). 코드로 거른다."""
    g = im.convert("L").resize((180, 180))
    px = g.load()
    edge = [sum(abs(px[x, y] - px[x - 1, y]) for y in range(180)) / 180 for x in range(1, 180)]
    mid = sorted(edge)[len(edge) // 2]
    peak = lambda a, b: max(edge[a - 1:b])
    bars = all(peak(a, b) > max(14, mid * 2.2) for a, b in ((38, 42), (139, 143)))
    black = any(max(sum(px[x, y] for x in range(180)) / 180 for y in ys) < 16 for ys in (range(0, 10), range(170, 180)))
    return bars or black


def square(url):
    """화면처럼 가운데 정사각형으로 자른 JPEG. 없는 사진이면 None."""
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            im = Image.open(io.BytesIO(r.read())).convert("RGB")
    except Exception:
        return None
    w, h = im.size
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2))
    if cut_off(im):
        return None
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


CHECK = """이 사진을 '{dish}' 대표 사진으로 쓸 수 있는지 꼼꼼히 검사해. 구석의 작은 글자·채널 로고·워터마크도 글자다.
JSON으로만 답해: {{"text":글자나 로고가 하나라도 있으면 true,"effect":동그라미·화살표·빛 효과·스티커 같은 합성이 있으면 true,"bars":양옆·위아래에 흐리거나 어두운 띠 또는 분할 화면이면 true,"food":완성된 음식이 크게 보이면 true}}"""


def gem(mdl, parts):
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={c.GEM}",
        data=json.dumps({"contents": [{"parts": parts}],
                         "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        j = json.loads(r.read())
    return json.loads(re.search(r"\{.*\}", j["candidates"][0]["content"]["parts"][0]["text"], re.S).group(0))


def jpg(p):
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(p).decode()}}


def passes(mdl, dish, pic):
    o = gem(mdl, [{"text": CHECK.format(dish=dish)}, jpg(pic)])
    return o.get("food") is True and not any(o.get(k) is not False for k in ("text", "effect", "bars"))


def ask(mdl, dish, pics):
    parts = [{"text": PROMPT.format(dish=dish)}]
    for i, p in enumerate(pics):
        parts += [{"text": f"번호 {i}"}, jpg(p)]
    n = gem(mdl, parts)["n"]
    return n if isinstance(n, int) and 0 <= n < len(pics) else -1


def choose(mdl, dish, found):
    """하나 고르고, 그 한 장만 다시 검사. 떨어지면 빼고 다시(최대 3번). (주소, 사진) 또는 ("", None)."""
    left = list(found)
    for _ in range(3):
        if not left:
            break
        n = ask(mdl, dish, [x[1] for x in left])
        if n < 0:
            break
        time.sleep(4)
        if passes(mdl, dish, left[n][1]):
            return left[n]
        left.pop(n)
        time.sleep(4)
    return "", None


SHOTS = []   # 눈으로 확인할 모음 사진용


def sheet():
    """고른 사진 모음을 photo-check 브랜치에 올린다(확인용 임시, 확인 뒤 지움)."""
    if not SHOTS:
        return
    im = Image.new("RGB", (8 * 180, -(-len(SHOTS) // 8) * 196), "white")
    d = ImageDraw.Draw(im)
    for i, (_, pic) in enumerate(SHOTS):
        x, y = i % 8 * 180, i // 8 * 196
        im.paste(Image.open(io.BytesIO(pic)), (x, y))
        d.text((x + 4, y + 182), str(i), fill="black")
    im.save("/tmp/sheet.jpg", quality=85)
    Path("/tmp/names.txt").write_text("\n".join(f"{i} {n}" for i, (n, _) in enumerate(SHOTS)), encoding="utf-8")
    subprocess.run('a=$(git hash-object -w /tmp/sheet.jpg); b=$(git hash-object -w /tmp/names.txt); '
                   't=$(printf "100644 blob $a\\tsheet.jpg\n100644 blob $b\\tnames.txt\n" | git mktree); '
                   'git push -qf origin $(git commit-tree $t -m check):refs/heads/photo-check', shell=True)


def save():
    """로봇에서 돌 때는 중간중간 올려서 화면에 바로 반영(중간에 끊겨도 남게)."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    subprocess.run(f'git config user.name recipe-bot; git config user.email recipe-bot@users.noreply.github.com; git add "{OUT}" "{WIDE}"; '
                   'git diff --cached --quiet || { git commit -qm "끼니픽 요리 사진 고르는 중" && git pull -q --rebase origin main && git push -q; }', shell=True)
    sheet()


def main():
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    dishes = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(c.DATA.glob("*.json"))]
    dishes = [d for d in dishes if d["recipes"]]   # 영상이 다 지워져 빈 요리는 건너뜀(12/27)
    names = {d["menu"] for d in dishes}
    sub = {n for n in names if any(p != n and n.replace(" ", "").endswith(p.replace(" ", "")) for p in names)}
    dishes.sort(key=lambda d: (d["menu"] in sub, -max(r["views"] for r in d["recipes"])))   # 묶음 대표·인기 요리부터   # 화면 위에 뜨는 인기 요리부터
    wide = set(json.loads(WIDE.read_text(encoding="utf-8"))) if WIDE.exists() else set()
    used = {v.split("/")[0] for v in done.values() if v}
    models = [m for m in c._alts() if "flash" in m]
    models = models[2:] + models[:2]
    t0, n, errors = time.time(), 0, 0
    for d in dishes:
        dish = d["menu"]
        if done.get(dish) or dish in wide:
            continue
        if not models or time.time() - t0 > 150 * 60:
            break
        flat = dish.replace(" ", "")
        rs = sorted(d["recipes"], key=lambda r: (flat not in r["title"].replace(" ", ""), -r["views"]))
        rs = [r for r in rs if r["id"] not in used]
        rs = rs[3:15] if dish in done else rs[:12]   # 다시 보는 요리는 앞에서 본 영상 3개를 건너뜀
        urls = [f"{r['id']}/{k}" for r in rs for k in ("mqdefault", "mq3", "mq2", "mq1")]
        found = [(u, square(f"https://i.ytimg.com/vi/{u}.jpg")) for u in urls]
        found = [x for x in found if x[1]][:24]   # 한 번 묻는 데 24장까지(요청 수는 그대로)
        if not found:
            continue
        pick = None
        while models and pick is None:
            try:
                pick = choose(models[0], dish, found)
            except urllib.error.HTTPError as e:
                print("  제미나이", models[0], e.code, flush=True)
                if e.code in (500, 503) and errors < 3:
                    errors += 1
                    time.sleep(20)
                    continue
                models.pop(0)   # 한도(429)거나 못 쓰는 모델 → 다음 모델
                errors = 0
            except Exception as e:
                print("  실패", type(e).__name__)
                break
        if pick is None:
            continue
        errors = 0
        done[dish] = pick[0]
        wide.add(dish)
        WIDE.write_text(json.dumps(sorted(wide), ensure_ascii=False), encoding="utf-8")
        if pick[0]:
            used.add(pick[0].split("/")[0])
            SHOTS.append((dish, pick[1]))
        n += 1
        OUT.write_text(json.dumps(done, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        if n % 10 == 0:
            save()
        time.sleep(4)
    save()
    print(f"이번에 {n}개 골랐음 · 전체 {len(done)}/{len(dishes)} · 맞는 사진 없음 {sum(1 for v in done.values() if not v)}")


if __name__ == "__main__":
    main()
