# -*- coding: utf-8 -*-
"""영상 점검 로봇 (AI 안 씀). 뚜둥·밥판사에 실린 유튜브 영상이 '우리 화면에서 재생되는지' 하루 한 번 전부 확인하고 안 되는 건 뺀다.
12/26 사장님 "안나오는 영상은 없는지 점검 … 앞으로 발생하지 않게 조치해줘".
유튜브 API(50개에 1점)로 확인, 한도가 없으면 oEmbed(키·한도 없음)로 확인. 결과는 stats/company/videos.md."""
import glob, json, os, sys, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone(timedelta(hours=9)))
RECIPE_FILES = sorted(glob.glob("recipe/data/*.json"))
TREND_FILES = ["docs/trend/rel.json", "docs/trend/lrel.json"]
BLOCK = "recipe/video_block.json"


def load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return d


def why_bad(it):
    """API 답 한 개 → 재생 안 되는 까닭 (되면 None)"""
    st, cd = it.get("status") or {}, it.get("contentDetails") or {}
    if st.get("privacyStatus") == "private":
        return "비공개"
    if st.get("uploadStatus") not in (None, "processed"):
        return "처리 안 됨·거절"
    if st.get("embeddable") is False:
        return "다른 사이트 재생 막음"
    if (cd.get("contentRating") or {}).get("ytRating") == "ytAgeRestricted":
        return "연령 제한"
    rr = cd.get("regionRestriction") or {}
    if "KR" in rr.get("blocked", []) or ("allowed" in rr and "KR" not in rr["allowed"]):
        return "한국에서 막힘"
    if (it.get("snippet") or {}).get("liveBroadcastContent") == "upcoming":
        return "아직 시작 안 한 방송"
    return None


def by_api(ids, key):
    bad = {}
    for i in range(0, len(ids), 50):
        part = ids[i:i + 50]
        q = urllib.parse.urlencode({"part": "snippet,status,contentDetails", "id": ",".join(part), "key": key})
        with urllib.request.urlopen("https://www.googleapis.com/youtube/v3/videos?" + q, timeout=30) as r:
            got = {x["id"]: x for x in json.load(r).get("items", [])}
        for v in part:
            w = why_bad(got[v]) if v in got else "지워짐·비공개"
            if w:
                bad[v] = w
    return bad


def oembed(v):
    u = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote("https://www.youtube.com/watch?v=" + v, safe="")
    try:
        with urllib.request.urlopen(u, timeout=20):
            return v, None
    except urllib.error.HTTPError as e:
        return v, {401: "다른 사이트 재생 막음", 403: "비공개", 404: "지워짐"}.get(e.code, "모름")
    except Exception:
        return v, "모름"


def check(ids, key):
    """(안 되는 영상 {id: 까닭}, 확인 방법)"""
    if not ids:
        return {}, "없음"
    if key:
        try:
            return by_api(ids, key), "API"
        except urllib.error.HTTPError as e:
            print("API 못 씀", e.code, "→ oEmbed 로 확인")
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(oembed, ids))
    unknown = sum(1 for _, w in res if w == "모름")
    if unknown > len(ids) // 5:
        raise RuntimeError(f"확인 못 한 영상이 너무 많음 {unknown}/{len(ids)}")
    return {v: w for v, w in res if w and w != "모름"}, f"oEmbed(못 확인 {unknown})"


def guard(name, bad, total):
    """한꺼번에 많이 빠지면 검사 쪽이 이상한 것 → 손대지 않고 실패시켜 알림이 가게"""
    if len(bad) > max(30, total // 5):
        raise RuntimeError(f"{name}: 안 되는 영상이 너무 많음 {len(bad)}/{total} — 지우지 않음")


def recipe(report):
    files = {p: load(p) for p in RECIPE_FILES}
    ids = sorted({r["id"] for d in files.values() for r in d["recipes"]})
    bad, how = check(ids, os.environ.get("RECIPE_YOUTUBE_KEY", ""))
    guard("밥판사", bad, len(ids))
    block = load(BLOCK, {})
    for p, d in files.items():
        keep = [r for r in d["recipes"] if r["id"] not in bad]
        if len(keep) == len(d["recipes"]):
            continue
        for r in d["recipes"]:
            if r["id"] in bad:
                block[r["id"]] = bad[r["id"]]
                report.append(f"| 밥판사 | {d['menu']} | {r['id']} | {bad[r['id']]} |")
        d["recipes"] = keep
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    with open(BLOCK, "w", encoding="utf-8") as f:
        json.dump(block, f, ensure_ascii=False, indent=0, sort_keys=True)
    # 대표 사진이 빠진 영상의 장면이면 비워서 다른 사진(AI 그림)이 나오게
    p = "docs/kkinipick/photos.json"
    ph = load(p, {})
    hit = [m for m, v in ph.items() if v and v.split("/")[0] in bad]
    if hit:
        for m in hit:
            ph[m] = ""
        with open(p, "w", encoding="utf-8") as f:
            json.dump(ph, f, ensure_ascii=False, separators=(",", ":"))
    return f"밥판사 {len(ids)}개 중 {len(bad)}개 뺌 ({how})"


def trend(report):
    files = {p: load(p, {}) for p in TREND_FILES}
    sh = load("docs/trend/shorts.json", {"items": []})
    vids = [x["v"] for d in files.values() for e in d.values() if isinstance(e, dict) for x in e.get("v") or []]
    ids = sorted(set(vids + [x["v"] for x in sh.get("items", [])]))
    bad, how = check(ids, os.environ.get("YOUTUBE_KEY", ""))
    guard("뚜둥", bad, len(ids))
    for p, d in files.items():
        changed = False
        for k, e in d.items():
            if not isinstance(e, dict) or not e.get("v"):
                continue
            keep = [x for x in e["v"] if x["v"] not in bad]
            for x in e["v"]:
                if x["v"] in bad:
                    report.append(f"| 뚜둥 | {k} | {x['v']} | {bad[x['v']]} |")
            if len(keep) != len(e["v"]):
                e["v"], changed = keep, True
                if not keep and p.endswith("/rel.json"):
                    e["at"] = "2000-01-01"   # 다 빠지면 다시 찾게
        if changed:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    if any(x["v"] in bad for x in sh.get("items", [])):
        sh["items"] = [x for x in sh["items"] if x["v"] not in bad]
        with open("docs/trend/shorts.json", "w", encoding="utf-8") as f:
            json.dump(sh, f, ensure_ascii=False)
    return f"뚜둥 {len(ids)}개 중 {len(bad)}개 뺌 ({how})"


def main():
    report, heads, errors = [], [], []
    for fn in (recipe, trend):
        try:
            heads.append(fn(report))
        except Exception as e:
            errors.append(f"{fn.__name__}: {type(e).__name__} {e}")
    os.makedirs("stats/company", exist_ok=True)
    with open("stats/company/videos.md", "w", encoding="utf-8") as f:
        f.write(f"# 영상 점검 {NOW:%m/%d %H:%M}\n\n" + "\n".join(f"- {h}" for h in heads + errors)
                + "\n\n| 사이트 | 요리·말 | 영상 | 까닭 |\n|---|---|---|---|\n" + "\n".join(report) + "\n")
    print("\n".join(heads + errors))
    if errors:
        sys.exit(1)   # 실패 → 회사 점검 '로봇 실패' 알림에 잡힘


if __name__ == "__main__":
    main()
