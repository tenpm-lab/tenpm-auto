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
print("✅ 뚜둥 인스타 토큰 정상" if ok else "❌ 토큰 확인 실패")
raise SystemExit(0 if ok else 1)
