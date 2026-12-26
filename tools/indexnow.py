"""새 뜻 페이지(w/)를 네이버·빙에 바로 알림(IndexNow). 사이트에 실제로 올라온 것만, 한 번에 100개씩.
KEY 는 비밀이 아님(IndexNow 규칙상 사이트에 KEY.txt 로 공개해야 함)."""
import json, urllib.request
KEY = "179e00b87f4823d3c7bcfe8b22ba8a88"
HOST = "ttudung.com"
STATE = "stats/ttudung/indexnow.json"


def live(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=10) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    items = json.load(open("docs/trend/data.json", encoding="utf-8"))["items"]
    try:
        sent = set(json.load(open(STATE, encoding="utf-8")))
    except Exception:
        sent = set()
    items.sort(key=lambda x: x.get("added") or x.get("seen") or "", reverse=True)
    todo = [x["id"] for x in items if x["id"] not in sent][:100]
    ok = [i for i in todo if live(f"https://{HOST}/w/{i}.html")]
    urls = [f"https://{HOST}/w/{i}.html" for i in ok]
    if "moeum" not in sent and live(f"https://{HOST}/moeum.html"):   # 뜻 모음 페이지는 한 번만
        ok.append("moeum")
        urls.append(f"https://{HOST}/moeum.html")
    if not ok:
        return print("IndexNow: 보낼 것 없음")
    body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"https://{HOST}/{KEY}.txt",
                       "urlList": urls}).encode()
    done = False
    for api in ("https://searchadvisor.naver.com/indexnow", "https://api.indexnow.org/indexnow"):
        try:
            with urllib.request.urlopen(urllib.request.Request(api, body, {"Content-Type": "application/json; charset=utf-8"}), timeout=20) as r:
                print(api, r.status, len(ok))
                done = done or r.status in (200, 202)
        except Exception as ex:
            print(api, ex)
    if done:
        json.dump(sorted(sent | set(ok)), open(STATE, "w", encoding="utf-8"))


main()
