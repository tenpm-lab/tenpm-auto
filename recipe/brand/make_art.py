from playwright.sync_api import sync_playwright
# 인주 빨강 바탕 + 둥근 도장 테두리 + 명조 '밥'
mark='''<circle cx="256" cy="256" r="176" fill="none" stroke="#fff" stroke-width="20"/><circle cx="256" cy="256" r="146" fill="none" stroke="#fff" stroke-width="6"/>
<text x="256" y="338" text-anchor="middle" font-family="Noto Serif CJK KR" font-weight="900" font-size="232" fill="#fff">밥</text>'''
def icon(r): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512"><rect width="512" height="512" rx="{r}" fill="#D3321F"/>{mark}</svg>'
og=f'''<body style="margin:0;width:1200px;height:630px;background:#1B2440;display:flex;align-items:center;justify-content:center;gap:64px;font-family:'Noto Sans CJK KR'">
<div style="width:340px;height:340px">{icon(112).replace('width="512" height="512">','width="340" height="340">',1)}</div>
<div><div style="font-size:150px;font-family:Noto Serif CJK KR;font-weight:900;color:#fff;letter-spacing:-5px;line-height:1.15">밥판사</div>
<div style="font-size:52px;font-weight:700;color:#D9A447">오늘 뭐 먹지?</div>
<div style="font-size:34px;color:#B9C0D8;margin-top:10px">냉장고 재료로 되는 요리 찾기</div></div></body>'''
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome'); g=b.new_page()
    for name,size,rx in (('icon',512,112),('touch',180,0)):
        g.set_viewport_size({'width':size,'height':size})
        g.set_content('<body style="margin:0">'+icon(rx).replace('width="512" height="512">',f'width="{size}" height="{size}">',1))
        g.screenshot(path=f'docs/kkinipick/{name}.png',omit_background=True)
    g.set_viewport_size({'width':1200,'height':630}); g.set_content(og); g.wait_for_timeout(300)
    g.screenshot(path='docs/kkinipick/og.jpg',type='jpeg',quality=92); b.close()
