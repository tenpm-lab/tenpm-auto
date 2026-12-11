"""뚜둥 계정(@ttudung.official) 글을 사이트 데이터로 저절로 만든다. Claude 사용량 0.
12/11 사장님과 만듦. post.yml 이 15분마다 부르고, 만든 글은 ACCOUNT=ttudung 으로 post_queue.py 가 올림.

- 08:30 아침 실검 5줄: docs/trend/live.json 의 오늘 실검(day) 중 최고 순위순 5개 + 왜 떴는지 한 줄
- 20:00 요즘 말 퀴즈: docs/trend/words.json 에서 날짜로 정한 단어 1개, 보기 4개, 이어 쓰기에 정답
이미 만든 글(대기·완료·기록)이 있으면 다시 안 만듦.
"""
import json
import os
import random
import re
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "posts", "ttudung")
QUEUE = os.path.join(BASE, "queue")
DONE = os.path.join(BASE, "done")
LOG = os.path.join(BASE, "posted_log.txt")
TREND = os.path.join(HERE, "docs", "trend")
SITE = "ttudung.com"
NUM = "①②③④"


def exists(name):
    if os.path.exists(os.path.join(QUEUE, name)) or os.path.exists(os.path.join(DONE, name)):
        return True
    if os.path.exists(LOG):
        with open(LOG, encoding="utf-8") as f:
            return name in f.read()
    return False


def write(name, text):
    os.makedirs(QUEUE, exist_ok=True)
    with open(os.path.join(QUEUE, name), "w", encoding="utf-8") as f:
        f.write(text.strip() + "\n")
    print("뚜둥 글 만듦:", name)


def norm(s):
    return re.sub(r"[\s()（）]|\(주\)", "", s or "")


def clip(s, n):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def brief(now):
    name = now.strftime("%Y%m%d") + "-0830_brief.txt"
    if exists(name) or now.hour < 8 or now.hour >= 11:
        return
    with open(os.path.join(TREND, "live.json"), encoding="utf-8") as f:
        d = json.load(f)
    if d.get("date") != now.strftime("%Y-%m-%d"):
        return
    why = d.get("why", {})
    rows, seen = [], set()
    for it in sorted(d.get("day", []), key=lambda x: (x.get("best", 99), x.get("first", ""))):
        kw = it.get("kw", "")
        w = why.get(kw, {})
        if w.get("by") != "AI" and w.get("ai", 0) >= 1:  # 사이트에서 빼는 것과 같은 기준
            continue
        line = w.get("why", "").strip()
        title = (w.get("name") or w.get("topic") or kw).strip()
        if not line or norm(title) in seen:
            continue
        seen.add(norm(title))
        rows.append((title, line))
        if len(rows) == 5:
            break
    if len(rows) < 3:
        return
    md = f"{now.month}월 {now.day}일"
    body = [f"{md} 아침 실검 {len(rows)}줄 요약", "밤사이부터 오전 8시까지", ""]
    for i, (t, l) in enumerate(rows, 1):
        body += [f"{i}. {clip(t, 20)}", f"→ {clip(l, 50)}", ""]
    body.append(f"왜 떴는지 더 보기 👉 {SITE}")
    text = "\n".join(body)
    if len(text) > 480:
        return
    write(name, "주제: 실시간검색어\n" + text)


def quiz(now):
    name = now.strftime("%Y%m%d") + "-2000_quiz.txt"
    if exists(name) or now.hour >= 21:
        return
    with open(os.path.join(TREND, "words.json"), encoding="utf-8") as f:
        items = [w for w in json.load(f)["items"] if len(w.get("trap", [])) == 3 and w.get("one")]
    if not items:
        return
    day = (now.date() - datetime(2026, 1, 1).date()).days
    rnd = random.Random(day * 7919)
    order = list(range(len(items)))
    rnd.shuffle(order)
    w = items[order[day % len(items)]]
    opts = [w["one"]] + list(w["trap"])
    rnd.shuffle(opts)
    ans = opts.index(w["one"])
    q = ["요즘 말 퀴즈 🧐", f"'{w['name']}' 무슨 뜻일까?", ""]
    q += [f"{NUM[i]} {o}" for i, o in enumerate(opts)]
    a = [f"정답은 {NUM[ans]} {w['one']}"]
    if w.get("org"):
        a.append(clip(w["org"], 80))
    link = f"{SITE}/w/{w['ref']}.html" if w.get("ref") else SITE
    a += ["", f"요즘 말 600개 뜻 👉 {link}"]
    write(name, "주제: 신조어\n" + "\n".join(q) + "\n---\n" + "\n".join(a))


if __name__ == "__main__":
    now = datetime.now(KST)
    try:
        brief(now)
    except Exception as e:
        print("아침 요약 건너뜀:", e)
    try:
        quiz(now)
    except Exception as e:
        print("퀴즈 건너뜀:", e)
