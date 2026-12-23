from playwright.sync_api import sync_playwright
# 토마토색 바탕 + 흰 그릇 + 김 + 고른 표시(체크)
mark='''<g fill="none" stroke="#fff" stroke-linecap="round" stroke-width="24">
<path d="M196 196c-26-30 26-50 0-84"/><path d="M256 190c-30-36 30-60 0-100"/><path d="M316 196c-26-30 26-50 0-84"/></g>
<path fill="#fff" d="M84 238h344c0 92-62 156-126 170v18c0 8-6 14-14 14h-64c-8 0-14-6-14-14v-18C146 394 84 330 84 238z"/>
<path fill="none" stroke="#2F6B4F" stroke-width="34" stroke-linecap="round" stroke-linejoin="round" d="M196 310l44 42 80-78"/>'''
def icon(r): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512"><rect width="512" height="512" rx="{r}" fill="#C93A21"/>{mark}</svg>'
og=f'''<body style="margin:0;width:1200px;height:630px;background:#FBF6EE;display:flex;align-items:center;justify-content:center;gap:64px;font-family:'Noto Sans CJK KR'">
<div style="width:340px;height:340px">{icon(112).replace('width="512" height="512">','width="340" height="340">',1)}</div>
<div><div style="font-size:150px;font-weight:900;color:#C93A21;letter-spacing:-5px;line-height:1.15">끼니픽</div>
<div style="font-size:52px;font-weight:700;color:#1E1E1E">오늘 뭐 먹지?</div>
<div style="font-size:34px;color:#5B5348;margin-top:10px">냉장고 재료로 되는 요리 찾기</div></div></body>'''
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome'); g=b.new_page()
    for name,size,rx in (('icon',512,112),('touch',180,0)):
        g.set_viewport_size({'width':size,'height':size})
        g.set_content('<body style="margin:0">'+icon(rx).replace('width="512" height="512">',f'width="{size}" height="{size}">',1))
        g.screenshot(path=f'docs/kkinipick/{name}.png',omit_background=True)
    g.set_viewport_size({'width':1200,'height':630}); g.set_content(og); g.wait_for_timeout(300)
    g.screenshot(path='docs/kkinipick/og.jpg',type='jpeg',quality=92); b.close()
