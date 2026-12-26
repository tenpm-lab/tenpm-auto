"""회사 점검 로봇 (AI 안 씀). 매일 돌며 stats/company/status.md 를 쓰고, 문제가 있을 때만 폰 알림."""
import json, os, urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)
rows, bad = [], []


def add(dept, name, ok, detail):
    rows.append(f"| {dept} | {name} | {'✅' if ok else '❗'} | {detail} |")
    if not ok:
        bad.append(f"[{dept}] {name}: {detail}")


def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "tenpm-check", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def safe(dept, name, fn):
    try:
        add(dept, name, *fn())
    except Exception as e:
        add(dept, name, False, f"확인 실패 ({type(e).__name__})")


def site():
    return "뚜둥" in get("https://ttudung.com/"), "ttudung.com 열림"


def live():
    u = json.loads(get(f"https://ttudung.com/live.json?t={int(NOW.timestamp())}"))["updated"]
    h = (NOW - datetime.strptime(u, "%Y-%m-%d %H:%M").replace(tzinfo=KST)).total_seconds() / 3600
    return h < 4, f"실검판 마지막 갱신 {u}"


def words():
    items = json.load(open("docs/trend/data.json", encoding="utf-8"))["items"]
    last = max(i.get("added", "") for i in items)
    days = (NOW.date() - datetime.strptime(last, "%Y-%m-%d").date()).days
    return days <= 5, f"{len(items)}개, 마지막 추가 {last}"


def recipe():
    base = "https://tenpm-lab.github.io/tenpm-auto/kkinipick/"
    ok = "<html" in get(base).lower()
    n = len(json.loads(get(base + "data.json")))
    return ok and n > 0, "사이트·데이터 열림"


def queue(folder, per_day):
    def f():
        days = sorted({n[:8] for n in os.listdir(folder) if n.endswith(".txt")})
        tomorrow = (NOW + timedelta(days=1)).strftime("%Y%m%d")
        ok = bool(days) and days[-1] >= tomorrow
        return ok, f"예약 마지막 날 {days[-1][4:6]}/{days[-1][6:]}" if days else "예약 글 없음"
    return f


def workflows():
    repo, tok = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    d = json.loads(get(f"https://api.github.com/repos/{repo}/actions/runs?status=failure&created=%3E{since}&per_page=50",
                       {"Authorization": "Bearer " + tok}))
    names = sorted({r["name"] for r in d["workflow_runs"]})
    return not names, "지난 24시간 실패 없음" if not names else "실패: " + ", ".join(names)


safe("개발·운영", "뚜둥 접속", site)
safe("개발·운영", "실검 자동 갱신", live)
safe("개발·운영", "로봇 실패", workflows)
safe("콘텐츠", "뚜둥 새 말", words)
safe("콘텐츠", "본계정 예약 글", queue("posts/queue", 1))
safe("콘텐츠", "부계정 예약 글", queue("posts/deal/queue", 2))
safe("상품", "끼니픽 접속", recipe)

os.makedirs("stats/company", exist_ok=True)
with open("stats/company/status.md", "w", encoding="utf-8") as f:
    f.write(f"# 회사 점검판\n\n점검 {NOW:%m/%d %H:%M} · 문제 {len(bad)}건\n\n| 부서 | 항목 | 상태 | 내용 |\n|---|---|---|---|\n" + "\n".join(rows) + "\n")
print(open("stats/company/status.md", encoding="utf-8").read())

topic = os.environ.get("NTFY_TOPIC", "").strip()
if bad and topic:
    urllib.request.urlopen(urllib.request.Request(
        "https://ntfy.sh/" + topic, data="\n".join(bad).encode(),
        headers={"Title": f"회사 점검 문제 {len(bad)}건".encode(), "Tags": "warning"}, method="POST"), timeout=20).read()
