"""밥판사 캐릭터(주먹밥 판사) → docs/kkinipick/judge.js·icon.png·touch.png·og.jpg"""
from playwright.sync_api import sync_playwright
import json
INK='#2A2030'; RED='#D3321F'; NAVY='#1B2440'; GOLD='#E2AE4A'; YEL='#FFD25A'
O=f'stroke="{INK}" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"'
FACE=f'''<ellipse cx="212" cy="238" rx="13" ry="18" fill="{INK}"/><ellipse cx="300" cy="238" rx="13" ry="18" fill="{INK}"/><circle cx="217" cy="231" r="5" fill="#fff"/><circle cx="305" cy="231" r="5" fill="#fff"/><ellipse cx="176" cy="268" rx="22" ry="13" fill="#FF9E8E" opacity=".75"/><ellipse cx="336" cy="268" rx="22" ry="13" fill="#FF9E8E" opacity=".75"/><path d="M236 266q20 24 40 0" fill="none" {O}/><path d="M188 202l42 10M324 202l-42 10" fill="none" {O}/>'''
BODY=f'''<path d="M256 72C300 72 330 118 392 224C452 328 462 372 436 420C410 462 340 466 256 466S102 462 76 420C50 372 60 328 120 224C182 118 212 72 256 72Z" fill="#fff" {O}/>{FACE}<g transform="translate(256 112)"><path d="M-80 0L-66-64Q0-92 66-64L80 0Z" fill="{INK}" {O}/><rect x="-92" y="-8" width="184" height="26" rx="12" fill="{INK}" {O}/><path d="M-72 4H72" stroke="{GOLD}" stroke-width="8" stroke-linecap="round"/><circle cy="-42" r="15" fill="{GOLD}"/></g><path d="M112 334Q184 318 214 324L256 372L298 324Q328 318 400 334L418 440Q360 466 256 466T94 440Z" fill="#253B33" {O}/><path d="M214 324l42 48-30 26ZM298 324l-42 48 30 26Z" fill="#fff" {O}/><circle cx="256" cy="414" r="11" fill="{GOLD}"/><circle cx="256" cy="446" r="11" fill="{GOLD}"/><circle cx="80" cy="372" r="24" fill="#fff" {O}/>'''
HAMMER=f'''<g class="hammer"><g transform="translate(436 276) rotate(24)"><rect x="-10" y="-8" width="20" height="120" rx="10" fill="#B9822F" {O}/><rect x="-56" y="-52" width="112" height="58" rx="16" fill="{GOLD}" {O}/><path d="M-32-50V4M32-50V4" stroke="#A9731F" stroke-width="10"/></g><circle cx="430" cy="350" r="24" fill="#fff" {O}/></g>'''
JUDGE=f'<svg class="judge" viewBox="40 20 480 460" aria-hidden="true">{BODY}{HAMMER}</svg>'
def icon(size,r): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="{size}" height="{size}"><clipPath id="c"><rect width="512" height="512" rx="{r}"/></clipPath><g clip-path="url(#c)"><rect width="512" height="512" fill="{YEL}"/><svg viewBox="56 2 400 400" width="512" height="512">{BODY}</svg></g></svg>'
og=f'''<body style="margin:0;width:1200px;height:630px;background:{YEL};position:relative;overflow:hidden;font-family:'Noto Sans CJK KR'">
<div style="position:absolute;left:60px;top:66px;width:520px">{JUDGE.replace('class="judge"','width="520" height="498"')}</div>
<div style="position:absolute;left:630px;top:100px">
<div style="font-weight:700;font-size:40px;color:{RED}">오늘 뭐 먹지?</div>
<div style="font:900 170px 'Noto Serif CJK KR';color:{NAVY};letter-spacing:-8px;line-height:1.3">밥판사</div>
<div style="display:inline-block;background:{RED};color:#fff;font-weight:900;font-size:40px;border-radius:99px;padding:14px 40px;margin-top:10px">땅땅땅! 정해 드립니다</div></div></body>'''
# 카톡 공유용 정사각형 그림 (가로 그림은 카톡이 양옆을 자름)
sq=f'''<body style="margin:0;width:800px;height:800px;background:{YEL};overflow:hidden;font-family:'Noto Sans CJK KR';text-align:center">
<div style="font-weight:900;font-size:46px;color:{RED};padding-top:30px">오늘 뭐 먹지?</div>
<div style="font:900 150px 'Noto Serif CJK KR';color:{NAVY};letter-spacing:-6px;line-height:1.25">밥판사</div>
{JUDGE.replace('class="judge"','width="420" height="402" style="display:block;margin:0 auto"')}
<div style="display:inline-block;background:{RED};color:#fff;font-weight:900;font-size:40px;border-radius:99px;padding:6px 44px;margin-top:2px">땅땅땅! 정해 드립니다</div></body>'''
open('docs/kkinipick/judge.js','w',encoding='utf-8').write('// recipe/brand/make_art.py 가 만드는 파일. 캐릭터는 거기서 고친다\nconst JUDGE = '+json.dumps(JUDGE,ensure_ascii=False)+';\n')
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome'); g=b.new_page()
    for name,size,rx in (('icon',512,112),('touch',180,0)):
        g.set_viewport_size({'width':size,'height':size}); g.set_content('<body style="margin:0">'+icon(size,rx)); g.screenshot(path=f'docs/kkinipick/{name}.png',omit_background=True)
    g.set_viewport_size({'width':1200,'height':630}); g.set_content(og); g.wait_for_timeout(300)
    g.screenshot(path='docs/kkinipick/og.jpg',type='jpeg',quality=92)
    g.set_viewport_size({'width':800,'height':800}); g.set_content(sq); g.wait_for_timeout(300)
    g.screenshot(path='docs/kkinipick/share.jpg',type='jpeg',quality=92); b.close()
