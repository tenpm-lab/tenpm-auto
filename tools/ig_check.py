"""뚜둥 인스타 토큰 점검: 어느 주소로 통하는지, 계정 이름이 맞는지 (토큰은 안 찍음)"""
import json, os, urllib.request, urllib.parse
T = os.environ.get("IG_TOKEN", "").strip()
if not T:
    print("❌ INSTAGRAM_TOKEN_TTUDUNG 없음"); raise SystemExit(1)
def get(url, **p):
    p["access_token"] = T
    try:
        with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(p), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": json.loads(e.read() or b"{}").get("error", {}).get("message", str(e))}
ok = False
r = get("https://graph.instagram.com/v21.0/me", fields="user_id,username")
print("graph.instagram.com /me:", r.get("username") or r.get("error"))
ok |= r.get("username") == "ttudung.official"
r = get("https://graph.facebook.com/v21.0/me", fields="id,name")
print("graph.facebook.com /me:", "ok" if r.get("id") else r.get("error"))
r = get("https://graph.facebook.com/v21.0/17841444223934956", fields="username,media_count")
print("graph.facebook.com IG 계정:", r.get("username") or r.get("error"))
ok |= r.get("username") == "ttudung.official"
r = get("https://graph.facebook.com/v21.0/17841444223934956/content_publishing_limit", fields="quota_usage,config")
print("게시 한도:", r.get("data") or r.get("error"))
# 게시물별 숫자 (12/26 사장님 "올린 두개는 아예 조회수 0")
G = "https://graph.facebook.com/v21.0"
UID = "17841444223934956"
m = get(f"{G}/{UID}", fields="followers_count,follows_count,media_count")
print("계정:", {k: v for k, v in m.items() if k != "id"})
r = get(f"{G}/{UID}/media", fields="id,timestamp,media_type,media_product_type,like_count,comments_count,permalink", limit=15)
print("게시물 목록:", r.get("error") or len(r.get("data", [])))
for x in r.get("data", []):
    i = get(G + f"/{x['id']}/insights", metric="views,reach")
    nums = i.get("error") or {d["name"]: d["values"][0]["value"] for d in i.get("data", [])}
    print(x["timestamp"][:16], x["media_type"], x.get("media_product_type"), "좋아요", x.get("like_count"), "댓글", x.get("comments_count"), nums, x.get("permalink"))
print("✅ 뚜둥 인스타 토큰 정상" if ok else "❌ 토큰 확인 실패")
raise SystemExit(0 if ok else 1)
