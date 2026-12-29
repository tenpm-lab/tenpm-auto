"""시험: 분량이 빈 레시피에서, 채널 주인이 쓴 댓글에 분량이 있는지 세기만 함 (12/29). 댓글 글은 저장 안 함."""
import json, random, re, urllib.error
from collect import DATA, yt
from verify import AMT, names, flat, norm

recs = [r for p in DATA.glob("*.json") for r in json.loads(p.read_text(encoding="utf-8"))["recipes"]
        if any(not x.get("q") for x in r["ing"])]
recs = list({r["id"]: r for r in recs}.values())
random.seed(1)
cel = [r for r in recs if r.get("cel")]
rest = [r for r in recs if not r.get("cel")]
for label, group in (("유명인", random.sample(cel, min(150, len(cel)))), ("그 외", random.sample(rest, min(150, len(rest))))):
    n = own = amt = filled = empty = 0
    for i in range(0, len(group), 50):
        part = group[i:i + 50]
        v = yt("videos", part="snippet", id=",".join(r["id"] for r in part))
        owner = {it["id"]: it["snippet"]["channelId"] for it in v.get("items", [])}
        for r in part:
            if r["id"] not in owner:
                continue
            try:
                j = yt("commentThreads", part="snippet", videoId=r["id"], maxResults=20, order="relevance", textFormat="plainText")
            except urllib.error.HTTPError:
                continue
            n += 1
            miss = [x for x in r["ing"] if not x.get("q")]
            empty += len(miss)
            texts = []
            for t in j.get("items", []):
                c = t["snippet"]["topLevelComment"]["snippet"]
                if c.get("authorChannelId", {}).get("value") == owner[r["id"]]:
                    texts.append(c.get("textDisplay", ""))
            if not texts:
                continue
            own += 1
            text = norm("\n".join(texts))
            if len(AMT.findall(text)) >= 3:
                amt += 1
                lines = [flat(x) for x in re.split(r"[\n,/]+", text)]
                filled += sum(1 for x in miss if any(any(k in ln for k in names(x["n"])) and AMT.search(ln) for ln in lines))
    print(f"{label}: 본 영상 {n} · 주인 댓글 있음 {own} · 댓글에 분량 {amt} · 빈 분량 {empty}개 중 채울 수 있음 {filled}")
