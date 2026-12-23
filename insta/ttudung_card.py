# 뚜둥 인스타 카드뉴스 6장 생성(1080x1350). 디자인 고정: 흰 바탕+분홍 한 색, 글자 정중앙. 이야기(상황)는 단어마다 다르게 — 맨 아래 make(...) 호출만 바꿔 쓴다.
from PIL import Image,ImageDraw,ImageFont
import sys
P='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
R='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
F=lambda s,p=P:ImageFont.truetype(p,s,index=1)
W,H=1080,1350
# ---- 이번에 만들 카드 (단어마다 이야기·제목·힌트를 새로 짠다. 디자인은 건드리지 않음) ----
SPEC=dict(key='enmix',word='엔믹스하다',
 title=("친구 카톡에","이 말이 왔다면?"),
 chat=[("ㅋㅋ 너 방금 완전 엔믹스했다",False,'L'),("…뭐라고?",True,'R')],
 hint=["노래","갑자기","분위기"],
 mean=["갑자기 분위기를","확 바꾸는 것"],
 sub=("한 노래 안에서 곡이 확 바뀌듯","분위기가 갑자기 바뀔 때 써요"),
 origin=(("노래 중간에 전혀 다른 곡처럼","확 바뀌는 아이돌 엔믹스 스타일"),("2026 신조어 테스트","1번 문제로도 나왔어요")),
 ex=[("아까 회의 중에\n팀장님 갑자기 엔믹스함ㅋㅋ","L",False),("ㅋㅋㅋ 나도 봤어\n혼내다가 갑자기 웃더라","R",True),("점심 얘기 나오니까 바로ㅋㅋ","L",False)])
SPECS=[SPEC]
if len(sys.argv)>1:SPECS=__import__('runpy').run_path(sys.argv[1])['SPECS']  # 여러 편 한 번에: python3 insta/ttudung_card.py insta/specs_파일.py
T={'light':dict(BG=(255,255,255),FG=(20,20,28),ACC=(255,61,110),ON=(255,255,255),SUR=(255,255,255),LINE=(20,20,28),SH=(20,20,28),SUB=(110,110,120)),
   'dark':dict(BG=(16,16,24),FG=(255,255,255),ACC=(255,224,0),ON=(16,16,24),SUR=(34,34,48),LINE=(255,255,255),SH=None,SUB=(170,170,185))}
def run(name):
    c=T[name]
    def box(d,xy,fill,r=40,s=5,o=10):
        x0,y0,x1,y1=xy
        if c['SH'] and o: d.rounded_rectangle((x0+o,y0+o,x1+o,y1+o),radius=r,fill=c['SH'])
        d.rounded_rectangle(xy,radius=r,fill=fill,outline=c['LINE'],width=s)
    def ctext(d,t,s,y,fill,p=P,cx=W/2):
        f=F(s,p);b=d.textbbox((0,0),t,font=f);d.text((cx-(b[2]-b[0])/2-b[0],y-b[1]),t,font=f,fill=fill);return y+(b[3]-b[1])
    def cmid(d,t,sz,cy,fill,p=P,cx=W/2):
        f=F(sz,p);b=d.textbbox((0,0),t,font=f);d.text((cx-(b[2]-b[0])/2-b[0],cy-(b[3]-b[1])/2-b[1]),t,font=f,fill=fill)
    def new(n,tot=6):
        im=Image.new('RGB',(W,H),c['BG']);d=ImageDraw.Draw(im)
        d.text((70,62),"뚜둥",font=F(44),fill=c['ACC'])
        for i in range(tot):
            cx=W-70-(tot-1-i)*34;d.ellipse((cx-9,76,cx+9,94),fill=c['FG'] if i==n-1 else None,outline=c['FG'],width=3)
        return im,d
    def bubble(d,t,y,side,acc=False,s=60):
        f=F(s);L=t.split("\n");bs=[d.textbbox((0,0),l,font=f) for l in L]
        lh=int(s*1.35);w=max(b[2]-b[0] for b in bs)+100;h=lh*(len(L)-1)+(bs[-1][3]-bs[-1][1])+84+(bs[0][1] if False else 0)
        x=70 if side=='L' else W-80-w
        box(d,(x,y,x+w,y+h),c['ACC'] if acc else c['SUR'],50 if len(L)==1 else 44,o=8)
        for i,(l,b) in enumerate(zip(L,bs)):
            d.text((x+50-b[0],y+42-bs[0][1]+i*lh),l,font=f,fill=c['ON'] if acc else c['FG'])
        return y+h+70
    def tag(d,t,y,s=48):
        f=F(s);b=d.textbbox((0,0),t,font=f);w=b[2]-b[0]+90;h=b[3]-b[1]+50
        d.rounded_rectangle((W/2-w/2,y,W/2+w/2,y+h),radius=h/2,fill=c['ACC']);d.text((W/2-(b[2]-b[0])/2-b[0],y+25-b[1]),t,font=f,fill=c['ON']);return y+h
    def make(sp,out):
        word,mean,ex=sp['word'],sp['mean'],sp['ex'];S=[];N=6
        im,d=new(1,N);y=ctext(d,sp['title'][0],88,300,c['FG']);y=ctext(d,sp['title'][1],88,y+24,c['ACC'])
        y+=90
        for t,acc,side in sp['chat']: y=bubble(d,t,y,side,acc,s=54)
        ctext(d,"넘기면 뜻이 나와요  →",46,1180,c['ACC'],R);S.append(im)
        im,d=new(2,N);ctext(d,"이 말, 뭘까요?",72,330,c['FG'])
        box(d,(80,470,W-80,830),c['ACC'],60,s=0,o=0);cmid(d,word,min(210,int(860/len(word))),650,c['ON'])
        ctext(d,"힌트",50,900,c['ACC'])
        f=F(52);ws=[d.textbbox((0,0),h,font=f)[2]+80 for h in sp['hint']];x=(W-(sum(ws)+26*(len(ws)-1)))/2
        for h,w in zip(sp['hint'],ws):
            box(d,(x,985,x+w,1085),c['SUR'],50,o=6);cmid(d,h,52,1035,c['FG'],cx=x+w/2);x+=w+26
        ctext(d,"정답은 다음 장  →",46,1195,c['ACC'],R);S.append(im)
        im,d=new(3,N);ctext(d,"정답",64,340,c['ACC']);ms=min(130,int(900/max(len(m) for m in mean)))
        y=ctext(d,mean[0],ms,470,c['FG']);ctext(d,mean[1],ms,y+40,c['ACC'])
        ctext(d,sp['sub'][0],46,880,c['SUB'],R);ctext(d,sp['sub'][1],46,955,c['SUB'],R);S.append(im)
        im,d=new(4,N);ctext(d,"어디서 나온 말일까요?",64,300,c['ACC'])
        box(d,(80,430,W-80,1010,),c['SUR'],60,o=12)
        y=ctext(d,sp['origin'][0][0],58,500,c['FG'],R);y=ctext(d,sp['origin'][0][1],58,y+22,c['ACC'])
        d.line((W/2-60,y+60,W/2+60,y+60),fill=c['SUB'],width=4)
        y=ctext(d,sp['origin'][1][0],46,y+110,c['SUB'],R);ctext(d,sp['origin'][1][1],46,y+18,c['SUB'],R);S.append(im)
        im,d=new(5,N);ctext(d,"이렇게 쓰면 돼요",64,330,c['ACC'])
        y=470
        for t,side,acc in ex: y=bubble(d,t,y,side,acc)
        S.append(im)
        im,d=new(6,N)
        box(d,(W/2-160,200,W/2+160,520),c['ACC'],90,s=0,o=0);cmid(d,"뚜둥",120,360,c['ON'])
        y=ctext(d,"요즘 뭐 뜸?",110,610,c['FG']);ctext(d,"넘겨보면 앎",110,y+30,c['ACC'])
        box(d,(110,980,W-110,1150),c['ACC'],85,s=0,o=0);cmid(d,"ttudung.com",84,1065,c['ON'])
        ctext(d,"프로필 링크에서 바로 가기",46,1210,c['SUB'],R);S.append(im)
        for i,im in enumerate(S,1):im.save(f"{out}_{i}.png")
        ims=[im.resize((360,450)) for im in S]
        sh=Image.new('RGB',(1080,900),(235,235,235));[sh.paste(im,((i%3)*360,(i//3)*450)) for i,im in enumerate(ims)];sh.save(f"{out}_sheet.png")
    for sp in SPECS:make(sp,f"insta/card_out/{sp['key']}")
mkdir_p=__import__('os').makedirs('insta/card_out',exist_ok=True)
run('light')
