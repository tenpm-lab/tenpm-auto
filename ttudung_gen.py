"""뚜둥 계정(@ttudung.official) 글을 사이트 데이터로 저절로 만든다. Claude 사용량 0.
12/11 사장님과 만듦. post.yml 이 15분마다 부르고, posts/ttudung/ON 파일 있을 때만 돈다.

- 아침 실검 요약: docs/trend/live.json 오늘 실검(day) 최고 순위순 3~5개 + 왜 떴는지 한 줄
- 저녁 요즘 말 퀴즈: docs/trend/words.json 날짜로 정한 단어 1개, 보기 4개, 정답은 이어 쓰기/넘김 장
- 쓰레드 글: posts/ttudung/queue/*.txt  (ACCOUNT=ttudung 으로 post_queue.py 가 올림)
- 인스타 글: posts/ttudung/ig/*.json + images/ttudung/*.jpg (ig_post.py 가 올림)
AI 티 줄이기 (12/11 사장님 "최대한 ai 같지 않은 느낌으로"): 첫 줄·끝맺음 틀 여러 개를 날짜로 돌려 씀,
항목 수 3~5개, 올리는 분도 날마다 다름(+post_queue due_time 0~40분).
  python ttudung_gen.py --need   → 지금 만들 게 있으면 yes (글꼴 설치 여부 판단용)
"""
import json
import os
import random
import re
import sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(HERE, "posts", "ttudung")
QUEUE = os.path.join(BASE, "queue")
DONE = os.path.join(BASE, "done")
IGQ = os.path.join(BASE, "ig")
IMG = os.path.join(HERE, "images", "ttudung")
LOG = os.path.join(BASE, "posted_log.txt")
TREND = os.path.join(HERE, "docs", "trend")
SITE = "ttudung.com"
NUM = "①②③④"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
PINK, INK, PAPER, YEL, GRAY = "#FF3D6E", "#1B1A33", "#F5F4FA", "#FFE45C", "#6B6880"

# 말투 틀 (날짜로 돌려 씀)
BRIEF_HEAD = [
    "{md} 아침 실검 정리",
    "자고 일어났더니 실검에 이게 떴음 ({md})",
    "{md} 출근길 실검 {n}개",
    "밤사이 실검 뭐 떴냐면 ({md})",
    "오늘 아침 실검 {n}줄 요약",
]
BRIEF_TAIL = ["왜 떴는지 더 자세히는 {site}", "다른 실검도 {site} 에 있어", "자세한 건 {site}", ""]
QUIZ_HEAD = [
    "'{w}' 무슨 뜻인지 알아?",
    "요즘 말 퀴즈\n'{w}' 뜻은?",
    "'{w}' 이거 바로 알면 인정",
    "오늘의 요즘 말: '{w}'\n뜻 맞혀 봐",
]
QUIZ_TAIL = ["요즘 말 600개 뜻 👉 {link}", "다른 말도 궁금하면 {link}", "{link}"]


def pick(lst, day, salt):
    return lst[(day * 31 + salt) % len(lst)]


def daynum(now):
    return (now.date() - datetime(2026, 1, 1).date()).days


def exists(name):
    for d in (QUEUE, DONE):
        if os.path.exists(os.path.join(d, name)):
            return True
    if os.path.exists(LOG):
        with open(LOG, encoding="utf-8") as f:
            return name in f.read()
    return False


def norm(s):
    return re.sub(r"\s|\(주\)|[()（）]", "", s or "")


def clip(s, n):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# ---------- 데이터 ----------
def brief_rows(now):
    with open(os.path.join(TREND, "live.json"), encoding="utf-8") as f:
        d = json.load(f)
    if d.get("date") != now.strftime("%Y-%m-%d"):
        return []
    why = d.get("why", {})
    rows, seen = [], set()
    for it in sorted(d.get("day", []), key=lambda x: (x.get("best", 99), x.get("first", ""))):
        kw = it.get("kw", "")
        w = why.get(kw, {})
        if w.get("by") != "AI" and w.get("ai", 0) >= 1:  # 사이트에서 빼는 것과 같은 기준
            continue
        line = (w.get("why") or "").strip()
        title = (w.get("name") or w.get("topic") or kw).strip()
        if not line or norm(title) in seen:
            continue
        seen.add(norm(title))
        rows.append((title, line))
    return rows


def quiz_word(now):
    with open(os.path.join(TREND, "words.json"), encoding="utf-8") as f:
        items = [w for w in json.load(f)["items"] if len(w.get("trap", [])) == 3 and w.get("one")]
    day = daynum(now)
    order = sorted(range(len(items)), key=lambda i: random.Random(i * 104729 + 7).random())
    w = items[order[day % len(items)]]  # 순서는 고정, 날마다 다음 단어
    opts = [w["one"]] + list(w["trap"])
    random.Random(day * 7919).shuffle(opts)
    return w, opts, opts.index(w["one"])


# ---------- 카드 그림 (인스타용 1080x1350) ----------
def _fonts():
    from PIL import ImageFont
    return (lambda s: ImageFont.truetype(FONT, s, index=1)), (lambda s: ImageFont.truetype(FONT_R, s, index=1))


def wrap(draw, text, font, width, lines=2):
    out, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) > width:
            out.append(cur)
            cur = ch.lstrip()
            if len(out) == lines:
                out[-1] = out[-1][:-1].rstrip() + "…"
                return out
        else:
            cur += ch
    out.append(cur)
    return out


def canvas():
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1080, 1350), PAPER)
    return im, ImageDraw.Draw(im)


def logo(im, x, y, size=96):
    from PIL import Image, ImageDraw
    big, _ = _fonts()
    t = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=size // 5, fill=PINK)
    f = big(int(size * 0.34))
    d.text(((size - d.textlength("뚜둥", font=f)) / 2, size * 0.24), "뚜둥", font=f, fill="white")
    t = t.rotate(-6, expand=True, resample=3)
    im.paste(t, (x, y), t)


def center(d, y, text, font, fill):
    d.text(((1080 - d.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)


def card_brief(path, md, rows):
    big, reg = _fonts()
    im, d = canvas()
    logo(im, 72, 64)
    d.text((196, 72), f"{md} 아침 실검", font=big(44), fill=INK)
    d.text((196, 132), "밤사이부터 오전 8시까지", font=reg(30), fill=GRAY)
    y, gap = 260, (1060 - 260) // len(rows)
    for i, (t, l) in enumerate(rows, 1):
        d.ellipse((72, y, 136, y + 64), fill=PINK if i <= 3 else INK)
        center_x = 104 - d.textlength(str(i), font=big(36)) / 2
        d.text((center_x, y + 6), str(i), font=big(36), fill="white")
        d.text((164, y - 2), wrap(d, t, big(46), 840, 1)[0], font=big(46), fill=INK)
        for k, ln in enumerate(wrap(d, l, reg(32), 840, 2 if gap >= 190 else 1)):
            d.text((164, y + 66 + k * 44), ln, font=reg(32), fill=GRAY)
        y += gap
    d.rounded_rectangle((72, 1110, 1008, 1214), radius=28, fill=YEL)
    center(d, 1136, "왜 떴는지 한 줄씩, 30분마다 새로", big(36), INK)
    center(d, 1262, SITE, big(34), INK)
    im.save(path, quality=92)


def card_quiz(path_q, path_a, w, opts, ans):
    big, reg = _fonts()
    name = f"'{w['name']}'"
    im, d = canvas()
    size = 120
    while d.textlength(name, font=big(size)) > 936 and size > 60:
        size -= 6
    # 문제 장
    logo(im, 72, 64)
    d.text((196, 88), "요즘 말 퀴즈", font=big(44), fill=INK)
    center(d, 260, name, big(size), INK)
    center(d, 290 + size + 20, "무슨 뜻일까?", reg(44), GRAY)
    y = 600
    for i, o in enumerate(opts):
        d.rounded_rectangle((72, y, 1008, y + 120), radius=28, fill="white", outline=INK, width=4)
        d.text((108, y + 28), NUM[i], font=big(48), fill=PINK)
        d.text((180, y + 32), wrap(d, o, big(40), 790, 1)[0], font=big(40), fill=INK)
        y += 146
    center(d, 1200, "정답은 옆으로 넘겨서 →", reg(34), GRAY)
    im.save(path_q, quality=92)
    # 정답 장
    im, d = canvas()
    logo(im, 72, 64)
    d.text((196, 88), "정답", font=big(44), fill=INK)
    center(d, 240, name, big(size), INK)
    y = 290 + size + 30
    lines = wrap(d, f"{NUM[ans]} {w['one']}", big(46), 860, 2)
    d.rounded_rectangle((72, y, 1008, y + 160), radius=32, fill=YEL)
    for k, ln in enumerate(lines):
        d.text((108, y + (50 if len(lines) == 1 else 22) + k * 60), ln, font=big(46), fill=INK)
    y += 220
    if w.get("org"):
        d.text((72, y), "어디서 나온 말이냐면", font=big(34), fill=PINK)
        for k, ln in enumerate(wrap(d, w["org"], reg(38), 936, 4)):
            d.text((72, y + 60 + k * 56), ln, font=reg(38), fill=INK)
    d.rounded_rectangle((72, 1110, 1008, 1214), radius=28, fill=INK)
    center(d, 1136, "요즘 말 600개 뜻 · 퀴즈", big(36), "white")
    center(d, 1262, SITE, big(34), INK)
    im.save(path_a, quality=92)


# ---------- 글 만들기 ----------
def write(name, text):
    os.makedirs(QUEUE, exist_ok=True)
    with open(os.path.join(QUEUE, name), "w", encoding="utf-8") as f:
        f.write(text.strip() + "\n")
    print("뚜둥 쓰레드 글 만듦:", name)


def write_ig(stem, due, images, caption):
    os.makedirs(IGQ, exist_ok=True)
    with open(os.path.join(IGQ, stem + ".json"), "w", encoding="utf-8") as f:
        json.dump({"due": due, "images": images, "caption": caption}, f, ensure_ascii=False, indent=1)
    print("뚜둥 인스타 글 만듦:", stem)


def ig_done(stem):
    return any(os.path.exists(os.path.join(p, stem + ".json")) for p in (IGQ, os.path.join(IGQ, "done")))


def brief_win(now):
    return 8 <= now.hour < 11


def quiz_win(now):
    return now.hour < 21


def stems(now):
    day = daynum(now)
    d = now.strftime("%Y%m%d")
    return (d + "_brief", f"{d}-08{15 + day % 4 * 10}_brief.txt",
            d + "_quiz", f"{d}-{['1950', '2010', '2025', '2040'][day % 4]}_quiz.txt")


def need(now):
    bs, bn, qs, qn = stems(now)
    return (brief_win(now) and not (exists(bn) and ig_done(bs))) or (quiz_win(now) and not (exists(qn) and ig_done(qs)))


def brief(now, draw=True):
    day = daynum(now)
    stem, name, _, _ = stems(now)
    if not brief_win(now) or (exists(name) and ig_done(stem)):
        return
    rows = brief_rows(now)
    if len(rows) < 3:
        return
    rows = rows[: 3 + day % 3]  # 3~5개
    md = f"{now.month}월 {now.day}일"
    head = pick(BRIEF_HEAD, day, 1).format(md=md, n=len(rows))
    tail = pick(BRIEF_TAIL, day, 2).format(site=SITE)
    body = [head, ""]
    for i, (t, l) in enumerate(rows, 1):
        body += [f"{i}. {clip(t, 20)}", f"→ {clip(l, 50)}", ""]
    text = "\n".join(body + [tail]).strip()
    if not exists(name) and len(text) <= 480:
        write(name, "주제: 실시간검색어\n" + text)
    if draw and not ig_done(stem):
        os.makedirs(IMG, exist_ok=True)
        img = stem + ".jpg"
        card_brief(os.path.join(IMG, img), md, rows)
        cap = [head, ""] + [f"{i}. {t} — {clip(l, 60)}" for i, (t, l) in enumerate(rows, 1)]
        cap += ["", "왜 떴는지 자세히는 프로필 링크", "", "#실검 #실시간검색어 #오늘의이슈 #뉴스요약"]
        hh = name.split("-")[1][:4]
        write_ig(stem, now.strftime("%Y-%m-%d ") + hh[:2] + ":" + hh[2:], [img], "\n".join(cap))


def quiz(now, draw=True):
    day = daynum(now)
    _, _, stem, name = stems(now)
    if not quiz_win(now) or (exists(name) and ig_done(stem)):
        return
    w, opts, ans = quiz_word(now)
    link = f"{SITE}/w/{w['ref']}.html" if w.get("ref") else SITE
    head = pick(QUIZ_HEAD, day, 3).format(w=w["name"])
    q = [head, ""] + [f"{NUM[i]} {o}" for i, o in enumerate(opts)]
    a = [f"정답 {NUM[ans]} {w['one']}"]
    if w.get("org"):
        a.append(clip(w["org"], 80))
    a += ["", pick(QUIZ_TAIL, day, 4).format(link=link)]
    if not exists(name):
        write(name, "주제: 신조어\n" + "\n".join(q) + "\n---\n" + "\n".join(a))
    if draw and not ig_done(stem):
        os.makedirs(IMG, exist_ok=True)
        qa = [stem + "_1.jpg", stem + "_2.jpg"]
        card_quiz(os.path.join(IMG, qa[0]), os.path.join(IMG, qa[1]), w, opts, ans)
        cap = [head.replace("\n", " "), "정답은 옆으로 넘겨서 확인 👉", "",
               "요즘 말 600개 뜻은 프로필 링크", "", "#신조어 #신조어퀴즈 #요즘말 #MZ용어"]
        hh = name.split("-")[1][:4]
        write_ig(stem, now.strftime("%Y-%m-%d ") + hh[:2] + ":" + hh[2:], qa, "\n".join(cap))


if __name__ == "__main__":
    now = datetime.now(KST)
    if "--need" in sys.argv:
        print("yes" if need(now) else "no")
        sys.exit(0)
    draw = os.path.exists(FONT)
    if not draw:
        print("글꼴 없음 → 인스타 그림은 건너뜀")
    for fn in (brief, quiz):
        try:
            fn(now, draw)
        except Exception as e:
            print(fn.__name__, "건너뜀:", e)
