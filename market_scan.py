# -*- coding: utf-8 -*-
"""매일 잘 되는 살림·쿠파스 글 수집 (11/30~) — 사람 손 없이 계정 분석
쓰레드 공식 키워드 검색(keyword_search)으로 인기 글을 모아 stats/deal/market.csv 에 쌓는다.
열은 글 형식 분석용: 글쓴이·시각·좋아요·댓글·공유·미디어 종류·줄 수·첫 줄·번호목록 여부·질문 여부·링크 여부.
일요일 리포트가 이걸로 "요즘 뜨는 형식"을 뽑아 다음 주 부계정 글에 반영한다.
※ 검색 권한(threads_keyword_search)이 없으면 내 글만 나오거나 오류 → 결과 파일에 그대로 기록.
"""
import csv
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "stats", "deal", "market.csv")
STATUS = os.path.join(HERE, "stats", "deal", "market_status.txt")
KST = timezone(timedelta(hours=9))
KEYWORDS = ["살림꿀팁", "다이소 꿀템", "쿠팡 꿀템", "살림템", "자취템", "겨울 필수템", "생활꿀팁", "쿠팡 추천템"]
FIELDS = "id,username,text,media_type,permalink,timestamp,like_count,reply_count,repost_count,quote_count,shares"


def get(path, params):
    url = "https://graph.threads.net/v1.0" + path + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=40) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode("utf-8", "replace")[:300]}


def main():
    token = os.environ.get("THREADS_TOKEN", "").strip()
    if not token:
        print("토큰 없음"); return
    me = get("/me", {"fields": "username", "access_token": token}).get("username", "")
    dbg = get("/debug_token", {"input_token": token, "access_token": token})
    scopes = (dbg.get("data") or {}).get("scopes") or dbg.get("error", "")
    print("토큰 권한:", scopes)
    seen = set()
    if os.path.exists(OUT):
        seen = {r[2] for r in csv.reader(open(OUT, encoding="utf-8-sig"))}
    rows, notes, others = [], [], 0
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    for kw in KEYWORDS:
        d = get("/keyword_search", {"q": kw, "search_type": "TOP", "fields": FIELDS, "limit": 25, "access_token": token})
        if "error" in d:
            notes.append(f"{kw}: 오류 {d['error'][:160]}"); continue
        got = d.get("data", [])
        notes.append(f"{kw}: {len(got)}개")
        for p in got:
            if p.get("username") != me:
                others += 1
            if p["id"] in seen:
                continue
            seen.add(p["id"])
            t = p.get("text") or ""
            lines = [l for l in t.split("\n") if l.strip()]
            rows.append([now, kw, p["id"], p.get("username", ""), (p.get("timestamp") or "")[:16],
                         p.get("like_count", ""), p.get("reply_count", ""), p.get("repost_count", ""), p.get("shares", ""),
                         p.get("media_type", ""), len(lines), (lines[0] if lines else "")[:60],
                         int(bool(re.search(r"(^|\n)\s*(①|1[.)]|1번)", t))), int("?" in t), int("coupang" in t or "link." in t),
                         p.get("permalink", "")])
    new = not os.path.exists(OUT)
    with open(OUT, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["수집", "검색어", "글ID", "글쓴이", "올린시각", "좋아요", "댓글", "리포스트", "공유", "미디어", "줄수", "첫줄",
                        "번호목록", "질문", "링크", "주소"])
        w.writerows(rows)
    status = f"{now} 새 글 {len(rows)}개, 남의 글 {others}개 (0이면 검색 권한 없음 → 내 글만 검색됨)\n토큰 계정: {me} / 권한: {scopes}\n" + "\n".join(notes)
    open(STATUS, "w", encoding="utf-8").write(status + "\n")
    print(status)


if __name__ == "__main__":
    main()
