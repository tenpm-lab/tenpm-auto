# -*- coding: utf-8 -*-
"""
tenpm.lab 쓰레드 예약 게시 프로그램 (2차 버전, GitHub Actions용)

폴더 구조
  posts/queue/   올릴 글 파일을 넣는 곳
  posts/done/    다 올린 글이 자동으로 옮겨지는 곳
  images/        사진을 넣는 곳

글 파일 이름 = 올릴 날짜와 시간 (한국 시간)
  20261111-2200_장패드.txt   -> 2026년 11월 11일 밤 10시에 올라감

글 파일 내용
  - --- 로 나누면 그 아래 글은 이어 쓰기로 올라감
  - 각 글 맨 위에 "주제: 데스크테리어" 를 쓰면 쓰레드 주제 태그가 붙음
  - 각 글 맨 첫 줄에 "사진: a.jpg, b.jpg" 를 쓰면 images 폴더의 사진이 같이 올라감
    (영상 .mp4/.mov 도 같은 줄에 섞어 쓸 수 있음)
    (사진 1장 = 사진 글, 2장 이상 = 여러 장 넘겨보기 글, 최대 20장)

사용법
  GitHub에서는 15분마다 자동 실행됨. 시간이 된 글만 올라감
  노트북에서 확인용:  python post_queue.py 미리보기
"""

import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://graph.threads.net/v1.0"
KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
# ACCOUNT=deal 이면 쿠팡 전용 계정(posts/deal/...)으로 동작
ACC = os.environ.get("ACCOUNT", "").strip()
WHO = {"deal": "쿠팡 계정", "ttudung": "뚜둥 계정"}.get(ACC, ACC) if ACC else "tenpm.lab"
PBASE = os.path.join(HERE, "posts", ACC) if ACC else os.path.join(HERE, "posts")
QUEUE = os.path.join(PBASE, "queue")
DONE = os.path.join(PBASE, "done")
IMAGES = os.path.join(HERE, "images")
LOG = os.path.join(PBASE, "posted_log.txt")


# ---------- 설정 ----------
HUB_URL = "https://tenpm-lab.github.io/tenpm-auto/"
def read_token():
    token = os.environ.get("THREADS_TOKEN", "").strip()
    if token:
        return token
    env_path = os.path.join(HERE, ".env")
    if os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("THREADS_TOKEN="):
                    return line.split("=", 1)[1].strip()
    sys.exit("토큰이 없어요. GitHub 비밀값(THREADS_TOKEN)이나 .env 파일을 확인해주세요.")


def image_base_url():
    repo = os.environ.get("GITHUB_REPOSITORY", "")  # 예: tenpm-lab/tenpm-auto
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    if not repo:
        repo = os.environ.get("TENPM_REPO", "")
    if not repo:
        return None
    return f"https://raw.githubusercontent.com/{repo}/{branch}/images/"


# ---------- API ----------
def call(method, path, params):
    url = API + path
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"쓰레드 API 오류 ({e.code}): {body}")


def wait_ready(token, container_id):
    """사진은 쓰레드가 가져가서 처리할 시간이 필요하다. 준비될 때까지 기다린다."""
    for _ in range(60):  # 최대 약 5분 (영상은 오래 걸림)
        res = call("GET", f"/{container_id}", {"fields": "status,error_message", "access_token": token})
        status = res.get("status")
        if status not in ("FINISHED", "PUBLISHED"):
            print(f"   · 준비 중 {container_id}: {status} {res.get('error_message', '')}")
        if status in (None, "FINISHED", "PUBLISHED"):
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"쓰레드가 글을 준비하지 못했어요: {res.get('error_message', status)}")
        time.sleep(5)
    raise RuntimeError("쓰레드가 글을 준비하는 데 너무 오래 걸려요. 사진 주소를 확인해주세요.")


VIDEO_EXT = (".mp4", ".mov")


def media_params(name, base):
    """사진이면 IMAGE, 영상(.mp4/.mov)이면 VIDEO"""
    url = base + urllib.parse.quote(name)
    if name.lower().endswith(VIDEO_EXT):
        return {"media_type": "VIDEO", "video_url": url}
    return {"media_type": "IMAGE", "image_url": url}


def already_posted(token, text):
    """최근 내 글 5개 중 첫 줄이 같은 글이 있으면 그 id (중복 게시 방지)"""
    try:
        res = call("GET", "/me/threads", {"fields": "id,text,timestamp", "limit": "5", "access_token": token})
    except RuntimeError:
        return None
    first = text.strip().splitlines()[0].strip() if text.strip() else ""
    for t in res.get("data", []):
        if first and (t.get("text") or "").strip().startswith(first):
            return t["id"]
    return None


def publish(token, user_id, text, photos, reply_to, base, topic=""):
    params = {"access_token": token, "text": text}
    if topic:
        params["topic_tag"] = topic
    if reply_to:
        params["reply_to_id"] = reply_to

    if not photos:
        params["media_type"] = "TEXT"
    elif len(photos) == 1:
        params.update(media_params(photos[0], base))
    else:
        children = []
        for name in photos:
            item_params = {"access_token": token, "is_carousel_item": "true"}
            item_params.update(media_params(name, base))
            item = call("POST", f"/{user_id}/threads", item_params)
            wait_ready(token, item["id"])
            print(f"   · 사진 준비됨: {name} -> {item['id']}")
            children.append(item["id"])
        params["media_type"] = "CAROUSEL"
        params["children"] = ",".join(children)

    try:
        container = call("POST", f"/{user_id}/threads", params)
    except RuntimeError as e:
        if "topic_tag" not in params:
            raise
        # 주제 태그 때문에 거절되면 태그 없이 한 번 더 시도 (글은 꼭 올라가게)
        print(f"   ⚠️ 주제 태그 없이 다시 올림: {e}")
        params.pop("topic_tag")
        container = call("POST", f"/{user_id}/threads", params)
    for attempt in range(3):
        try:
            time.sleep(5 if photos else 0)  # 쓰레드가 사진 묶음을 인식할 시간
            wait_ready(token, container["id"])
            result = call("POST", f"/{user_id}/threads_publish",
                          {"creation_id": container["id"], "access_token": token})
            return result["id"]
        except RuntimeError as e:
            # 'does not exist'(4279009): 오류가 나도 실제로는 올라가 있는 경우가 있음 (11/19 중복 게시)
            # → 다시 올리기 전에 내 최근 글에 같은 글이 있는지 먼저 확인
            if "4279009" not in str(e):
                raise
            time.sleep(15)
            found = already_posted(token, text)
            if found:
                print(f"   ⚠️ 오류가 났지만 이미 올라가 있음 → 그 글로 처리 ({found})")
                return found
            if attempt == 2:
                raise
            print(f"   ⚠️ 쓰레드 준비 덜 됨, 다시 시도 ({attempt + 1}/3)")
            if len(photos) > 1:
                container = call("POST", f"/{user_id}/threads", params)


def notify(title, message, link=""):
    """폰 알림 (ntfy 앱). GitHub 비밀값 NTFY_TOPIC 이 있을 때만 보냄"""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        return
    headers = {"Title": title.encode("utf-8"), "Tags": "clock"}
    if link:
        headers["Click"] = link
    try:
        req = urllib.request.Request("https://ntfy.sh/" + topic, data=message.encode("utf-8"),
                                     headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=20) as res:
            status = res.status
        _notify_log(f"{title}\t보냄({status})")
    except Exception as e:
        print(f"   (알림 실패: {e})")
        _notify_log(f"{title}\t실패: {str(e)[:150]}")


def _notify_log(line):
    """알림이 실제로 나갔는지 기록 (주소·비밀값은 안 적음)"""
    try:
        with open(os.path.join(HERE, "posts", "notify_log.txt"), "a", encoding="utf-8") as f:
            f.write(f"{datetime.now(KST):%Y-%m-%d %H:%M}\t{line}\n")
    except Exception:
        pass


# ---------- 글 파일 ----------
def due_time(filename):
    """20261111-2200_장패드.txt -> 2026-11-11 22:00 (한국 시간)"""
    try:
        stamp = filename.split("_", 1)[0]
        t = datetime.strptime(stamp, "%Y%m%d-%H%M").replace(tzinfo=KST)
        if ACC:  # 부계정: 매번 같은 분에 올라가면 봇 같아서 글마다 0~40분 늦게 (파일 이름으로 정해져서 매번 같음, 11/30~)
            import zlib
            t += timedelta(minutes=zlib.crc32(os.path.basename(filename).encode()) % 41)
        return t
    except ValueError:
        return None


REPLY_TO = {}  # "답글: 글ID" 가 있으면 이미 올라간 그 글 아래 이어 쓰기로 올림 (11/27~)


VOTE_DIR = os.path.join(PBASE, "vote")


def vote_target(path):
    """첫 줄이 '투표: 이름' 인 파일 → 이긴 쪽 글(posts/vote/이름_A.txt 또는 _B.txt)을 대신 올림 (11/30~)"""
    try:
        first = open(path, encoding="utf-8").readline().strip()
    except OSError:
        return path
    if not first.startswith("투표:"):
        return path
    key = first.split(":", 1)[1].strip()
    win = VOTES.get(key, ("A", 0, 0))[0]
    return os.path.join(VOTE_DIR, f"{key}_{win}.txt")


VOTES = {}   # 이름 -> (이긴 쪽, A 표, B 표)


def count_votes(token, me_name, key):
    """_이름 글에 달린 댓글에서 A/B 를 셈 (한 사람 한 표, 내 댓글 제외). 같으면 A."""
    if key in VOTES:
        return VOTES[key]
    ids = []
    if os.path.exists(LOG):
        for l in open(LOG, encoding="utf-8"):
            c = l.rstrip("\n").split("\t")
            if len(c) >= 3 and f"_{key}" in c[1]:
                ids = c[2].split(",")
    votes = {}
    for pid in ids[:1]:
        try:
            conv = call("GET", f"/{pid}/conversation", {"fields": "text,username", "limit": 100, "access_token": token}).get("data", [])
        except RuntimeError:
            conv = []
        for c in conv:
            who, t = c.get("username"), (c.get("text") or "").upper()
            if not who or who == me_name or who in votes:
                continue
            a, b = bool(re.search(r"(^|[^A-Z])A([^A-Z]|$)", t)), bool(re.search(r"(^|[^A-Z])B([^A-Z]|$)", t))
            if a != b:
                votes[who] = "A" if a else "B"
    na, nb = list(votes.values()).count("A"), list(votes.values()).count("B")
    VOTES[key] = ("A" if na >= nb else "B", na, nb)
    return VOTES[key]


def parse_file(path):
    path = vote_target(path)
    with open(path, encoding="utf-8") as f:
        raw = f.read().replace("\r\n", "\n")
    parts = []
    for chunk in raw.split("\n---\n"):
        chunk = chunk.strip()
        if not chunk:
            continue
        photos, topic = [], ""
        lines = chunk.split("\n")
        # 맨 위 "사진:" / "주제:" 줄은 글 내용이 아니라 설정 (순서 상관없음)
        while lines and lines[0].strip().replace(" :", ":").startswith(("사진:", "주제:", "답글:")):
            key, value = lines.pop(0).split(":", 1)
            if key.strip() == "답글":
                REPLY_TO[path] = value.strip()
                continue
            if key.strip() == "사진":
                photos = [n.strip() for n in value.split(",") if n.strip()]
            else:
                topic = value.strip().replace(".", "").replace("&", "")[:50]
        chunk = "\n".join(lines).strip()
        parts.append({"text": chunk, "photos": photos, "topic": topic})
    # 10시 상품 글: 마지막 댓글에 '써본 것 모음' 페이지 링크를 자동으로 붙임 (11/17~)
    name = os.path.basename(path)
    if not ACC and parts and ("-2200_" in name or "_bf_" in name) and HUB_URL not in raw:
        last = parts[-1]
        add = "\n\n써본 거 전부 모아둔 곳 👉 " + HUB_URL
        if "coupang.com" in last["text"] and len(last["text"]) + len(add) <= 500:
            last["text"] += add
    # 광고 표시는 링크 댓글 맨 앞 [광고] + 맨 끝 수수료 문장 하나 (11/29 Ssuii: "본문에 광고 넣는 사람이 없어" — 다른 쿠파스 계정들처럼)
    DISC = "이 포스팅은 쿠팡 파트너스 활동의 일환으로"
    if len(parts) > 1 and any("link.coupang.com" in p["text"] for p in parts[1:]):
        t0 = "\n".join(l for l in parts[0]["text"].split("\n") if DISC not in l)
        t0 = re.sub(r"\s*[\(\[]광고[\)\]]", "", t0)
        parts[0]["text"] = re.sub(r"\n{3,}", "\n\n", t0).strip()
        seen_disc = False
        for p in reversed(parts[1:]):
            keep = []
            for l in reversed(p["text"].split("\n")):
                if DISC in l:
                    if seen_disc:
                        continue
                    seen_disc = True
                keep.append(l)
            p["text"] = re.sub(r"\n{3,}", "\n\n", "\n".join(reversed(keep))).strip()
        first_link = next(p for p in parts[1:] if "link.coupang.com" in p["text"])
        if not first_link["text"].startswith("[광고]"):
            first_link["text"] = "[광고] " + first_link["text"]
        return parts
    # 쿠팡 링크 글: 본문 끝에 '링크는 이어쓰기에' 안내 (11/21 클릭 0 → 링크가 있는 줄 모르는 문제)
    if len(parts) > 1 and "(광고)" in parts[0]["text"] and "👇" not in parts[0]["text"] \
            and any("link.coupang.com" in p["text"] for p in parts[1:]):
        add = "\n\n👇 링크는 이어쓰기(댓글)에 있음"
        if len(parts[0]["text"]) + len(add) <= 500:
            parts[0]["text"] += add
    return parts


def check_parts(name, parts):
    problems = []
    if not parts:
        problems.append("글이 비어 있음")
    for i, p in enumerate(parts, 1):
        if "{쿠팡링크}" in p["text"]:
            problems.append(f"{i}번째 글에 쿠팡 링크가 아직 안 들어감")
        if len(p["text"]) > 500:
            problems.append(f"{i}번째 글이 {len(p['text'])}자 (500자까지)")
        links = set(re.findall(r"https?://\S+", p["text"]))
        if len(links) > 5:
            problems.append(f"{i}번째 글에 링크가 {len(links)}개 (쓰레드는 한 글에 5개까지, --- 로 나눠줘)")
        if len(p["photos"]) > 20:
            problems.append(f"{i}번째 글의 사진이 {len(p['photos'])}장 (20장까지)")
        for photo in p["photos"]:
            if not os.path.exists(os.path.join(IMAGES, photo)):
                problems.append(f"images 폴더에 '{photo}' 사진이 없음")
    return problems


def queue_files():
    if not os.path.isdir(QUEUE):
        return []
    return sorted(f for f in os.listdir(QUEUE) if f.endswith(".txt"))


MISSION_START = (2026, 12, 1)


def live_numbers():
    out = {}
    try:
        f = os.path.join(HERE, "stats", "followers.csv")
        last = [l for l in open(f, encoding="utf-8").read().splitlines() if l.strip()][-1]
        out["팔로워"] = last.split(",")[-1].strip()
        # {남은} → 1,000명까지 남은 수 (12/6~ 미션 글 첫 줄용)
        out["남은"] = f"{max(0, 1000 - int(out['팔로워'])):,}"
    except Exception:
        pass
    import datetime as _d
    today = (_d.datetime.utcnow() + _d.timedelta(hours=9)).date()
    out["미션일차"] = str((today - _d.date(*MISSION_START)).days + 1)
    return out


def post_link(token, key):
    """올린 기록에서 파일 이름에 _key 가 들어간 글을 찾아 쓰레드 주소를 돌려줌"""
    if not os.path.exists(LOG):
        return ""
    with open(LOG, encoding="utf-8") as f:
        rows = [l.rstrip("\n").split("\t") for l in f if l.count("\t") >= 2]
    for row in reversed(rows):
        if f"_{key}" in row[1]:
            try:
                first = row[2].split(",")[0]
                return call("GET", f"/{first}", {"fields": "permalink", "access_token": token}).get("permalink", "")
            except RuntimeError:
                return ""
    return ""


# ---------- 명령 ----------
def preview():
    now = datetime.now(KST)
    files = queue_files()
    if not files:
        print("posts/queue 폴더에 올릴 글이 없어요.")
        return
    for name in files:
        when = due_time(name)
        parts = parse_file(os.path.join(QUEUE, name))
        state = "시간 됨 (다음 실행 때 올라감)" if when and when <= now else "대기"
        print(f"■ {name}  |  {when.strftime('%m/%d %H:%M') if when else '파일 이름 오류'}  |  {state}")
        for problem in check_parts(name, parts):
            print(f"   ⚠️ {problem}")
        for i, p in enumerate(parts, 1):
            label = "본문" if i == 1 else "이어 쓰기"
            pics = f" + 사진 {len(p['photos'])}장" if p["photos"] else ""
            pics += f" · 주제 {p['topic']}" if p["topic"] else ""
            first_line = p["text"].split("\n")[0][:40]
            print(f"   {i}. {label}{pics}: {first_line}")
        print()


def notify_once(key, title, message, hours=3):
    """같은 문제 알림은 몇 시간에 한 번만 (15분마다 도니까 폭탄 방지, 11/30~)"""
    path = os.path.join(PBASE, "alert_state.json")
    try:
        state = json.load(open(path, encoding="utf-8"))
    except Exception:
        state = {}
    now = datetime.now(KST)
    last = state.get(key)
    if last and now - datetime.fromisoformat(last) < timedelta(hours=hours):
        print(f"   (같은 알림 {hours}시간 안에 이미 보냄: {key})")
        return
    notify(title, message)
    state[key] = now.isoformat(timespec="minutes")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=0)


def run():
    now = datetime.now(KST)
    due = [f for f in queue_files() if (due_time(f) or now + timedelta(days=999)) <= now]
    if True:
        # 3시간 넘게 밀린 글은 한꺼번에 올리지 않는다 (토큰 고장·계정 연결 전 쌓인 글 방지, 날짜는 다시 잡음)
        stale = [f for f in due if now - due_time(f) > timedelta(hours=3)]
        if stale:
            names = ", ".join(os.path.basename(f) for f in stale)
            print("밀린 글은 건너뜀:", names)
            notify_once("stale", f"⚠️ {WHO} 못 올라간 글 있음", f"{names}\n3시간 넘게 밀려서 멈춰둠\nAI 대화창에 '글 안 올라갔어'라고 보내줘", hours=12)
        due = [f for f in due if f not in stale]
    if not due:
        print(f"{now:%m/%d %H:%M} 올릴 시간이 된 글이 없어요.")
        return

    try:
        token = read_token()
        me = call("GET", "/me", {"fields": "id,username", "access_token": token})
    except Exception as e:
        print(f"✗ 쓰레드 연결 실패: {e}")
        why = "비밀번호를 바꿔서 열쇠(토큰)가 무효가 됨" if "password" in str(e) or "190" in str(e) else "열쇠(토큰)가 고장났거나 쓰레드 연결 오류"
        notify_once("token", f"🚨 {WHO} 글이 안 올라가요", f"{why}\n못 올린 글: {', '.join(due)}\nAI 대화창에 '글 안 올라가'라고 보내줘")
        sys.exit(1)
    base = image_base_url()
    os.makedirs(DONE, exist_ok=True)
    failed = False

    posted = set()
    if os.path.exists(LOG):
        with open(LOG, encoding="utf-8") as f:
            posted = {l.split("\t")[1] for l in f if l.count("\t") >= 2}

    for name in due:
        path = os.path.join(QUEUE, name)
        if name in posted:  # 이미 올린 글이면 다시 안 올림 (중복 방지)
            print(f"↷ {name} 이미 올라감 → 건너뜀")
            shutil.move(path, os.path.join(DONE, name))
            continue
        # 투표 글: 첫 줄 '투표: 이름' 이거나 본문에 {투표:이름}·{승자:이름} 이 있으면 댓글 A/B 를 먼저 셈 (11/30~)
        rawtext = open(path, encoding="utf-8").read()
        for key in set(re.findall(r"\{(?:투표|승자):([^}]+)\}", rawtext) + re.findall(r"^투표:\s*(\S+)", rawtext)):
            count_votes(token, me.get("username"), key)
        parts = parse_file(path)
        problems = check_parts(name, parts)
        for p in parts:
            for key, (w, na, nb) in VOTES.items():
                p["text"] = p["text"].replace("{투표:" + key + "}", f"A {na}표 vs B {nb}표").replace("{승자:" + key + "}", w)
        # {팔로워} → 지금 팔로워 수, {미션일차} → 팔로워 1,000명 미션 며칠째 (12/1 = 1일째) (11/29~)
        live = live_numbers()
        for p in parts:
            for k, v in live.items():
                p["text"] = p["text"].replace("{" + k + "}", v)
        # {링크:이름} → 이미 올린 글(파일 이름에 _이름 포함)의 주소로 바꿔 넣음 (목차 글용, 11/27~)
        for p in parts:
            for key in re.findall(r"\{링크:([^}]+)\}", p["text"]):
                url = post_link(token, key)
                if url:
                    p["text"] = p["text"].replace("{링크:" + key + "}", url)
                else:
                    problems.append(f"'{key}' 글 주소를 못 찾음 (아직 안 올라감?)")
        if any(p["photos"] for p in parts) and not base:
            problems.append("사진 주소를 만들 수 없음 (GitHub에서 실행해야 함)")
        if problems:
            print(f"✗ {name} 건너뜀: " + " / ".join(problems))
            notify("⚠️ 쓰레드 게시 건너뜀", f"{name}\n{problems[0]}")
            failed = True
            continue
        # 12/13 두 번째 안전장치: 기록 저장(push)이 실패해 같은 파일이 큐에 남아도,
        # 올리기 직전에 내 최근 글 5개 첫 줄과 비교해서 이미 있으면 안 올리고 '올림'으로 처리 (12/11 blog14 반복 게시 사고)
        if not REPLY_TO.get(path):
            dup = already_posted(token, parts[0]["text"])
            if dup:
                print(f"↷ {name} 쓰레드에 같은 글이 이미 있음 → 안 올리고 완료로 옮김")
                shutil.move(path, os.path.join(DONE, name))
                with open(LOG, "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now(KST):%Y-%m-%d %H:%M}\t{name}\t{dup}\n")
                continue
        try:
            previous, ids = REPLY_TO.get(path), []
            for p in parts:
                previous = publish(token, me["id"], p["text"], p["photos"], previous, base, p["topic"])
                ids.append(previous)
                time.sleep(5)
            shutil.move(path, os.path.join(DONE, name))
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now(KST):%Y-%m-%d %H:%M}\t{name}\t{','.join(ids)}\n")
            print(f"✓ {name} 올림 ({len(ids)}개)")
            link = ""
            try:
                link = call("GET", f"/{ids[0]}", {"fields": "permalink", "access_token": token}).get("permalink", "")
            except RuntimeError:
                pass
            first_line = next((l for l in parts[0]["text"].split("\n") if l.strip() and not l.startswith("[")), "")
            notify("✅ 쓰레드에 올라감", f"{first_line[:40]}\n({len(ids)}개 · 눌러서 보기)", link)
        except RuntimeError as e:
            print(f"✗ {name} 실패: {e}")
            # 원인 기록 (토큰은 오류 문구에 안 들어감) + 일부만 올라간 경우 중복 게시 막기
            with open(os.path.join(HERE, "posts", "error_log.txt"), "a", encoding="utf-8") as f:
                f.write(f"{datetime.now(KST):%Y-%m-%d %H:%M}\t{name}\t올라간 부분={','.join(ids) or '없음'}\t{str(e)[:400]}\n")
            if ids:
                hold = os.path.join(HERE, "posts", "hold")
                os.makedirs(hold, exist_ok=True)
                shutil.move(path, os.path.join(hold, name))
            notify("⚠️ 쓰레드 게시 실패", f"{name}\nAI 대화창에 '안 올라왔어'라고 보내줘")
            failed = True

    if failed:
        sys.exit(1)  # GitHub에서 실패 알림 메일이 오도록


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("미리보기", "preview"):
        preview()
    elif len(sys.argv) > 1 and sys.argv[1] in ("알림테스트", "notify-test"):
        notify("🔔 텐피엠 알림 테스트", "이게 보이면 알림 설정 완료!\n앞으로 글이 올라갈 때마다 이렇게 와요", "https://www.threads.com/@tenpm.lab")
        print("알림 보냄" if os.environ.get("NTFY_TOPIC") else "NTFY_TOPIC 없음")
    else:
        try:
            run()
        except SystemExit:
            raise
        except Exception as e:  # 예상 못 한 고장도 폰으로 알림 (11/30~)
            notify_once("crash", f"🚨 {WHO} 자동 게시 고장", f"{type(e).__name__}: {str(e)[:120]}\nAI 대화창에 '글 안 올라가'라고 보내줘")
            raise
