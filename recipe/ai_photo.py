"""끼니픽: 맞는 영상 사진이 없는 요리의 대표 사진을 AI로 만든다 (12/24, Cloudflare Workers AI flux-1-schnell).

지금은 시험용: 인기 요리 10개만 만들어 photo-check 브랜치에 모음 사진으로 올린다. 사이트에는 아직 안 쓴다.
"""
import base64
import io
import json
import os
import urllib.error
import urllib.request

from PIL import Image

import collect as c
import pick_photo as p

URL = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/black-forest-labs/flux-1-schnell"
ASK = """Korean dish '{dish}'. Main ingredients: {ing}.
Describe in one English sentence how the finished dish looks in its bowl or plate (colors, shapes, toppings, vessel).
Answer only as JSON: {{"d":"..."}}"""
STYLE = "Realistic food photograph of {d} Korean home cooking, 45 degree angle, dish fills the frame, soft window light, no text, no hands, no people."


def describe(models, d):
    """제미나이에게 요리 생김새를 영어 한 문장으로. 한도가 찬 모델은 빼고 다음 모델, 다 차면 None."""
    ing = ", ".join(dict.fromkeys(str(i) for r in d["recipes"][:3] for i in r["ing"]))[:300]
    while models:
        try:
            return p.gem(models[0], [{"text": ASK.format(dish=d["menu"], ing=ing)}])["d"]
        except Exception as e:
            print("  제미나이", models.pop(0), getattr(e, "code", type(e).__name__), flush=True)
    return None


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
    models = [m for m in c._alts() if "flash" in m]
    for d in empty[:limit]:
        desc = describe(models, d)
        if not desc:
            print("실패: 제미나이 모델이 모두 한도")
            break
        try:
            im = Image.open(io.BytesIO(draw(STYLE.format(d=desc)))).convert("RGB").resize((180, 180))
        except urllib.error.HTTPError as e:
            print("실패 Cloudflare", d["menu"], e.code, e.read()[:300].decode("utf-8", "replace"))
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
