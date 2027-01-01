/**
 * 트렌드 사이트 랭킹·제보 저장소 (구글 시트 + Apps Script 웹 앱)
 * 시트 탭: '점수'(시각·닉네임·점수·유형·평균초), '제보'(시각·단어·설명·링크·상태)
 * GET  ?a=top        → 오늘·이번 주·전체 상위 10, 전체 참여 수
 * GET  ?a=quiz&lv=low|mid|high → 상식·문해력 퀴즈 난이도별 오늘·이번 주·전체 상위 10 (1/1, '퀴즈점수' 탭)
 * POST {kind:'quiz', name, lv, cat, score(0~10), avg}  → 그 난이도 내 순위
 * GET  ?a=tips       → 최근 제보 50개(닉네임 없이)
 * POST {kind:'score', name, score, type, avg}  → 내 순위·상위 몇 %
 * GET  ?a=ideas      → '하는 중'·'반영함' 의견 30개 (연락처 없이) — 사이트 '반영된 의견' 목록
 * POST {kind:'tip', word, desc, link}         → 제보 저장 + 디스코드 알림
 * POST {kind:'idea', type, text, contact, ua} → 의견 저장 + 디스코드 알림
 * GET  ?a=react&kw=검색어   → 오늘 그 실검 반응 수 [놀람, 웃김, 화남, 글쎄]
 * GET  ?a=rxtop             → 오늘 반응 받은 실검 전부 [{kw, c}] (12/10 '오늘 제일 ○○한 실검')
 * GET  ?a=know&id=항목id      → 그 말 아는 사람 수 [알음, 모름, 10대 알음·모름, 20대…, 30대…, 40대+…] (12/11)
 * POST {kind:'know', id, name, k, age, pk, pa, nid} → k(1 알음·0 모름·-1 취소)를 age 칸에 더하고 전에 누른 pk·pa 는 뺌 (12/11, '아는말' 탭)
 * POST {kind:'react', kw, r, p, id} → 반응 r 하나 더하고 p(전에 누른 것) 하나 뺌, r=-1 이면 취소 (12/10, '반응' 탭: 날짜·검색어·놀람·웃김·화남·글쎄)
 *
 * 디스코드 알림: 프로젝트 설정 → 스크립트 속성에 DISCORD_WEBHOOK = 웹후크 주소
 *   (주소는 여기 코드·저장소에 절대 적지 않음)
 * 의견 처리: '의견' 탭 '상태' 칸을 받음 → 하는 중 → 반영함 (또는 숨김), '답변' 칸에 한 줄
 */
const SS = SpreadsheetApp.getActiveSpreadsheet();

function sheet_(name, head) {
  let s = SS.getSheetByName(name);
  if (!s) { s = SS.insertSheet(name); s.appendRow(head); s.setFrozenRows(1); }
  return s;
}
const scores_ = () => sheet_('점수', ['시각', '닉네임', '점수', '유형', '평균초']);
const quiz_ = () => sheet_('퀴즈점수', ['시각', '닉네임', '난이도', '분야', '점수', '평균초']);
const QLV = ['low', 'mid', 'high'], QCAT = ['전체', '문해력', '맞춤법', '상식'];
function quizRows_(lv) {
  return quiz_().getDataRange().getValues().slice(1).filter(r => r[2] === lv)
    .map(r => ({ t: new Date(r[0]).getTime(), n: r[1], y: r[3], s: Number(r[4]), a: Number(r[5]) }));
}
const tips_ = () => sheet_('제보', ['시각', '단어', '설명', '링크', '상태']);
const ideas_ = () => sheet_('의견', ['시각', '종류', '내용', '연락처', '상태', '답변', '기기']);
const reacts_ = () => sheet_('반응', ['날짜', '검색어', '놀람', '웃김', '화남', '글쎄']);
const knows_ = () => sheet_('아는말', ['id', '말', '알음', '모름', '10대알음', '10대모름', '20대알음', '20대모름', '30대알음', '30대모름', '40대+알음', '40대+모름']);
const AGES = ['10', '20', '30', '40'];
function knRow_(id, name, make) {
  const s = knows_(), v = s.getDataRange().getValues();
  for (let i = 1; i < v.length; i++) if (String(v[i][0]) === id) return { s, row: i + 1, c: v[i].slice(2, 12).map(Number) };
  const z = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  if (!make) return { s, row: 0, c: z };
  s.appendRow([id, name || ''].concat(z));
  return { s, row: s.getLastRow(), c: z.slice() };
}
const kday_ = () => Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyy-MM-dd');
function rxRow_(kw, make) {
  const s = reacts_(), d = kday_(), v = s.getDataRange().getValues();
  for (let i = v.length - 1; i >= 1; i--) {
    const dd = v[i][0] instanceof Date ? Utilities.formatDate(v[i][0], 'Asia/Seoul', 'yyyy-MM-dd') : String(v[i][0]);
    if (dd !== d) break;   // 오늘 줄은 맨 아래에 모여 있음
    if (v[i][1] === kw) return { s, row: i + 1, c: v[i].slice(2, 6).map(Number) };
  }
  if (!make) return { s, row: 0, c: [0, 0, 0, 0] };
  s.appendRow(["'" + d, kw, 0, 0, 0, 0]);
  return { s, row: s.getLastRow(), c: [0, 0, 0, 0] };
}
const KINDS = ['기능', '고쳐', '한마디', '제휴'];
const KNAME = { '기능': '💡 이런 기능 있으면', '고쳐': '🔧 고쳐주세요', '한마디': '💬 한마디', '제휴': '🤝 광고·제휴 문의' };

function notify_(text) {
  const hook = PropertiesService.getScriptProperties().getProperty('DISCORD_WEBHOOK');
  if (!hook) return;
  try {
    UrlFetchApp.fetch(hook, { method: 'post', contentType: 'application/json', muteHttpExceptions: true,
      payload: JSON.stringify({ username: '뚜둥', content: String(text).slice(0, 1900), allowed_mentions: { parse: [] } }) });   // 12/15 디스코드에 옛 이름 '뜸'으로 보여서 보내는 이름을 코드에서 정함
  } catch (x) { /* 알림 실패해도 저장은 됨 */ }
}
function flood_(key, max) { // 한 시간에 max 개 넘게 들어오면 막음 (도배 방지)
  const c = CacheService.getScriptCache(), k = 'f_' + key + '_' + Math.floor(Date.now() / 3600e3);
  const n = Number(c.get(k) || 0);
  if (n >= max) return true;
  c.put(k, String(n + 1), 3700);
  return false;
}

function out_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}
const clean_ = (s, n) => String(s || '').replace(/[<>\u0000-\u001f]/g, '').trim().slice(0, n);
const BAD = /(시발|씨발|병신|개새|좆|섹스|fuck)/i;

function rows_() {
  const v = scores_().getDataRange().getValues().slice(1);
  return v.map(r => ({ t: new Date(r[0]).getTime(), n: r[1], s: Number(r[2]), y: r[3], a: Number(r[4]) }));
}
function top_(list) {
  return list.slice().sort((x, y) => y.s - x.s || x.a - y.a).slice(0, 10).map(r => ({ n: r.n, s: r.s, y: r.y, a: r.a }));
}

function doGet(e) {
  const a = (e && e.parameter && e.parameter.a) || 'top';
  if (a === 'quiz') {
    const lv = QLV.indexOf(e.parameter.lv) >= 0 ? e.parameter.lv : 'low';
    const q = quizRows_(lv), t = Date.now(), k = new Date(t + 9 * 3600e3);
    const day = Date.UTC(k.getUTCFullYear(), k.getUTCMonth(), k.getUTCDate()) - 9 * 3600e3;
    return out_({ ok: true, quiz: true, total: q.length, today: top_(q.filter(r => r.t >= day)), week: top_(q.filter(r => r.t >= t - 7 * 864e5)), all: top_(q) });
  }
  if (a === 'ideas') {
    const v = ideas_().getDataRange().getValues().slice(1).filter(r => r[1] !== '제휴' && (r[4] === '하는 중' || r[4] === '반영함'));
    return out_({ ok: true, ideas: v.slice(-30).reverse().map(r => ({
      d: Utilities.formatDate(new Date(r[0]), 'Asia/Seoul', 'MM.dd'), k: r[1], x: r[2], st: r[4], re: r[5] })) });
  }
  if (a === 'rxtop') {
    const cache = CacheService.getScriptCache(), hit = cache.get('rxtop');
    if (hit) return out_(JSON.parse(hit));
    const d = kday_(), v = reacts_().getDataRange().getValues(), rows = [];
    for (let i = v.length - 1; i >= 1; i--) {
      const dd = v[i][0] instanceof Date ? Utilities.formatDate(v[i][0], 'Asia/Seoul', 'yyyy-MM-dd') : String(v[i][0]);
      if (dd !== d) break;
      rows.push({ kw: v[i][1], c: v[i].slice(2, 6).map(Number) });
    }
    const res = { ok: true, d, rows };
    cache.put('rxtop', JSON.stringify(res), 60);
    return out_(res);
  }
  if (a === 'know') {
    const id = clean_(e.parameter.id, 40);
    return out_({ ok: true, c: id ? knRow_(id, '', false).c : [0, 0, 0, 0, 0, 0, 0, 0, 0, 0] });
  }
  if (a === 'react') {
    const kw = clean_(e.parameter.kw, 40);
    return out_({ ok: true, c: kw ? rxRow_(kw, false).c : [0, 0, 0, 0] });
  }
  if (a === 'tips') {
    const v = tips_().getDataRange().getValues().slice(1).slice(-50).reverse();
    return out_({ ok: true, tips: v.map(r => ({ w: r[1], d: r[2], l: r[3], st: r[4] })) });
  }
  const all = rows_(), now = Date.now();
  const kst = new Date(now + 9 * 3600e3), today = Date.UTC(kst.getUTCFullYear(), kst.getUTCMonth(), kst.getUTCDate()) - 9 * 3600e3;
  return out_({
    ok: true, total: all.length,
    today: top_(all.filter(r => r.t >= today)),
    week: top_(all.filter(r => r.t >= now - 7 * 864e5)),
    all: top_(all)
  });
}

function doPost(e) {
  let b = {};
  try { b = JSON.parse(e.postData.contents); } catch (x) { return out_({ ok: false, m: '잘못된 요청' }); }
  const lock = LockService.getScriptLock();
  lock.waitLock(5000);
  try {
    if (b.kind === 'score') {
      const name = clean_(b.name, 10), score = Math.round(Number(b.score)), avg = Math.round(Number(b.avg) * 10) / 10;
      if (!name || BAD.test(name)) return out_({ ok: false, m: '닉네임을 바꿔 주세요' });
      if (!(score >= 0 && score <= 100) || !(avg >= 1 && avg <= 15)) return out_({ ok: false, m: '점수를 확인할 수 없어요' });
      const cache = CacheService.getScriptCache(), k = 'n_' + name;
      if (cache.get(k)) return out_({ ok: false, m: '잠시 뒤에 다시 올려 주세요' });
      cache.put(k, '1', 30);
      scores_().appendRow([new Date(), name, score, clean_(b.type, 20), avg]);
      const all = rows_();
      const better = all.filter(r => r.s > score || (r.s === score && r.a < avg)).length;
      return out_({ ok: true, rank: better + 1, total: all.length, pct: Math.max(1, Math.round((better + 1) / all.length * 100)) });
    }
    if (b.kind === 'quiz') {
      const name = clean_(b.name, 10), score = Number(b.score), avg = Math.round(Number(b.avg) * 10) / 10;
      const lv = b.lv, cat = QCAT.indexOf(b.cat) >= 0 ? b.cat : '전체';
      if (!name || BAD.test(name)) return out_({ ok: false, m: '닉네임을 바꿔 주세요' });
      if (QLV.indexOf(lv) < 0 || !(score >= 0 && score <= 10 && score === Math.floor(score)) || !(avg >= 0.5 && avg <= 60)) return out_({ ok: false, m: '점수를 확인할 수 없어요' });
      const cache = CacheService.getScriptCache(), k = 'q_' + name;
      if (cache.get(k)) return out_({ ok: false, m: '잠시 뒤에 다시 올려 주세요' });
      cache.put(k, '1', 30);
      quiz_().appendRow([new Date(), name, lv, cat, score, avg]);
      const all = quizRows_(lv);
      return out_({ ok: true, rank: all.filter(r => r.s > score || (r.s === score && r.a < avg)).length + 1, total: all.length });
    }
    if (b.kind === 'tip') {
      const w = clean_(b.word, 30), d = clean_(b.desc, 300), l = clean_(b.link, 300);
      if (!w || BAD.test(w + d)) return out_({ ok: false, m: '내용을 확인해 주세요' });
      if (l && !/^https?:\/\//.test(l)) return out_({ ok: false, m: '링크는 http로 시작해야 해요' });
      if (flood_('tip', 60)) return out_({ ok: false, m: '잠시 뒤에 다시 보내 주세요' });
      tips_().appendRow([new Date(), w, d, l, '검토 전']);
      notify_('📮 **뚜둥 제보** — ' + w + (d ? '\n' + d : '') + (l ? '\n<' + l + '>' : ''));
      return out_({ ok: true });
    }
    if (b.kind === 'react') {
      const kw = clean_(b.kw, 40), r = b.r === null || b.r === undefined || b.r === '' ? -1 : Math.floor(Number(b.r));
      const pv = b.p === null || b.p === undefined || b.p === '' ? -1 : Math.floor(Number(b.p));   // 12/10 바꾸기·취소: 전에 누른 것 하나 뺌
      if (!kw || !(r >= -1 && r <= 3) || !(pv >= -1 && pv <= 3) || (r < 0 && pv < 0)) return out_({ ok: false, m: '잘못된 반응' });
      if (flood_('react', 3000)) return out_({ ok: false, m: '잠시 뒤에' });
      const x = rxRow_(kw, true);
      // 같은 요청이 두 번 들어와도 한 번만 셈 (12/10 시험에서 한 번 눌렀는데 2가 올라감)
      const nid = clean_(b.id, 40), cc = CacheService.getScriptCache();
      if (nid) { if (cc.get('rx_' + nid)) return out_({ ok: true, c: x.c }); cc.put('rx_' + nid, '1', 600); }
      if (pv >= 0 && pv !== r && x.c[pv] > 0) { x.c[pv] -= 1; x.s.getRange(x.row, 3 + pv).setValue(x.c[pv]); }
      if (r >= 0 && r !== pv) { x.c[r] += 1; x.s.getRange(x.row, 3 + r).setValue(x.c[r]); }
      return out_({ ok: true, c: x.c });
    }
    if (b.kind === 'know') {   // 12/11 '이 말 아는 사람 몇 %' + 세대 차이
      const id = clean_(b.id, 40), num = x => (x === 1 || x === 0 || x === '1' || x === '0') ? Number(x) : -1;
      const k = num(b.k), pk = num(b.pk), age = AGES.indexOf(String(b.age || '')), pa = AGES.indexOf(String(b.pa || ''));
      if (!id || (k < 0 && pk < 0)) return out_({ ok: false, m: '잘못된 요청' });
      if (flood_('know', 3000)) return out_({ ok: false, m: '잠시 뒤에' });
      const x = knRow_(id, clean_(b.name, 30), true), nid = clean_(b.nid, 40), cc = CacheService.getScriptCache();
      if (nid) { if (cc.get('kn_' + nid)) return out_({ ok: true, c: x.c }); cc.put('kn_' + nid, '1', 600); }
      const add = (kk, ai, d) => { if (kk < 0) return; const t = kk ? 0 : 1; x.c[t] = Math.max(0, x.c[t] + d); if (ai >= 0) { const j = 2 + ai * 2 + t; x.c[j] = Math.max(0, x.c[j] + d); } };
      add(pk, pa, -1); add(k, age, 1);
      x.s.getRange(x.row, 3, 1, 10).setValues([x.c]);
      return out_({ ok: true, c: x.c });
    }
    if (b.kind === 'idea') {
      const k = KINDS.indexOf(b.type) >= 0 ? b.type : '한마디';
      const x = clean_(b.text, 500), c = clean_(b.contact, 100), ua = clean_(b.ua, 120);
      if (x.length < 2 || BAD.test(x)) return out_({ ok: false, m: '내용을 확인해 주세요' });
      if (flood_('idea', 60)) return out_({ ok: false, m: '잠시 뒤에 다시 보내 주세요' });
      ideas_().appendRow([new Date(), k, x, c, '받음', '', ua]);
      notify_('📬 **뚜둥 의견** ' + KNAME[k] + '\n' + x + (c ? '\n답장: ' + c : '') + (ua ? '\n(' + ua + ')' : ''));
      return out_({ ok: true });
    }
    return out_({ ok: false, m: '알 수 없는 요청' });
  } finally { lock.releaseLock(); }
}

/** 처음 한 번 실행해서 탭을 만들고 권한을 허락받는 용도 */
function setup() { scores_(); tips_(); ideas_(); reacts_(); knows_(); quiz_(); }

/** 디스코드 알림 시험 — 웹후크 넣은 뒤 한 번 실행 (외부 연결 권한도 이때 허락) */
function testNotify() { notify_('✅ 뚜둥 알림 연결됐어요. 앞으로 의견·제보가 오면 여기로 와요.'); }
