from playwright.sync_api import sync_playwright
INK='#2A2030';P='#FF3D6E';PL='#FFC9D6';Y='#FFD25A';W='#fff'
O=f'stroke="{INK}" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"'
def face(cx,cy,mouth='o'):
    m=f'<ellipse cx="{cx}" cy="{cy+38}" rx="17" ry="21" fill="{INK}"/><ellipse cx="{cx}" cy="{cy+47}" rx="9" ry="8" fill="#FF8FA6"/>' if mouth=='o' else f'<path d="M{cx-28} {cy+24}q28 48 56 0z" fill="{INK}" {O}/>'
    e=''.join(f'<ellipse cx="{x}" cy="{cy}" rx="16" ry="22" fill="{INK}"/><circle cx="{x+6}" cy="{cy-9}" r="7" fill="#fff"/>' for x in (cx-52,cx+52))
    return e+''.join(f'<ellipse cx="{x}" cy="{cy+34}" rx="23" ry="13" fill="#FF9E8E" opacity=".8"/>' for x in (cx-92,cx+92))+m
# 1 북 캐릭터
a=f'''<path d="M106 190V360C106 410 406 410 406 360V190Z" fill="{P}" {O}/><path d="M106 215l50 165 50-140 50 160 50-160 50 140 50-165" fill="none" stroke="{Y}" stroke-width="9" stroke-linejoin="round" opacity="0"/>
<ellipse cx="256" cy="190" rx="150" ry="52" fill="#FFF3E0" {O}/><path d="M110 372C130 420 382 420 402 372" fill="none" stroke="{Y}" stroke-width="16" stroke-linecap="round"/>{face(256,288)}
<g transform="rotate(-34 130 130)"><rect x="120" y="70" width="20" height="120" rx="10" fill="#D9A447" {O}/><circle cx="130" cy="66" r="26" fill="{W}" {O}/></g>
<g transform="rotate(34 382 130)"><rect x="372" y="70" width="20" height="120" rx="10" fill="#D9A447" {O}/><circle cx="382" cy="66" r="26" fill="{W}" {O}/></g>
<path d="M256 40v50M200 62l18 38M312 62l-18 38" stroke="{INK}" stroke-width="11" stroke-linecap="round"/><path d="M160 402v30M352 402v30" {O}/>'''
# 2 깜짝 상자
b=f'''<path d="M132 300h248v150H132z" fill="{P}" {O}/><path d="M256 300v150" stroke="{Y}" stroke-width="30"/><path d="M132 300h248v150H132z" fill="none" {O}/>
<g transform="rotate(-24 120 262)"><rect x="40" y="244" width="120" height="36" rx="10" fill="{P}" {O}/></g>
<path d="M226 320l60-22-60-22 60-22" fill="none" {O}/>
<circle cx="256" cy="170" r="112" fill="{W}" {O}/>{face(256,156,'d')}
<path d="M214 66c6-46 78-46 84 0-28-14-56-14-84 0z" fill="{P}" {O}/><circle cx="256" cy="30" r="16" fill="{Y}" {O}/>
<path d="M62 110l34 24M450 110l-34 24M66 190h38M446 190h-38" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>'''
# 3 안테나 소식통
c=f'''<path d="M200 130L170 52M312 130l30-78" fill="none" {O}/><circle cx="168" cy="48" r="22" fill="{Y}" {O}/><circle cx="344" cy="48" r="22" fill="{Y}" {O}/>
<path d="M256 112c110 0 176 80 176 184s-60 150-176 150S80 400 80 296s66-184 176-184z" fill="{P}" {O}/>
<ellipse cx="256" cy="296" rx="138" ry="112" fill="{W}" {O}/>{face(256,268)}
<path d="M190 444v24M322 444v24" {O}/><circle cx="72" cy="322" r="24" fill="{P}" {O}/>
<g transform="translate(432 300) rotate(-18)"><path d="M-18-20L58-52V52L-18 20z" fill="{Y}" {O}/><rect x="-44" y="-22" width="30" height="44" rx="10" fill="{W}" {O}/></g>'''
def card(n,name,svg): return f'<div style="width:340px;text-align:center"><div style="background:#FFE3EA;border-radius:36px;padding:14px"><svg viewBox="0 0 512 490" width="312" height="300">{svg}</svg></div><div style="font:900 30px \'Noto Sans CJK KR\';color:{INK};margin-top:14px">{n}. {name}</div></div>'
html='<body style="margin:0;padding:24px;background:#fff;display:flex;gap:20px;width:1060px">'+card(1,'둥이 (북)',a)+card(2,'뿅이 (깜짝 상자)',b)+card(3,'촉이 (소식통)',c)
with sync_playwright() as p:
    br=p.chromium.launch();g=br.new_page(viewport={'width':1108,'height':420});g.set_content(html);g.wait_for_timeout(300)
    g.screenshot(path='/tmp/ttudung_mascot.png');br.close()
