// 밥판사 평가 모으기 (Cloudflare Workers + Durable Object). 별점·난이도·다시 할지만 받고, 글(한 줄 팁)·이름·주소는 받지도 저장하지도 않는다.
const ORIGINS = ['https://bappansa.com', 'https://www.bappansa.com'];
const LV = ['쉬웠어요', '보통', '어려웠어요'], AG = ['또 할래요', '한 번이면 충분'];
const ID = /^[\w-]{11}$/, UID = /^[a-z0-9]{16,40}$/;

// 레시피(유튜브 영상 번호)마다 하나씩. 같은 기기가 다시 보내면 덮어쓴다
export class Reviews {
  constructor(state) {
    this.sql = state.storage.sql;
    this.sql.exec('CREATE TABLE IF NOT EXISTS r (uid TEXT PRIMARY KEY, s INTEGER, lv INTEGER, ag INTEGER)');
  }
  async fetch(req) {
    if (req.method === 'POST') {
      const b = await req.json();
      this.sql.exec('INSERT OR REPLACE INTO r (uid, s, lv, ag) VALUES (?, ?, ?, ?)', b.uid, b.s, b.lv, b.ag);
    }
    const t = this.sql.exec('SELECT COUNT(*) n, AVG(s) avg, SUM(lv = 0) easy, SUM(lv = 2) hard, SUM(ag = 0) again FROM r').one();
    return Response.json({ n: t.n, avg: t.n ? Math.round(t.avg * 10) / 10 : 0, easy: t.easy || 0, hard: t.hard || 0, again: t.again || 0 });
  }
}

export default {
  async fetch(req, env) {
    const from = req.headers.get('Origin'), ok = ORIGINS.includes(from);
    const reply = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', 'Access-Control-Allow-Origin': ok ? from : ORIGINS[0], 'Access-Control-Allow-Headers': 'Content-Type', 'Access-Control-Allow-Methods': 'GET, POST' } });
    if (req.method === 'OPTIONS') return reply({});
    const stub = id => env.REVIEWS.get(env.REVIEWS.idFromName(id));
    if (req.method === 'GET') {
      const id = new URL(req.url).searchParams.get('id') || '';
      return ID.test(id) ? reply(await (await stub(id).fetch('https://r/')).json()) : reply({ error: 'bad' }, 400);
    }
    if (req.method !== 'POST' || !ok) return reply({ error: 'no' }, 403);
    if (env.LIMIT && !(await env.LIMIT.limit({ key: req.headers.get('CF-Connecting-IP') || 'x' })).success) return reply({ error: 'limit' }, 429);
    let b;
    try { b = JSON.parse((await req.text()).slice(0, 500)); } catch (e) { return reply({ error: 'bad' }, 400); }
    const row = { uid: b?.uid, s: b?.s, lv: LV.indexOf(b?.lv), ag: AG.indexOf(b?.ag) };
    if (!ID.test(b?.id || '') || !UID.test(row.uid || '') || !Number.isInteger(row.s) || row.s < 1 || row.s > 5 || row.lv < 0 || row.ag < 0) return reply({ error: 'bad' }, 400);
    return reply(await (await stub(b.id).fetch('https://r/', { method: 'POST', body: JSON.stringify(row) })).json());
  },
};
