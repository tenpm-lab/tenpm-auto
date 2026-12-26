"""저장한 유튜브 수치·제목을 다시 받는다(유튜브 API 정책: 30일 넘게 그대로 두지 않기).
REFRESH_DAYS(기본 20)일 지난 영상만. 50개에 1점이라 전부 다시 받아도 약 100점.
유튜브에서 지워졌거나 비공개가 된 영상은 뺀다."""
import json, os, sys
from datetime import datetime, timedelta
from collect import DATA, KST, YT, yt, num

days = int(os.environ.get("REFRESH_DAYS") or 20)
today = datetime.now(KST)
limit = (today - timedelta(days=days)).strftime("%Y-%m-%d")
if not YT:
    sys.exit("키 없음: RECIPE_YOUTUBE_KEY")
files = {p: json.loads(p.read_text(encoding="utf-8")) for p in sorted(DATA.glob("*.json"))}
ids = sorted({r["id"] for d in files.values() for r in d["recipes"] if r.get("fetched", "") <= limit})
if not ids:
    print("다시 받을 영상 없음")
    sys.exit()
got = {}
for i in range(0, len(ids), 50):
    r = yt("videos", part="snippet,statistics,status", id=",".join(ids[i:i + 50]))
    for it in r.get("items", []):
        if it.get("status", {}).get("privacyStatus") != "private":
            got[it["id"]] = it
gone = set(ids) - set(got)
if len(gone) > max(20, len(ids) // 5):   # 한꺼번에 많이 사라졌다면 응답이 이상한 것 → 손대지 않음
    sys.exit(f"사라진 영상이 너무 많음 {len(gone)}/{len(ids)}")
for p, d in files.items():
    keep, changed = [], False
    for r in d["recipes"]:
        if r["id"] in gone:
            changed = True
            continue
        it = got.get(r["id"])
        if it:
            sn, st = it["snippet"], it.get("statistics", {})
            r.update(title=sn.get("title", ""), ch=sn.get("channelTitle", ""), views=num(st.get("viewCount")),
                     likes=num(st.get("likeCount")), cmts=num(st.get("commentCount")), fetched=today.strftime("%Y-%m-%d"))
            for k in ("cn", "good", "bad"):
                r.pop(k, None)
            changed = True
        keep.append(r)
    if changed:
        d["recipes"] = keep
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"다시 받음 {len(got)} · 뺀 영상 {len(gone)}")
