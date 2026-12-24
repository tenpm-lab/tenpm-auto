"""끼니픽: 맞는 영상 사진이 없는 요리의 대표 사진을 AI로 만든다 (12/24, Cloudflare Workers AI flux-1-schnell).

지금은 시험용: 인기 요리 10개만 만들어 photo-check 브랜치에 모음 사진으로 올린다. 사이트에는 아직 안 쓴다.
"""
import base64
import io
import json
import os
import urllib.request

from PIL import Image

import collect as c
import pick_photo as p

URL = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/black-forest-labs/flux-1-schnell"
ASK = """Korean dish '{dish}'. Main ingredients: {ing}.
Describe in one English sentence how the finished dish looks in its bowl or plate (colors, shapes, toppings, vessel).
Answer only as JSON: {{"d":"..."}}"""
STYLE = "Realistic food photograph of {d} Korean home cooking, 45 degree angle, dish fills the frame, soft window light, no text, no hands, no people."


def describe(mdl, d):
    ing = ", ".join(dict.fromkeys(str(i) for r in d["recipes"][:3] for i in r["ing"]))[:300]
    return p.gem(mdl, [{"text": ASK.format(dish=d["menu"], ing=ing)}])["d"]


def draw(prompt):
    req = urllib.request.Request(
        URL.format(os.environ["CF_ACCOUNT_ID"].strip()),
        data=json.dumps({"prompt": prompt, "steps": 4}).encode(),
        headers={"Authorization": "Bearer " + os.environ["CF_AI_TOKEN"].strip(), "Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return base64.b64decode(json.loads(r.read())["result"]["image"])


def main(limit=10):
    done = json.loads(p.OUT.read_text(encoding="utf-8"))
    dishes = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(c.DATA.glob("*.json"))]
    empty = sorted((d for d in dishes if done.get(d["menu"]) == ""), key=lambda d: -max(r["views"] for r in d["recipes"]))
    mdl = [m for m in c._alts() if "flash" in m][-1]
    for d in empty[:limit]:
        try:
            im = Image.open(io.BytesIO(draw(STYLE.format(d=describe(mdl, d))))).convert("RGB").resize((180, 180))
        except Exception as e:
            print("실패", d["menu"], type(e).__name__, getattr(e, "code", ""))
            continue
        b = io.BytesIO()
        im.save(b, "JPEG", quality=90)
        p.SHOTS.append((d["menu"], b.getvalue()))
    p.sheet()
    print(f"시험 {len(p.SHOTS)}장")
    if not p.SHOTS:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
