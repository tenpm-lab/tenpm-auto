"""장보기 '쿠팡에서 찾기'용 파트너스 짧은 링크 → docs/kkinipick/coupang.json (12/25 사장님 "너가 직접 만들어서 넣어주면 안되나").
많이 나오는 재료 300개 중 아직 없는 것만 만든다. 만든 링크는 열어보지 않는다."""
import collections, json, pathlib, sys, time, urllib.parse

root = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(root))
from coupang_stats import BASE, call

docs = root / "docs" / "kkinipick"
OUT = docs / "coupang.json"
TOP, BATCH = 300, 20
SKIP = {"물"}  # 살 일 없는 것


def main():
    data = json.loads((docs / "data.json").read_text(encoding="utf-8"))
    count = collections.Counter(g[0] for d in data for r in d["r"] for g in r["g"])
    links = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    todo = [n for n, _ in count.most_common(TOP) if n not in links and n not in SKIP]
    print(f"만들 링크 {len(todo)}개")
    for k in range(0, len(todo), BATCH):
        urls = {"https://www.coupang.com/np/search?q=" + urllib.parse.quote(n): n for n in todo[k:k + BATCH]}
        res = call("POST", f"{BASE}/deeplink", body={"coupangUrls": list(urls)})
        for o in res.get("data") or []:
            n, short = urls.get(o.get("originalUrl")), o.get("shortenUrl", "")
            if n and short.startswith("https://link.coupang.com/"):
                links[n] = short
        print(f"  {len(links)}개 ({res.get('rCode')} {res.get('rMessage', '')})")
        OUT.write_text(json.dumps(links, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        time.sleep(3)
    if not links:
        sys.exit("링크를 하나도 못 만듦")


if __name__ == "__main__":
    main()
