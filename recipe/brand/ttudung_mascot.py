# 뚜둥 대표 캐릭터 '촉이'(12/26 사장님이 3안 중 고름) → 아이콘·로고·대표 공유 그림 만들기
import os,base64
from playwright.sync_api import sync_playwright
from PIL import Image
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../docs/trend')
INK='#2A2030';P='#FF3D6E';Y='#FFD25A';BG='#FFE3EA'
O=f'stroke="{INK}" stroke-width="11" stroke-linejoin="round" stroke-linecap="round"'
def face(cx,cy):
    e=''.join(f'<ellipse cx="{x}" cy="{cy}" rx="18" ry="24" fill="{INK}"/><circle cx="{x+6}" cy="{cy-10}" r="8" fill="#fff"/>' for x in (cx-52,cx+52))
    c=''.join(f'<ellipse cx="{x}" cy="{cy+36}" rx="23" ry="13" fill="#FF9E8E" opacity=".8"/>' for x in (cx-92,cx+92))
    return e+c+f'<ellipse cx="{cx}" cy="{cy+40}" rx="18" ry="22" fill="{INK}"/><ellipse cx="{cx}" cy="{cy+50}" rx="10" ry="8" fill="#FF8FA6"/>'
ANT=f'<path d="M200 130L170 52M312 130l30-78" fill="none" {O}/><circle cx="168" cy="48" r="24" fill="{Y}" {O}/><circle cx="344" cy="48" r="24" fill="{Y}" {O}/>'
HEAD=f'<path d="M256 112c110 0 176 80 176 184s-60 150-176 150S80 400 80 296s66-184 176-184z" fill="{P}" {O}/><ellipse cx="256" cy="296" rx="138" ry="112" fill="#fff" {O}/>{face(256,268)}'
FULL=(ANT+f'<path d="M190 444v26M322 444v26" {O}/>'+HEAD+f'<circle cx="72" cy="322" r="26" fill="{P}" {O}/>'
      f'<g transform="translate(432 300) rotate(-18)"><path d="M-18-20L58-52V52L-18 20z" fill="{Y}" {O}/><rect x="-44" y="-22" width="30" height="44" rx="10" fill="#fff" {O}/></g>')
def svg(body,vb,bg=None,rx=0):
    x,y,w,h=map(float,vb.split())
    r=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{bg}"/>' if bg else ''
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{r}{body}</svg>'
ICON=svg(FULL,'0 -14 520 520',BG)            # 홈 화면(네모 꽉 채움)
MASK=svg(FULL,'-60 -74 640 640',BG)          # 안드로이드 동그라미 잘림 여유
FAV=svg(ANT+HEAD,'40 0 432 460')             # 작은 아이콘·로고: 머리만 크게
open(f'{R}/mascot.svg','w').write(FAV)
with sync_playwright() as p:
    b=p.chromium.launch();g=b.new_page()
    def shot(html,w,h,path,clear=False,**kw):
        g.set_viewport_size({'width':w,'height':h});g.set_content('<style>*{margin:0;padding:0}svg{display:block}</style>'+html)
        g.evaluate('document.fonts.ready');g.screenshot(path=path,omit_background=clear,**kw)
    for n,s,src in (('icon-512.png',512,ICON),('icon-192.png',192,ICON),('icon-180.png',180,ICON),('icon-512-mask.png',512,MASK),('favicon-48.png',48,FAV)):
        shot(f'<div style="width:{s}px;height:{s}px">{src}</div>',s,s,f'{R}/{n}',clear=n.startswith('fav'))
    F="font-family:'Noto Sans CJK KR','Noto Sans KR',sans-serif;color:#1B1A33"
    shot(f'''<div style="width:1200px;height:630px;background:#F5F4FA;position:relative;overflow:hidden;{F}">
<div style="position:absolute;left:72px;top:92px;font-size:150px;font-weight:900;color:{P};letter-spacing:-4px;line-height:1.1">뚜둥</div>
<div style="position:absolute;left:76px;top:300px;font-size:58px;font-weight:900;line-height:1.35;letter-spacing:-1px">요즘 뭐 뜸?<br><span style="background:linear-gradient(transparent 62%,#FFE45C 62%)">넘겨보면 앎</span></div>
<div style="position:absolute;left:78px;top:500px;font-size:30px;font-weight:500;color:#3B3A55">뜻까지 알려주는 요즘 쇼츠</div>
<div style="position:absolute;right:50px;top:75px;width:470px;height:470px;background:{BG};border-radius:50%"></div>
<div style="position:absolute;right:65px;top:85px;width:440px">{svg(FULL,'0 0 520 490')}</div>
<div style="position:absolute;left:0;bottom:0;width:1200px;height:18px;background:{P}"></div></div>''',1200,630,f'{R}/og/site3.jpg',type='jpeg',quality=90)
    b.close()
Image.open(f'{R}/favicon-48.png').save(f'{R}/favicon.ico',sizes=[(48,48),(32,32),(16,16)])
