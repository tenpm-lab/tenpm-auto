"""끼니픽: 영상 사진이 없는 요리의 대표 사진을 AI로 자동 채우기 (12/25 사장님 "자동으로 채워주면 좋을거 같은데").

인기 요리부터 8개씩: 생김새 설명(제미나이, 한 번에) → 그림(Cloudflare flux-1-schnell, 무료 하루 약 170장)
→ 검사(제미나이, 한 번에) → 통과한 것만 docs/kkinipick/ai/ 와 ai.json. 떨어진 건 다음 날 새 설명으로, 3번까지.
검사를 못 하면(제미나이 한도) 올리지 않고 멈춘다. 영상에서 사진을 찾은 요리는 화면이 영상 사진을 먼저 쓴다.
"""
import base64
import io
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

from PIL import Image

import collect as c
import pick_photo as p

URL = "https://api.cloudflare.com/client/v4/accounts/{}/ai/run/@cf/black-forest-labs/flux-1-schnell"
STYLE = ("Realistic appetizing food photograph. {d}. 45 degree angle, close-up, the dish fills the frame, "
         "wooden table, soft window light, no text, no hands, no people.")
DOCS = p.OUT.parent
AIDIR, AILIST = DOCS / "ai", DOCS / "ai.json"
PROMPTS, TRIES = c.ROOT / "ai_prompts.json", c.ROOT / "ai_tries.json"
DESCRIBE = """You write image-generation descriptions of Korean-menu dishes. For each dish below, one English sentence on how the FINISHED dish looks:
shape of the main ingredient (e.g. thick udon noodles vs thin somyeon), colors, broth or no broth, vessel, toppings.
Name what makes it different from similar dishes. Do not mention text, hands or people.
Dishes (name: main ingredients):
{items}
Answer only as JSON, keys exactly the Korean names: {{"요리":"sentence"}}"""
CHECK = """각 사진 앞에 번호와 요리 이름이 있다. 그 요리의 메뉴 사진으로 써도 되는지 한국 사람 눈으로 엄격하게 검사해.
false 인 경우: 다른 음식처럼 보임(면 굵기·종류, 주재료, 국물 유무, 생선·게 모양이 틀림), 주재료가 안 보임, 덜 익은 날것처럼 보임, 모양이 기괴함, 글자·로고가 있음.
조금이라도 애매하면 false. JSON으로만 답해: {{"ok":[true,false]}} (사진 순서대로, 개수 똑같이)"""


class Quota(Exception):
    pass


def load(path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")


def ask(models, parts, valid):
    """되는 모델에게 묻기. 한도가 찼거나 못 쓰는 모델은 빼고 다음. 다 안 되면 None."""
    bad = 0
    while models:
        try:
            out = p.gem(models[0], parts)
            if valid(out):
                return out
            raise ValueError("답 모양이 다름")
        except Exception as e:
            code = getattr(e, "code", type(e).__name__)
            print("  제미나이", models[0], code, flush=True)
            bad += 1
            if code in (429, 404, 400, 403) or bad >= 3:
                models.pop(0)
                bad = 0
            else:
                time.sleep(20)
    return None


def draw(prompt):
    req = urllib.request.Request(
        URL.format(os.environ["CF_ACCOUNT_ID"].strip()),
        data=json.dumps({"prompt": prompt, "steps": 4}).encode(),
        headers={"Authorization": "Bearer " + os.environ["CF_AI_TOKEN"].strip(), "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = base64.b64decode(json.loads(r.read())["result"]["image"])
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("  Cloudflare 429:", e.read()[:300].decode("utf-8", "replace"), flush=True)
            raise Quota()
        raise
    b = io.BytesIO()
    Image.open(io.BytesIO(raw)).convert("RGB").resize((400, 400)).save(b, "JPEG", quality=82)
    return b.getvalue()


def save():
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    paths = " ".join(f'"{x}"' for x in (AIDIR, AILIST, PROMPTS, TRIES) if x.exists())
    subprocess.run(f'git config user.name recipe-bot; git config user.email recipe-bot@users.noreply.github.com; git add {paths}; '
                   'git diff --cached --quiet || { git commit -qm "끼니픽 AI 사진 채우는 중" && git pull -q --rebase origin main && git push -q; }', shell=True)


def main():
    video = load(p.OUT, {})
    have = set(load(AILIST, []))
    prompts, tries = load(PROMPTS, {}), load(TRIES, {})
    dishes = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(c.DATA.glob("*.json"))]
    dishes = [d for d in dishes if d["recipes"]]   # 영상이 다 지워져 빈 요리는 건너뜀(12/27)
    todo = sorted((d for d in dishes if not video.get(d["menu"]) and d["menu"] not in have and tries.get(d["menu"], 0) < 3),
                  key=lambda d: (tries.get(d["menu"], 0), -max(r["views"] for r in d["recipes"])))
    print(f"채울 요리 {len(todo)}개", flush=True)
    models = [m for m in c._alts() if "flash" in m]
    models = models[2:] + models[:2]
    AIDIR.mkdir(exist_ok=True)
    if todo and ask(models, [{"text": '{"ok":true} 이 JSON 그대로 답해'}], lambda o: o.get("ok") is True) is None:
        print("검사할 제미나이 한도가 없음 → 그림 한도를 아끼고 다음 실행에 (12/27)")
        return
    added, full = 0, False
    for start in range(0, len(todo), 8):
        batch = todo[start:start + 8]
        need = [d for d in batch if d["menu"] not in prompts]
        if need:
            items = "\n".join(f'{d["menu"]}: ' + ", ".join(dict.fromkeys(str(i.get("n", "") if isinstance(i, dict) else i) for r in d["recipes"][:3] for i in r["ing"] if not (isinstance(i, dict) and i.get("b"))))[:200] for d in need)
            got = ask(models, [{"text": DESCRIBE.format(items=items)}], lambda o: any(d["menu"] in o for d in need))
            if got is None:
                break
            prompts.update({d["menu"]: got[d["menu"]] for d in need if isinstance(got.get(d["menu"]), str)})
        made = []
        for d in batch:
            name = d["menu"]
            if name not in prompts:
                continue
            try:
                made.append((name, draw(STYLE.format(d=prompts[name]))))
            except Quota:
                print("그리기 하루 한도 다 씀 → 내일 이어서")
                full = True
                break
            except urllib.error.HTTPError as e:   # 설명이 걸러진 경우 등
                print("  실패", name, e.code)
                tries[name] = tries.get(name, 0) + 1
                prompts.pop(name, None)
            except Exception as e:
                print("  실패", name, type(e).__name__)
        if made:
            parts = [{"text": CHECK}]
            for i, (name, pic) in enumerate(made):
                parts += [{"text": f"번호 {i}: {name}"}, p.jpg(pic)]
            got = ask(models, parts, lambda o: isinstance(o.get("ok"), list) and len(o["ok"]) == len(made))
            if got is None:
                print("검사를 못 함 → 올리지 않고 멈춤")
                break
            for (name, pic), ok in zip(made, got["ok"]):
                prompts.pop(name, None)
                if ok is True:
                    (AIDIR / f"{name}.jpg").write_bytes(pic)
                    have.add(name)
                    tries.pop(name, None)
                    added += 1
                else:
                    tries[name] = tries.get(name, 0) + 1
        dump(PROMPTS, prompts)
        dump(TRIES, tries)
        AILIST.write_text(json.dumps(sorted(have), ensure_ascii=False), encoding="utf-8")
        save()
        if full or not models:
            break
        time.sleep(4)
    dump(PROMPTS, prompts)
    dump(TRIES, tries)
    save()
    print(f"이번에 {added}개 올림 · AI 사진 전체 {len(have)}개")


if __name__ == "__main__":
    main()
