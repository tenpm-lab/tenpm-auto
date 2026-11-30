# -*- coding: utf-8 -*-
"""부계정 형식별 성적표 (11/30~, 매일 자동) — stats/deal/format_report.md
stats/deal/experiment.csv(글 파일 → 형식)와 posted_log(파일 → 글ID), posts.csv(글ID → 최신 조회·좋아요·댓글·공유)를 합쳐
형식(C 참여 / L 목록형 / B0 기존 ...)별 평균을 낸다. 일요일 리포트가 이걸 보고 이긴 형식을 늘린다."""
import csv, os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
H = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(H, "stats", "deal")
fmt = {r[0]: r[2] for r in list(csv.reader(open(os.path.join(S, "experiment.csv"), encoding="utf-8")))[1:] if len(r) > 2}
ids = {}
for l in open(os.path.join(H, "posts", "deal", "posted_log.txt"), encoding="utf-8"):
    p = l.rstrip("\n").split("\t")
    if len(p) >= 3 and p[1] in fmt:
        ids[p[2].split(",")[0]] = p[1]
latest = {}
for r in csv.DictReader(open(os.path.join(S, "posts.csv"), encoding="utf-8-sig")):
    latest[r["글ID"]] = r
g = defaultdict(list)
for i, f in ids.items():
    if i in latest:
        g[fmt[f]].append((f, latest[i]))
now = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
out = [f"# 부계정 형식별 성적표 ({now})", "", "| 형식 | 글 수 | 평균 조회 | 평균 좋아요 | 평균 댓글 | 평균 공유 |", "|---|---|---|---|---|---|"]
def avg(rows, k):
    v = [int(r[k] or 0) for _, r in rows]
    return f"{sum(v)/len(v):.1f}" if v else "-"
for k, rows in sorted(g.items(), key=lambda x: -float(avg(x[1], "views") if x[1] else 0)):
    out.append(f"| {k} | {len(rows)} | {avg(rows,'views')} | {avg(rows,'likes')} | {avg(rows,'replies')} | {avg(rows,'shares')} |")
if not g:
    out.append("| (아직 실험 글이 안 올라감) | 0 | - | - | - | - |")
out += ["", "글별:"] + [f"- {f}: 조회 {r['views']} · 좋아요 {r['likes']} · 댓글 {r['replies']} · 공유 {r['shares']}" for k in g for f, r in g[k]]
open(os.path.join(S, "format_report.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(out[:8]))
