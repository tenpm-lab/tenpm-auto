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

from PIL import Image

import collect as c

OUT = c.ROOT.parent / "docs" / "kkinipick" / "photos.json"
PROMPT = """'{dish}' 대표 사진을 고른다. 사진마다 번호가 있다.
모두 맞아야 한다: ① 완성된 '{dish}' 음식이 화면을 크게 채운다 ② 글자·자막·로고가 전혀 없다 ③ 사람 얼굴·손이 주인공이 아니다 ④ 양옆이나 위아래에 흐리거나 검은 띠가 없다 ⑤ 화면이 여러 칸으로 나뉘지 않았다.
조리 중인 재료나 빈 그릇은 안 된다. 가장 먹음직스러운 것 하나의 번호를, 조건에 맞는 게 없으면 -1.
JSON으로만 답해: {{"n":0}}"""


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
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def ask(mdl, dish, pics):
    parts = [{"text": PROMPT.format(dish=dish)}]
    for i, p in enumerate(pics):
        parts += [{"text": f"번호 {i}"}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(p).decode()}}]
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={c.GEM}",
        data=json.dumps({"contents": [{"parts": parts}],
                         "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        j = json.loads(r.read())
    n = json.loads(re.search(r"\{.*\}", j["candidates"][0]["content"]["parts"][0]["text"], re.S).group(0))["n"]
    return n if isinstance(n, int) and 0 <= n < len(pics) else -1


def save():
    """로봇에서 돌 때는 중간중간 올려서 화면에 바로 반영(중간에 끊겨도 남게)."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    subprocess.run(f'git config user.name recipe-bot; git config user.email recipe-bot@users.noreply.github.com; git add "{OUT}"; '
                   'git diff --cached --quiet || { git commit -qm "끼니픽 요리 사진 고르는 중" && git pull -q --rebase origin main && git push -q; }', shell=True)


def main():
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    dishes = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(c.DATA.glob("*.json"))]
    dishes.sort(key=lambda d: -max(r["views"] for r in d["recipes"]))   # 화면 위에 뜨는 인기 요리부터
    used = {v.split("/")[0] for v in done.values() if v}
    models = [m for m in c._alts() if "flash" in m]
    models = models[2:] + models[:2]
    t0, n, errors = time.time(), 0, 0
    for d in dishes:
        dish = d["menu"]
        if dish in done:
            continue
        if not models or time.time() - t0 > 150 * 60:
            break
        flat = dish.replace(" ", "")
        rs = sorted(d["recipes"], key=lambda r: (flat not in r["title"].replace(" ", ""), -r["views"]))
        urls = [f"{r['id']}/{k}" for r in [r for r in rs if r["id"] not in used][:4] for k in ("mqdefault", "mq3", "mq2")]
        found = [(u, square(f"https://i.ytimg.com/vi/{u}.jpg")) for u in urls]
        found = [x for x in found if x[1]]
        if not found:
            continue
        pick = None
        while models and pick is None:
            try:
                pick = ask(models[0], dish, [x[1] for x in found])
            except urllib.error.HTTPError as e:
                print("  제미나이", models[0], e.code)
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
        done[dish] = found[pick][0] if pick >= 0 else ""
        if pick >= 0:
            used.add(done[dish].split("/")[0])
        n += 1
        OUT.write_text(json.dumps(done, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
        if n % 20 == 0:
            save()
        time.sleep(4)
    print(f"이번에 {n}개 골랐음 · 전체 {len(done)}/{len(dishes)} · 맞는 사진 없음 {sum(1 for v in done.values() if not v)}")


if __name__ == "__main__":
    main()
