from playwright.sync_api import sync_playwright
INK='#2A2030'; RED='#D3321F'; NAVY='#1B2440'; GOLD='#E2AE4A'; O=f'stroke="{INK}" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"'
def face(y, brow=True):
    s=f'''<ellipse cx="212" cy="{y}" rx="13" ry="18" fill="{INK}"/><ellipse cx="300" cy="{y}" rx="13" ry="18" fill="{INK}"/>
<circle cx="217" cy="{y-7}" r="5" fill="#fff"/><circle cx="305" cy="{y-7}" r="5" fill="#fff"/>
<ellipse cx="176" cy="{y+30}" rx="22" ry="13" fill="#FF9E8E" opacity=".75"/><ellipse cx="336" cy="{y+30}" rx="22" ry="13" fill="#FF9E8E" opacity=".75"/>
<path d="M236 {y+28}q20 24 40 0" fill="none" {O}/>'''
    if brow: s+=f'<path d="M188 {y-36}l42 10M324 {y-36}l-42 10" fill="none" {O}/>'
    return s
def cap(x,y):  # 법모
    return f'<g transform="translate({x} {y})"><path d="M-80 0L-66-64Q0-92 66-64L80 0Z" fill="{INK}" {O}/><rect x="-92" y="-8" width="184" height="26" rx="12" fill="{INK}" {O}/><path d="M-72 4H72" stroke="{GOLD}" stroke-width="8" stroke-linecap="round"/><circle cx="0" cy="-42" r="15" fill="{GOLD}"/></g>'
def gavel(x,y,a):
    return f'<g transform="translate({x} {y}) rotate({a})"><rect x="-10" y="-8" width="20" height="120" rx="10" fill="#B9822F" {O}/><rect x="-56" y="-52" width="112" height="58" rx="16" fill="{GOLD}" {O}/><path d="M-32-50V4M32-50V4" stroke="#A9731F" stroke-width="10"/></g>'
hand=lambda x,y,f: f'<circle cx="{x}" cy="{y}" r="24" fill="{f}" {O}/>'
# A 고봉밥 판사
A=f'''<path d="M112 262C112 150 176 112 256 112S400 150 400 262Z" fill="#fff" {O}/>
<path d="M140 204q12-16 26-6M344 178q16 2 20 18M166 160q10-14 24-10" fill="none" stroke="#D9D5CF" stroke-width="7" stroke-linecap="round"/>
{face(222)}{cap(256,122)}
<path d="M72 268H440C436 372 372 430 318 448V466Q318 482 300 482H212Q194 482 194 466V448C140 430 76 372 72 268Z" fill="{RED}" {O}/>
<path d="M186 272L256 356L326 272Z" fill="#fff" {O}/><path d="M236 290h40l-8 24 12 42-24 22-24-22 12-42Z" fill="{NAVY}" {O}/>
{gavel(428,262,22)}{hand(424,332,"#fff")}{hand(84,340,"#fff")}'''
# B 주먹밥 판사
B=f'''<path d="M256 72C300 72 330 118 392 224C452 328 462 372 436 420C410 462 340 466 256 466S102 462 76 420C50 372 60 328 120 224C182 118 212 72 256 72Z" fill="#fff" {O}/>
{face(238)}{cap(256,112)}
<path d="M112 334Q184 318 214 324L256 372L298 324Q328 318 400 334L418 440Q360 466 256 466T94 440Z" fill="#253B33" {O}/>
<path d="M214 324l42 48-30 26ZM298 324l-42 48 30 26Z" fill="#fff" {O}/><circle cx="256" cy="414" r="11" fill="{GOLD}"/><circle cx="256" cy="446" r="11" fill="{GOLD}"/>
{gavel(436,276,24)}{hand(430,350,"#fff")}{hand(80,372,"#fff")}'''
# C 뚝배기 판사
C=f'''<path d="M190 118c-26-30 20-46 0-76M256 100c-28-32 22-52 0-84M322 118c-26-30 20-46 0-76" fill="none" stroke="#fff" stroke-width="16" stroke-linecap="round" opacity=".85"/>
<rect x="44" y="216" width="70" height="44" rx="20" fill="#4A372F" {O}/><rect x="398" y="216" width="70" height="44" rx="20" fill="#4A372F" {O}/>
<path d="M88 208H424C430 370 378 462 256 462S82 370 88 208Z" fill="#4A372F" {O}/>
<ellipse cx="256" cy="200" rx="180" ry="44" fill="#5E473C" {O}/><ellipse cx="256" cy="200" rx="148" ry="28" fill="#E0882F" {O}/>
<rect x="160" y="182" width="40" height="28" rx="6" fill="#FFF3D6" {O}/><rect x="300" y="190" width="36" height="24" rx="6" fill="#FFF3D6" {O}/><circle cx="252" cy="198" r="15" fill="#5FA463" {O}/>
<rect x="146" y="262" width="220" height="150" rx="70" fill="#FFF6E6" {O}/>{face(322)}{cap(256,168)}
{gavel(440,304,26)}{hand(434,378,"#FFF6E6")}{hand(80,372,"#FFF6E6")}'''
def og(ch,label,sub,bg,title,tag):
    return f'''<body style="margin:0;width:1200px;height:630px;background:{bg};position:relative;overflow:hidden;font-family:'Noto Sans CJK KR'">
<div style="position:absolute;inset:26px;border:3px solid rgba(226,174,74,.6);border-radius:28px"></div>
<svg viewBox="0 0 512 500" width="520" height="508" style="position:absolute;left:60px;top:72px">{ch}</svg>
<div style="position:absolute;left:630px;top:112px">
<div style="font:700 40px 'Noto Sans CJK KR';color:{tag}">오늘 뭐 먹지?</div>
<div style="font:900 170px 'Noto Serif CJK KR';color:{title};letter-spacing:-8px;line-height:1.3">밥판사</div>
<div style="display:inline-block;background:{RED};color:#fff;font:900 40px 'Noto Sans CJK KR';border-radius:99px;padding:14px 40px;margin-top:10px">땅땅땅! 정해 드립니다</div></div>
<div style="position:absolute;left:28px;top:28px;background:{title};color:{bg};font:900 34px 'Noto Sans CJK KR';border-radius:26px 0 18px 0;padding:8px 28px">{label}</div></body>'''
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome'); g=b.new_page(viewport={'width':1200,'height':630})
    for n,(ch,l,bg,t,tg) in enumerate([(A,'1 고봉밥 판사',NAVY,'#fff',GOLD),(B,'2 주먹밥 판사','#FFD25A',NAVY,RED),(C,'3 뚝배기 판사',RED,'#fff','#FFE1A8')]):
        h=og(ch,l,'',bg,t,tg)
        if n==2: h=h.replace(f'background:{RED};color:#fff;font:900 40px',f'background:{NAVY};color:#fff;font:900 40px')
        g.set_content(h); g.wait_for_timeout(300); g.screenshot(path=f'/tmp/char/{n+1}.png')
    b.close()
from PIL import Image
c=Image.new('RGB',(1200,1930),'#fff')
for i in range(3): c.paste(Image.open(f'/tmp/char/{i+1}.png'),(0,i*650))
c.save('/tmp/char/babpansa-characters.png')
