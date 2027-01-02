"""밥판사 자동 점검: 모든 요리·레시피를 훑어 손님이 걸릴 만한 곳을 센다. 실행: python3 recipe/qa.py (playwright 필요, AI 안 씀)"""
import functools, http.server, json, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent / 'docs' / 'kkinipick'

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

CHECK = r'''async () => {
  await loadSteps();
  const out = {}, add = (k, v) => { (out[k] ||= []).push(v); };
  for (const d of DISH) {
    if (d.rs.length < 5) add('레시피 5개 미만 요리', `${d.name}(${d.rs.length})`);
    d.rs.forEach((r, i) => {
      const at = `${d.name} ${i + 1}위 ${r.id}`, top = i < 3;
      const must = r.ing.filter(x => x.r && !x.b);
      if (!must.length) add('꼭 필요한 재료가 0개', at);
      if (r.ing.length < 3) add('재료가 3개도 안 됨', at);
      if (!r.steps.length || r.steps[0] === '') add('만드는 순서 없음', at);
      else if (r.steps.length < 3) add('순서가 3단계도 안 됨', at);
      const names = r.ing.map(x => x.n.replace(/\s/g, ''));
      const dup = names.find((n, k) => names.indexOf(n) !== k);
      if (dup) add('같은 재료가 두 번', `${at} ${dup}`);
      if (top && r.ing.filter(x => !x.q).length > r.ing.length / 2) add('상위 3개인데 분량이 절반 넘게 빔', at);
      for (const x of r.ing) {
        if (x.n.length > 14) add('재료 이름이 너무 김', `${at} ${x.n}`);
        if (x.q && x.q.length > 16) add('분량 글이 너무 김', `${at} ${x.n}: ${x.q}`);
      }
      if (top && r.steps.some(s => s.length > 120)) add('한 단계 글이 너무 김(상위 3개)', at);
      if (top && r.title.length > 45) add('제목이 너무 김(상위 3개)', at);
    });
  }
  // 지난 점검에서 고친 것이 되살아나지 않는지
  for (const [a, b, want] of [['두부','찌개두부',true],['두부','순두부',false],['계란','삶은계란',true],['밥','찬밥',true],['김치','김치국물',true],['김치','열무김치',false],['새우','새우젓',false],['감자','감자전분',false]])
    if (covers(a, b) !== want) add('고친 것이 다시 깨짐', `${a}/${b}`);
  if (parseItems('두부 2모, 계란, 우유').length !== 3 || parseItems('다진 마늘').length !== 1 || parseItems('올리브 오일').length !== 1) add('고친 것이 다시 깨짐', '여러 재료 나눠 담기');
  for (const w of ['김치 찌게', '떡뽁이', '돼지 김치']) if (!found(w).length) add('고친 것이 다시 깨짐', `검색 ${w}`);
  const top1 = t => { const f = searchRows(t)[0]; return f ? view(f).name : ''; };
  for (const w of ['김치볶음밥', '로제떡볶이', '소고기미역국']) if (top1(w) !== w) add('고친 것이 다시 깨짐', `검색 ${w} → ${top1(w)}`);
  S.fridge = []; for (const n of ['밥', '김치', '계란', '두부']) addItem(n);
  if (top1('볶음밥') !== '볶음밥') add('고친 것이 다시 깨짐', '냉장고가 차면 볶음밥 검색이 작은 요리 이름으로 뜸');
  S.fridge = []; addItem('김치');
  if (!fits().some(f => view(f).name === '김치볶음밥' && !f.m.length)) add('고친 것이 다시 깨짐', '김치만 담으면 김치볶음밥이 바로 됨');
  if (fits().some(f => view(f).name === '곰탕')) add('고친 것이 다시 깨짐', '곁들임만 겹치는 요리 추천');
  S.fridge = [];
  if (DISH.some(d => d.rs.some(r => r.ing.some(x => !x.q && r.ing.some(y => y.n === x.n + '팩'))))) add('고친 것이 다시 깨짐', '팩과 낱말이 겹치는 재료');
  if (canon('범일진간장') !== '진간장') add('고친 것이 다시 깨짐', '상표 붙은 간장');
  if (!found('ㅈㅇ').some(d => [d.name, ...d.kinds].some(n => n.startsWith('제육')))) add('고친 것이 다시 깨짐', '초성 검색 ㅈㅇ');
  if (top1('ㄱㅊㅉㄱ') !== '김치찌개') add('고친 것이 다시 깨짐', `초성 검색 ㄱㅊㅉㄱ → ${top1('ㄱㅊㅉㄱ')}`);
  if (ingQuery('계란 양파').length !== 2 || ingQuery('두부, 김치').length !== 2) add('고친 것이 다시 깨짐', '재료 여러 개 검색');
  const first = n => { const d = DISH.find(x => x.name === n); return d && [...d.rs].sort((a, b) => !a.steps.length - !b.steps.length || b.on - a.on || b.views - a.views)[0]; };
  for (const [n, bad] of [['짜글이', /술밥/], ['짬뽕', /짬뽕(라면|급)/], ['갈비찜', /등갈비/]]) if (bad.test((first(n)?.title || '').normalize('NFC').replace(/ /g, ''))) add('고친 것이 다시 깨짐', `${n} 1위가 다른 요리`);
  if (DISH.find(d => d.name === '치킨')?.rs.some(r => r.ing.some(x => x.r && x.c === '빙초산') && !r.ing.some(x => /닭|치킨/.test(x.c)))) add('고친 것이 다시 깨짐', '닭 없는 치킨');
  const shared = {}; for (const n of ['간장계란밥', '계란덮밥', '스크램블에그', '비빔국수', '열무국수', '쟁반국수']) { const r = first(n); if (r) (shared[r.id] ||= []).push(n); }
  for (const v of Object.values(shared)) if (v.length > 1) add('고친 것이 다시 깨짐', `한 영상이 1위 ${v.join('·')}`);
  S.fridge = []; addItem('두부');
  if (fits().filter(f => !f.m.length).some(f => view(f).name === '스테이크')) add('고친 것이 다시 깨짐', '두부만 있는데 스테이크');
  S.fridge = [];
  if (DISH.find(d => d.name === '식혜')?.rs.some(r => !r.ing.some(x => x.c.includes('엿기름') || x.c.includes('엿질금')))) add('고친 것이 다시 깨짐', '식혜 엿기름 빠짐');
  if (DISH.some(d => d.rs.some(r => r.ing.some(x => TOOLS.test(x.n)))) || isFood('키친타월') || isFood('ㅁㄴㅇㄹ') || !isFood('두부')) add('고친 것이 다시 깨짐', '도구·아무 말이 재료로 담김');
  const sv = { id: 'qa', serv: 2 }, home = S.home; S.home = 3;
  for (const [q, want] of [['1/2팩(125g)', '3/4팩(188g)'], ['1개', '1과 1/2개']]) if (scaled(sv, q) !== want) add('고친 것이 다시 깨짐', `인분 ${q} → ${scaled(sv, q)}`);
  if (/기준/.test(scaled(sv, '약¾컵(100g)'))) add('고친 것이 다시 깨짐', '괄호 분량 인분 조절');
  S.home = home;
  if (!ingRows(['김치', '계란'], new Set()).some(f => view(f).name === '김치볶음밥')) add('고친 것이 다시 깨짐', '재료 검색 김치 계란에 김치볶음밥');
  S.fridge = [{ n: '계란', d: today(), q: '' }, { n: '두부', d: today(), q: '', e: today() }];
  if (!hurry(fits()[0])) add('고친 것이 다시 깨짐', '유통기한 임박 재료 요리가 먼저');
  return out;
}'''

def main():
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 740}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/*', lambda r: r.continue_() if '127.0.0.1' in r.request.url else r.abort())
        pg.goto(f'http://127.0.0.1:{srv.server_port}/'); pg.wait_for_function('typeof DISH!=="undefined" && DISH.length>0', timeout=30000)
        out = pg.evaluate(CHECK)
        # 요리 화면과 1위 레시피 화면을 실제로 그려서 깨짐 확인
        out.update(pg.evaluate('''() => {
          const out = {}, add = (k, v) => { (out[k] ||= []).push(v); };
          for (const d of DISH) for (const [v, a] of [['dish', d.name], ['rec', d.rs[0].id]]) {
            try { go(v, a, true); } catch (e) { add('화면 오류', `${d.name} ${v}: ${e.message}`); continue; }
            const t = document.body.innerText;
            if (/undefined|NaN|\\[object/.test(t)) add('화면에 깨진 글자', `${d.name} ${v}`);
            if (document.documentElement.scrollWidth > innerWidth + 1) add('화면이 옆으로 밀림', `${d.name} ${v}`);
          }
          return out; }'''))
        if errs: out['자바스크립트 오류'] = errs[:20]
        b.close()
    srv.shutdown()
    page = ROOT / 'r' / '간장계란밥.html'   # 검색용 쪽: 간장 표기가 나뉘지 않고, 방문을 셈
    if page.exists():
        h = page.read_text(encoding='utf-8')
        if '<span>진간장</span>' in h or 'goatcounter' not in h: out.setdefault('고친 것이 다시 깨짐', []).append('검색용 쪽 간장 합치기·방문 통계')
    Path('/tmp/qa_result.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    for k, v in sorted(out.items(), key=lambda kv: -len(kv[1])):
        print(f'{len(v):5d}  {k}  예) ' + ' | '.join(v[:3]))

main()
