"""단위 없는 분량('1', '1/2') 다루기. 셀 수 있는 재료만 단위를 붙이고, 양념은 짐작하지 않는다."""
import re
BARE = re.compile(r"^\s*(\d+(\.\d+)?|\d+/\d+)(\s*[~-]\s*(\d+(\.\d+)?|\d+/\d+))?\s*$")
COUNT = {**dict.fromkeys("양파 계란 달걀 감자 당근 오이 애호박 가지 청양고추 홍고추 풋고추 고추 땡초 배 사과 토마토 파프리카 피망".split(), "개"), "대파": "대", "두부": "모"}


def bare(q):
    return bool(BARE.match(str(q or "")))


def counter(name, q):
    """'양파 1' → '개'. 30을 넘으면 g 일 수 있어 붙이지 않는다."""
    u = COUNT.get(re.sub(r"\(.*?\)|\s", "", str(name)))
    nums = [float(a) / float(b or 1) for a, b in re.findall(r"(\d+(?:\.\d+)?)(?:/(\d+))?", str(q))]
    return u if u and nums and max(nums) <= 30 else None


def unknown(x):
    return bare(x.get("q")) and not counter(x.get("n"), x.get("q"))
