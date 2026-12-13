"""뚜둥 방문자 숫자를 GoatCounter 에서 받아 저장소에 남긴다 (12/12 사장님 "너가 직접 보고 관리할수 있으면").

- 키: GitHub Secrets GOATCOUNTER_TOKEN (없으면 아무것도 안 하고 끝남)
- 결과: stats/ttudung/visits.csv (날짜별 방문), stats/ttudung/report.md (오늘·7일·많이 본 페이지·들어온 곳)
- 숫자만 남김. 개인 정보는 GoatCounter 에도 없음.
"""
import csv, json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

TOKEN = os.environ.get("GOATCOUNTER_TOKEN", "").strip()
SITE = os.environ.get("GOATCOUNTER_SITE", "https://ttudung.goatcounter.com")
OUT = os.path.join(os.path.dirname(__file__), "..", "stats", "ttudung")
KST = timezone(timedelta(hours=9))


def get(path, **q):
    url = SITE + "/api/v0/" + path + ("?" + urllib.parse.urlencode(q) if q else "")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(3 + i * 3)
                continue
            body = e.read().decode("utf-8", "replace")[:300]
            print(f"GoatCounter {e.code} · {path} · {body}")
            if e.code == 404:
                return {}
            raise
    return {}


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main():
    if not TOKEN:
        print("GOATCOUNTER_TOKEN 없음 — 건너뜀")
        return
    os.makedirs(OUT, exist_ok=True)
    now = datetime.now(KST)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = []
    for back in range(13, -1, -1):
        s = today - timedelta(days=back)
        e = min(s + timedelta(days=1), now)
        d = get("stats/total", start=iso(s), end=iso(e))
        rows.append((s.strftime("%Y-%m-%d"), int(d.get("total") or 0)))
        time.sleep(0.4)
    path = os.path.join(OUT, "visits.csv")
    old = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                old[r["date"]] = r["visits"]
    for d, n in rows:
        old[d] = str(n)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "visits"])
        for d in sorted(old):
            w.writerow([d, old[d]])

    week0 = today - timedelta(days=6)
    allh = get("stats/hits", start=iso(week0), end=iso(now), limit=100).get("hits", [])
    hits = [h for h in allh if not str(h.get("path", "")).startswith("search-miss/")][:15]
    misses = [h for h in allh if str(h.get("path", "")).startswith("search-miss/")]
    refs = get("stats/toprefs", start=iso(week0), end=iso(now), limit=15).get("stats", [])
    last7 = sum(n for d, n in rows[-7:])
    prev7 = sum(n for d, n in rows[:7])
    L = [f"# 뚜둥 방문자 ({now:%m/%d %H:%M} 기준)", "",
         f"- 오늘 {rows[-1][1]}명 · 어제 {rows[-2][1]}명",
         f"- 최근 7일 {last7}명 (그 전 7일 {prev7}명)", "",
         "## 날짜별", ""] + [f"- {d} {n}" for d, n in rows] + ["", "## 많이 본 페이지 (7일)", ""]
    L += [f"- {h.get('count', 0)} · {h.get('path', '')} {h.get('title', '') or ''}".rstrip() for h in hits] or ["- 없음"]
    miss = misses
    L += ["", "## 뚜둥에 없어서 못 찾은 검색어 (7일, 2번 이상)", ""]
    L += [f"- {h.get('count', 0)} · {h['path'][12:]}" for h in miss if int(h.get('count') or 0) >= 2] or ["- 없음"]
    L += ["", "## 들어온 곳 (7일)", ""]
    L += [f"- {r.get('count', 0)} · {r.get('name') or '(바로 들어옴)'}" for r in refs] or ["- 없음"]
    with open(os.path.join(OUT, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L[:5]))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # 숫자 못 받아도 실검판 갱신은 계속
        print("방문자 숫자 받기 실패:", e)
        sys.exit(0)
