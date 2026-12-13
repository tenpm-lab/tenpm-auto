"""뚜둥 인스타(@ttudung.official) 자동 게시. posts/ttudung/ig/*.json 중 시각 된 것을 올림.
토큰: Secrets INSTAGRAM_TOKEN_TTUDUNG (메타 앱 ttudung card, 통합 로그인 시스템 사용자 토큰, 만료 없음)
그림은 저장소 images/ttudung/ 에 먼저 push 된 뒤 raw.githubusercontent.com 주소로 넘김.
봇처럼 안 보이게 글마다 5~45분 늦게 (파일 이름으로 정해짐). 3시간 넘게 밀리면 건너뜀.
"""
import json, os, sys, time, zlib, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
IGQ = os.path.join(HERE, "posts", "ttudung", "ig")
DONE = os.path.join(IGQ, "done")
IG_ID = "17841444223934956"  # ttudung.official (공개 계정 번호)
API = "https://graph.facebook.com/v21.0"
RAW = "https://raw.githubusercontent.com/tenpm-lab/tenpm-auto/main/images/ttudung/"
TOKEN = os.environ.get("IG_TOKEN", "").strip()


def call(method, path, **p):
    p["access_token"] = TOKEN
    data = urllib.parse.urlencode(p).encode()
    url = API + path
    req = urllib.request.Request(url + ("?" + data.decode() if method == "GET" else ""),
                                 data=None if method == "GET" else data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(json.loads(e.read() or b"{}").get("error", {}).get("message", str(e)))


def ready(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def wait(cid):
    for _ in range(30):
        s = call("GET", "/" + cid, fields="status_code").get("status_code")
        if s == "FINISHED":
            return
        if s in ("ERROR", "EXPIRED"):
            raise RuntimeError("인스타가 그림을 못 받음: " + s)
        time.sleep(4)
    raise RuntimeError("인스타 준비가 너무 오래 걸림")


def already(caption):
    """최근 인스타 글 5개 중 첫 줄이 같은 게 있으면 그 id (12/13: 기록 저장 실패 때 반복 게시 막기)"""
    first = caption.strip().splitlines()[0].strip() if caption.strip() else ""
    try:
        for m in call("GET", f"/{IG_ID}/media", fields="id,caption", limit="5").get("data", []):
            if first and (m.get("caption") or "").strip().startswith(first):
                return m["id"]
    except RuntimeError:
        pass
    return None


def publish(images, caption):
    urls = [RAW + urllib.parse.quote(n) for n in images]
    if not all(ready(u) for u in urls):
        return None  # 그림이 아직 안 올라감 → 다음 차례
    if len(urls) == 1:
        cid = call("POST", f"/{IG_ID}/media", image_url=urls[0], caption=caption)["id"]
    else:
        kids = []
        for u in urls:
            k = call("POST", f"/{IG_ID}/media", image_url=u, is_carousel_item="true")["id"]
            wait(k)
            kids.append(k)
        cid = call("POST", f"/{IG_ID}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
    wait(cid)
    return call("POST", f"/{IG_ID}/media_publish", creation_id=cid)["id"]


def main():
    if not TOKEN:
        print("인스타 토큰 없음 - 건너뜀"); return
    now = datetime.now(KST)
    for fn in sorted(os.listdir(IGQ)) if os.path.isdir(IGQ) else []:
        if not fn.endswith(".json"):
            continue
        p = os.path.join(IGQ, fn)
        job = json.load(open(p, encoding="utf-8"))
        due = datetime.strptime(job["due"], "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        due += timedelta(minutes=5 + zlib.crc32(fn.encode()) % 41)
        if now < due:
            continue
        os.makedirs(DONE, exist_ok=True)
        if now - due > timedelta(hours=3):
            print("인스타 너무 밀려서 건너뜀:", fn)
            job["skipped"] = now.isoformat()
        else:
            try:
                mid = already(job["caption"]) or publish(job["images"], job["caption"])
            except RuntimeError as e:
                print("❌ 인스타 실패:", fn, e)
                job.setdefault("fails", 0)
                job["fails"] += 1
                if job["fails"] < 3:
                    json.dump(job, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                    continue
                job["error"] = str(e)
                mid = "x"
            if mid is None:
                print("그림 아직 준비 안 됨, 다음에:", fn)
                continue
            job["posted"], job["id"] = now.isoformat(), mid
            print("✅ 인스타 올림:", fn)
        json.dump(job, open(os.path.join(DONE, fn), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.remove(p)


if __name__ == "__main__":
    main()
