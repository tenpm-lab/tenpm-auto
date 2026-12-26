// 12/26 사장님 "뚜둥에서 링크보내기는 전부 카톡으로". 키가 비어 있으면 아무것도 안 바뀌고 폰 기본 공유를 씀.
// 키 = 뚜둥 카카오 앱의 JavaScript 키만 (ttudung.com 에서만 동작). REST·어드민 키는 절대 넣지 않기.
const TKK = '4a31c9c139663a0d85be869236a2bdeb';
window.TKAKAO_ON = !!TKK;
if (TKK) document.documentElement.classList.add('kko');
document.head.insertAdjacentHTML('beforeend', `<style>
html.kko .kk:not(.kkr)::before{content:"";display:inline-block;width:20px;height:20px;margin-right:6px;vertical-align:-5px;background:url(https://developers.kakao.com/assets/img/about/logos/kakaotalksharing/kakaotalk_sharing_btn_medium.png) center/contain no-repeat}
html.kko .rb button.kkr span{background:url(https://developers.kakao.com/assets/img/about/logos/kakaotalksharing/kakaotalk_sharing_btn_medium.png) center/cover no-repeat!important}
html.kko .rb button.kkr span svg{display:none}</style>`);
// 보냈으면 true. plain=true 면 글 메시지(퀴즈 결과처럼 여러 줄), 아니면 그림 카드
function kko(text, url, plain, img) {
  if (!TKK || !window.Kakao) return false;
  try {
    if (!Kakao.isInitialized()) Kakao.init(TKK);
    const link = { mobileWebUrl: url, webUrl: url };
    Kakao.Share.sendDefault(plain
      ? { objectType: 'text', text: text.replace(url, '').trim().slice(0, 200), link, buttonTitle: '뚜둥 열기' }
      : { objectType: 'feed', content: { title: text, description: '뜻까지 알려주는 요즘 쇼츠', imageUrl: img || 'https://ttudung.com/og/site3.jpg', imageWidth: 1200, imageHeight: 630, link }, buttons: [{ title: '뚜둥에서 보기', link }] });
    return true;
  } catch (e) { return false; }
}
