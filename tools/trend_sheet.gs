/**
 * 트렌드 사이트 랭킹·제보 저장소 (구글 시트 + Apps Script 웹 앱)
 * 시트 탭: '점수'(시각·닉네임·점수·유형·평균초), '제보'(시각·단어·설명·링크·상태)
 * GET  ?a=top        → 오늘·이번 주·전체 상위 10, 전체 참여 수
 * GET  ?a=tips       → 최근 제보 50개(닉네임 없이)
 * POST {kind:'score', name, score, type, avg}  → 내 순위·상위 몇 %
 * POST {kind:'tip', word, desc, link}         → 제보 저장
 */
const SS = SpreadsheetApp.getActiveSpreadsheet();

function sheet_(name, head) {
  let s = SS.getSheetByName(name);
  if (!s) { s = SS.insertSheet(name); s.appendRow(head); s.setFrozenRows(1); }
  return s;
}
const scores_ = () => sheet_('점수', ['시각', '닉네임', '점수', '유형', '평균초']);
const tips_ = () => sheet_('제보', ['시각', '단어', '설명', '링크', '상태']);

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
    if (b.kind === 'tip') {
      const w = clean_(b.word, 30), d = clean_(b.desc, 300), l = clean_(b.link, 300);
      if (!w || BAD.test(w + d)) return out_({ ok: false, m: '내용을 확인해 주세요' });
      if (l && !/^https?:\/\//.test(l)) return out_({ ok: false, m: '링크는 http로 시작해야 해요' });
      tips_().appendRow([new Date(), w, d, l, '검토 전']);
      return out_({ ok: true });
    }
    return out_({ ok: false, m: '알 수 없는 요청' });
  } finally { lock.releaseLock(); }
}

/** 처음 한 번 실행해서 탭을 만들고 권한을 허락받는 용도 */
function setup() { scores_(); tips_(); }
