"""다른 요리 영상이 섞인 것 거르기 (12/29: '비빔국수' 영상이 냉면·비빔밥·표고전에도 들어가 있던 것).
제목에 이 요리 이름이 없고 다른 요리 이름이 있으며, 요리의 앞말(도라지·코다리…)도 없으면 뺀다."""
import re
SUF = ["볶음밥", "덮밥", "솥밥", "비빔밥", "국수", "파스타", "찌개", "전골", "조림", "무침", "볶음", "구이", "튀김", "냉국", "샐러드", "국", "탕", "찜", "전", "밥", "면"]
SPELL = [("돈까스", "돈가스"), ("달걀", "계란"), ("브리또", "부리또"), ("굴라시", "굴라쉬"), ("소세지", "소시지"), ("뭇국", "무국"), ("크로켓", "고로케"), ("간짜장", "짜장"), ("쭈꾸미", "주꾸미"),
         ("김치부침개", "김치전"), ("감자채", "감자"), ("핫케이크", "팬케이크"), ("콩자반", "검은콩조림"), ("무수비", "무스비"), ("고렝", "고랭")]
def flat(s):
    s = s.replace(" ", "")
    for a, b in SPELL: s = s.replace(a, b)
    return s
def split(name):
    for s in SUF:
        if name.endswith(s) and len(name) - len(s) >= 2: return name[:-len(s)], s
    return name, ""
def wrong(menu, title, names):
    m, t = flat(menu), flat(title)
    if m in t: return False
    others = sorted((n for n in names if len(n) >= 3 and n in t and n not in m and m not in n), key=len, reverse=True)
    if not others: return False
    rest = t
    for n in others: rest = rest.replace(n, " ")
    stem, suf = split(m)
    if suf and any(n.startswith(stem) and n.endswith(suf) for n in others): return False   # 감자고추장찌개 ⊂ 감자찌개
    return not (stem in rest or (suf and stem in t and suf in rest))
def clean(menus):
    """menus = [(요리, [레시피(title)])] → {요리: 남길 레시피}. 하나도 안 남으면 그대로 둔다."""
    names = {flat(m) for m, _ in menus}
    out = {}
    for m, rs in menus:
        k = [r for r in rs if not wrong(m, r["title"], names)]
        out[m] = k or rs
    return out
