// 홈 화면에 추가 — 안드로이드는 바로 창, 아이폰·앱 안 화면은 방법 안내 (뚜둥 것과 같은 방식)
(()=>{
const css=document.createElement('style');
css.textContent=`.brand{display:flex;align-items:center;justify-content:space-between;gap:8px}
.appb{margin:12px 16px 0 0;min-height:36px;padding:0 13px;border:1px solid var(--line);border-radius:999px;background:#fff;color:#171C30;font:inherit;font-size:13px;font-weight:800;white-space:nowrap}
@media(min-width:561px){.appb{display:none}}
#hs{position:fixed;inset:0;z-index:50;background:rgba(23,28,48,.5);display:flex;align-items:flex-end;justify-content:center}
#hs>div{position:relative;width:100%;max-width:520px;max-height:88vh;overflow:auto;background:#fff;color:#171C30;border-radius:22px 22px 0 0;padding:22px 22px calc(22px + env(safe-area-inset-bottom));box-sizing:border-box}
#hs .txt{text-decoration:none;line-height:1.6}#hs h3{margin:4px 0 6px;font-size:19px}#hs .meta{font-size:12px;color:#636A80}
#hs .x{position:absolute;right:12px;top:10px;border:0;background:none;font-size:24px;color:#636A80;width:40px;height:40px}
#hs .b2{width:100%;border:0;border-radius:999px;background:#1B2440;color:#fff;font:inherit;font-weight:800;padding:14px;margin-top:8px}
.hsteps{margin:6px 0 4px;padding:0;list-style:none;counter-reset:h}.hsteps li{counter-increment:h;display:flex;gap:10px;align-items:flex-start;padding:7px 0;font-size:15px;line-height:1.5}
.hsteps li::before{content:counter(h);flex-shrink:0;width:24px;height:24px;border-radius:50%;background:#D3321F;color:#fff;font-size:13px;font-weight:900;display:grid;place-items:center;margin-top:1px}`;
document.head.append(css);
const closeS=()=>document.getElementById('hs')?.remove();
const openS=h=>{closeS();const d=document.createElement('div');d.id='hs';d.innerHTML='<div role="dialog" aria-modal="true" aria-label="홈 화면에 추가">'+h.replace(/ onclick="closeS\(\)"/g,' data-hsx')+'</div>';d.onclick=e=>{if(e.target.closest('[data-ext]'))location.href='kakaotalk://web/openExternal?url='+encodeURIComponent(location.href);if(e.target===d||e.target.closest('[data-hsx]'))closeS()};document.body.append(d)};
let DIP=null;window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();DIP=e});
const APP=()=>matchMedia("(display-mode: standalone)").matches||navigator.standalone===true;
async function addHome(){
  if(DIP){DIP.prompt();try{const r=await DIP.userChoice;if(r&&r.outcome==="accepted"){document.querySelectorAll("[data-addhome]").forEach(b=>b.remove());toast("홈 화면에 밥판사 아이콘이 생겼어요")}}catch(e){}DIP=null;return}
  const u=navigator.userAgent,IOS=/iPhone|iPad|iPod/.test(u),INAPP=/Barcelona|Threads|NAVER|Instagram|FBAN|FBAV|Line\/|DaumApps|everytimeApp|KAKAOTALK|BAND\/|Twitter|; wv\)/i.test(u);
  const ic=d=>`<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="vertical-align:-3px;margin:0 2px">${d}</svg>`;
  const SH=ic('<path d="M8 8H6a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9a1 1 0 0 0-1-1h-2"/><path d="M12 3v11"/><path d="M8.5 6.5 12 3l3.5 3.5"/>'),MN=ic('<path d="M5 7h14M5 12h14M5 17h9"/>'),DOT=ic('<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>'),VD=ic('<circle cx="12" cy="5" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="12" cy="19" r="1.3"/>');
  const sh=(t,steps,note,br)=>openS(`<button class="x" onclick="closeS()" aria-label="닫기">×</button><div class="meta">홈 화면에 추가${br?" · "+br:""}</div><h3>${t}</h3><ol class="hsteps">${steps.map(x=>`<li><span>${x}</span></li>`).join("")}</ol><p class="txt" style="font-size:13px;color:#6b6b76">${note||"그다음부터는 홈 화면의 밥판사 아이콘을 누르면 주소창 없이 꽉 찬 화면으로 바로 열려요."}</p><div class="acts">${/KAKAOTALK/i.test(u)?`<button class="b2" data-ext>${IOS?"Safari":"다른 브라우저"}로 바로 열기</button>`:""}<button class="b2" onclick="closeS()">알겠어요</button></div>`);
  const T="밥판사 아이콘 만들기";
  if(INAPP){// 12/20 사장님 "쓰레드에서 추가햇더니 사파리로 나와" → 앱별로 나눠서 안내
    const AN=/Barcelona|Threads/i.test(u)?"쓰레드":/Instagram/i.test(u)?"인스타":/FBAN|FBAV/i.test(u)?"페이스북":/NAVER/i.test(u)?"네이버":/KAKAOTALK/i.test(u)?"카카오톡":/DaumApps/i.test(u)?"다음":/Line\//i.test(u)?"라인":/BAND\//i.test(u)?"밴드":/Twitter/i.test(u)?"X(트위터)":"다른";
    const BR=IOS?"Safari":"크롬",MENU=IOS&&/NAVER|DaumApps/i.test(u)?`화면 아래 ${DOT} (또는 ${MN})`:IOS?`오른쪽 위 ${DOT}`:`오른쪽 위 ${VD}`;
    const OPEN=/Barcelona|Threads|Instagram|FBAN|FBAV/i.test(u)?(IOS?"외부 브라우저에서 열기":"외부 브라우저에서 열기 / Chrome에서 열기"):/NAVER/i.test(u)?"기본 브라우저로 열기":(IOS?"Safari로 열기":"다른 브라우저로 열기");
    // 12/20 사장님 "사파리 넘어가진다음 어떻게 할지가 스킵됐잖아" → 넘어간 뒤 등록 방법까지 이어서
    const OV=+((u.match(/OS (\d+)_/)||[])[1]||0),P=`<b style="color:#D3321F">${BR}에서</b> `;
    const NEXT=!IOS?[`${P}오른쪽 위 ${VD} <b>메뉴</b>를 눌러요`,`<b>홈 화면에 추가</b>를 눌러요 (폰에 따라 <b>앱 설치</b>로 보여요)`,"<b>추가</b> 또는 <b>설치</b>를 누르면 끝"]
      :OV>=26?[`${P}주소창 왼쪽 ${MN} 버튼(또는 ${DOT})을 눌러요`,`${SH} <b>공유</b>를 누르고, 목록을 아래로 내려 <b>홈 화면에 추가</b>를 눌러요 (안 보이면 <b>더 보기</b>)`,"<b>웹 앱으로 열기</b>가 켜진 채로 오른쪽 위 <b>추가</b>를 누르면 끝"]
      :[`${P}${SH} <b>공유</b> 버튼을 눌러요 (화면 아래 가운데. 안 보이면 주소창 옆 ${DOT} 를 먼저 눌러요)`,"목록을 아래로 내려 <b>홈 화면에 추가</b>를 눌러요 (안 보이면 <b>더 보기</b>)","오른쪽 위 <b>추가</b>를 누르면 끝"];
    return sh(`${AN} 앱 안에서는 바로 추가가 안 돼요`,[`${MENU}를 눌러요`,`<b>${OPEN}</b>를 누르면 ${BR}${IOS?"로":"으로"} 넘어가요`,...NEXT],`이런 앱 안 화면엔 홈 화면 추가 메뉴가 없어서 ${BR}로 옮겨서 해요. 다 하고 나면 홈 화면의 밥판사 아이콘을 누르면 앱처럼 꽉 찬 화면으로 열려요.`,AN+" 앱")}
  if(IOS&&/GSA\/|YaBrowser|DuckDuckGo/.test(u))return sh(T,[`위쪽 주소창 옆 ${SH} <b>공유</b>를 눌러요`,"목록에 <b>홈 화면에 추가</b>가 있으면 누르고 <b>추가</b> — 끝",`없으면 오른쪽 위 ${DOT} → <b>Safari에서 열기</b> 후 <b>홈 화면 추가</b>를 다시 눌러요`],"구글 앱 안에서 열었어요. 여기선 안 될 수 있어서 Safari에서 하는 게 확실해요.","구글 앱");
  if(IOS&&/CriOS/.test(u))return sh(T,[`주소창 옆 ${SH} <b>공유</b>를 눌러요 (보통 왼쪽 끝, 버전에 따라 오른쪽)`,"목록을 아래로 내려 <b>홈 화면에 추가</b>를 눌러요","오른쪽 위 <b>추가</b>를 누르면 끝"],0,"아이폰 크롬");
  if(IOS&&/FxiOS|EdgiOS|Whale/i.test(u))return sh(T,[`메뉴(${DOT} 또는 ${MN})에서 ${SH} <b>공유</b>를 눌러요`,"목록을 내려 <b>홈 화면에 추가</b>를 눌러요","<b>추가</b>를 누르면 끝"],"안 보이면 Safari에서 열어 같은 방법으로 해주세요.",/FxiOS/.test(u)?"아이폰 파이어폭스":/EdgiOS/.test(u)?"아이폰 엣지":"아이폰 웨일");
  if(IOS){const v=+((u.match(/Version\/(\d+)/)||[])[1]||0);
    if(v>=26)return sh(T,[`주소창 왼쪽 ${MN} 버튼(또는 ${DOT})을 눌러요`,`${SH} <b>공유</b>를 눌러요`,"목록을 아래로 내려 <b>홈 화면에 추가</b>를 눌러요 (안 보이면 <b>더 보기</b>)","<b>웹 앱으로 열기</b>가 켜진 채로 오른쪽 위 <b>추가</b>"],0,"사파리");
    return sh(T,[`화면 아래 가운데 ${SH} <b>공유</b> 버튼을 눌러요`,"목록을 아래로 내려 <b>홈 화면에 추가</b>를 눌러요","오른쪽 위 <b>추가</b>를 누르면 끝"],0,"사파리")}
  if(/SamsungBrowser/.test(u))return sh(T,[`화면 아래 ${MN} <b>메뉴</b>를 눌러요`,"<b>현재 페이지 추가</b>를 눌러요","<b>홈 화면</b>을 고르고 <b>추가</b>"],0,"삼성 인터넷");
  // 안드로이드의 다른 브라우저는 메뉴 위치와 이름이 달라서 따로 안내
  const LAST="<b>추가</b> 또는 <b>설치</b>를 누르면 끝",ALT="메뉴에 안 보이면 크롬에서 bappansa.com 을 열어 다시 눌러 주세요.";
  if(/Firefox/.test(u))return sh(T,[`주소창 옆 ${VD} <b>메뉴</b>를 눌러요`,"<b>홈 화면에 추가</b> 또는 <b>설치</b>를 눌러요",LAST],ALT,"파이어폭스");
  if(/EdgA/.test(u))return sh(T,[`화면 아래 ${MN} (또는 ${DOT}) <b>메뉴</b>를 눌러요`,"<b>휴대폰에 추가</b> 또는 <b>홈 화면에 추가</b>를 눌러요",LAST],ALT,"엣지");
  if(/Whale/i.test(u))return sh(T,[`화면 아래 ${MN} <b>메뉴</b>를 눌러요`,"<b>홈 화면에 추가</b>를 눌러요",LAST],ALT,"웨일");
  if(/OPR\//.test(u)||!/Chrome\//.test(u))return sh(T,["브라우저의 <b>메뉴</b>를 열어요","<b>홈 화면에 추가</b> 또는 <b>앱 설치</b>를 눌러요",LAST],ALT);
  sh(T,[`오른쪽 위 ${VD} <b>메뉴</b>를 눌러요`,"<b>홈 화면에 추가</b>를 눌러요 (폰에 따라 <b>앱 설치</b>로 보여요)",LAST],0,"크롬")}
document.addEventListener('click',e=>{if(e.target.closest('[data-addhome]'))addHome()});
window.addEventListener('appinstalled',()=>document.querySelectorAll('[data-addhome]').forEach(b=>b.remove()));
})();
