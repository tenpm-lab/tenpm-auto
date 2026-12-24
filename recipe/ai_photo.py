"""끼니픽: 영상 사진이 없는 요리의 대표 사진을 AI로 만든다 (12/24, Cloudflare Workers AI flux-1-schnell, 일회성).

recipe/ai_prompts.json {"요리": "영어 생김새 설명"} 을 그려 photo-check 브랜치에 올린다.
눈으로 검수해 통과한 것만 docs/kkinipick/ai/ 와 ai.json 에 넣는다. 다시 그릴 요리만 설명을 남기면 된다.
"""
import base64
import io
import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

URL = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/black-forest-labs/flux-1-schnell"
STYLE = ("Realistic appetizing food photograph. {d}. 45 degree angle, close-up, the dish fills the frame, "
         "wooden table, soft window light, no text, no hands, no people.")
OUT = Path("/tmp/ai")


def draw(prompt):
    req = urllib.request.Request(
        URL.format(os.environ["CF_ACCOUNT_ID"].strip()),
        data=json.dumps({"prompt": prompt, "steps": 6}).encode(),
        headers={"Authorization": "Bearer " + os.environ["CF_AI_TOKEN"].strip(), "Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return base64.b64decode(json.loads(r.read())["result"]["image"])


def main():
    todo = json.loads((Path(__file__).parent / "ai_prompts.json").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    fails = 0
    for dish, desc in todo.items():
        try:
            im = Image.open(io.BytesIO(draw(STYLE.format(d=desc)))).convert("RGB").resize((400, 400))
        except urllib.error.HTTPError as e:
            print("실패", dish, e.code, e.read()[:300].decode("utf-8", "replace"), flush=True)
            fails += 1
            if fails > 4:
                break
            continue
        except Exception as e:
            print("실패", dish, type(e).__name__, flush=True)
            continue
        im.save(OUT / f"{dish}.jpg", quality=82)
    n = len(list(OUT.glob("*.jpg")))
    print(f"그림 {n}장")
    if not n:
        raise SystemExit(1)
    subprocess.run('export GIT_INDEX_FILE=/tmp/ai.index; git --work-tree=/tmp/ai add -A && '
                   'git push -qf origin $(git commit-tree $(git write-tree) -m ai):refs/heads/photo-check', shell=True, check=True)


if __name__ == "__main__":
    main()
