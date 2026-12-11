# -*- coding: utf-8 -*-
"""키워드 검색 권한이 들어간 장기 토큰 만들기 (12/8)
사장님이 허용 화면에서 받은 코드 → 짧은 토큰 → 60일 토큰 → GitHub 비밀값(TARGET, 기본 THREADS_TOKEN_SEARCH)에 넣음.
12/8 추가: TARGET=THREADS_TOKEN_DEAL 로 부계정(@ssage.zip) 토큰도 만든다.
12/11 추가: TARGET=THREADS_TOKEN_TTUDUNG 로 뚜둥 계정(@ttudung.official) 토큰.
토큰·시크릿 값은 어디에도 출력하지 않는다. 권한 이름만 출력.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from token_refresh import gh  # noqa: E402

APP_ID = "1150912584366875"  # Threads 앱 ID (메타 앱 번호와 다름)
REDIRECT = "https://tenpm-lab.github.io/tenpm-auto/token/"
REPO = os.environ.get("GITHUB_REPOSITORY", "tenpm-lab/tenpm-auto")


def call(url, data=None):
    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None)
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        print("❌ 거절:", e.read().decode(errors="replace")[:300]); sys.exit(1)


def main():
    code = os.environ.get("CODE", "").strip().removesuffix("#_")
    secret = os.environ.get("APP_SECRET", "").strip()
    if not code or not secret:
        print("❌ 코드 또는 THREADS_APP_SECRET 없음"); sys.exit(1)
    short = call("https://graph.threads.net/oauth/access_token", {
        "client_id": APP_ID, "client_secret": secret, "grant_type": "authorization_code",
        "redirect_uri": REDIRECT, "code": code}).get("access_token", "")
    if not short:
        print("❌ 짧은 토큰 못 받음"); sys.exit(1)
    long_ = call("https://graph.threads.net/access_token?" + urllib.parse.urlencode({
        "grant_type": "th_exchange_token", "client_secret": secret, "access_token": short})).get("access_token", "")
    if not long_:
        print("❌ 60일 토큰 못 받음"); sys.exit(1)
    dbg = call("https://graph.threads.net/v1.0/debug_token?" + urllib.parse.urlencode({"input_token": long_, "access_token": long_}))
    print("토큰 권한:", (dbg.get("data") or {}).get("scopes"))
    target = os.environ.get("TARGET", "THREADS_TOKEN_SEARCH").strip() or "THREADS_TOKEN_SEARCH"
    if target not in ("THREADS_TOKEN_SEARCH", "THREADS_TOKEN_DEAL", "THREADS_TOKEN_TTUDUNG"):
        print("❌ 넣을 곳 이름이 이상함"); sys.exit(1)
    me = call("https://graph.threads.net/v1.0/me?" + urllib.parse.urlencode({"fields": "username", "access_token": long_}))
    who = me.get("username", "")
    if target == "THREADS_TOKEN_DEAL" and who != "ssage.zip":
        print("❌ 부계정이 아닌 계정으로 허용했어요. 시크릿 창에서 ssage.zip 으로 로그인한 뒤 다시 해주세요."); sys.exit(1)
    if target == "THREADS_TOKEN_TTUDUNG" and who != "ttudung.official":
        print("❌ 뚜둥 계정이 아닌 계정으로 허용했어요. 시크릿 창에서 ttudung.official 로 로그인한 뒤 다시 해주세요."); sys.exit(1)
    import base64
    from nacl import encoding, public
    key = gh("GET", f"/repos/{REPO}/actions/secrets/public-key")
    box = public.SealedBox(public.PublicKey(key["key"].encode(), encoding.Base64Encoder()))
    gh("PUT", f"/repos/{REPO}/actions/secrets/{target}",
       {"encrypted_value": base64.b64encode(box.encrypt(long_.encode())).decode(), "key_id": key["key_id"]})
    print(f"✅ {target} 교체 완료")


if __name__ == "__main__":
    main()
