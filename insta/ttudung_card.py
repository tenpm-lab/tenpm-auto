# 뚜둥 인스타 카드뉴스 6장 생성(1080x1350). 디자인 고정: 흰 바탕+분홍 한 색, 글자 정중앙. 이야기(상황)는 단어마다 다르게 — 맨 아래 make(...) 호출만 바꿔 쓴다.
from PIL import Image,ImageDraw,ImageFont
import sys
P='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
R='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
F=lambda s,p=P:ImageFont.truetype(p,s,index=1)
W,H=1080,1350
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
        f=F(s);b=d.textbbox((0,0),t,font=f);w=b[2]-b[0]+100;h=b[3]-b[1]+84
        x=70 if side=='L' else W-80-w
        box(d,(x,y,x+w,y+h),c['ACC'] if acc else c['SUR'],50,o=8)
        d.text((x+50-b[0],y+42-b[1]),t,font=f,fill=c['ON'] if acc else c['FG']);return y+h+70
    def tag(d,t,y,s=48):
        f=F(s);b=d.textbbox((0,0),t,font=f);w=b[2]-b[0]+90;h=b[3]-b[1]+50
        d.rounded_rectangle((W/2-w/2,y,W/2+w/2,y+h),radius=h/2,fill=c['ACC']);d.text((W/2-(b[2]-b[0])/2-b[0],y+25-b[1]),t,font=f,fill=c['ON']);return y+h
    def make(word,mean,ex,others,out):
        S=[]
        im,d=new(1);y=ctext(d,"이 말 모르면",88,300,c['FG']);y=ctext(d,"아재 판정입니다",88,y+24,c['ACC'])
        y=bubble(d,"선배 저 요즘 완전 "+word+"예요",y+90,'L',s=54);y=bubble(d,"…뭐라고?",y,'R',True)
        ctext(d,"넘기면 뜻이 나와요  →",46,1180,c['ACC'],R);S.append(im)
        im,d=new(2);ctext(d,"이 말, 뭘까요?",72,330,c['FG'])
        box(d,(80,470,W-80,830),c['ACC'],60,s=0,o=0);cmid(d,word,210,650,c['ON'])
        ctext(d,"힌트  폰 · 쇼츠 · 새벽 2시",52,950,c['FG'],R);ctext(d,"정답은 다음 장  →",46,1180,c['ACC'],R);S.append(im)
        im,d=new(3);ctext(d,"정답",64,300,c['ACC'])
        y=ctext(d,mean[0],130,430,c['FG']);ctext(d,mean[1],130,y+40,c['ACC'])
        ctext(d,"쇼츠 하나만 보려다가",50,900,c['SUB'],R);ctext(d,"끝도 없이 넘기게 되는 바로 그 상태",50,975,c['SUB'],R);S.append(im)
        im,d=new(4);ctext(d,"이렇게 쓰면 돼요",64,330,c['ACC'])
        y=bubble(d,ex[0],470,'L');y=bubble(d,ex[1],y,'L');bubble(d,"아~ 그런 뜻이었어?",y+10,'R',True);S.append(im)
        im,d=new(5);ctext(d,"이런 말도 요즘 떠요",60,300,c['ACC']);ctext(d,"몇 개나 알아요?",104,400,c['FG'])
        y=620
        for n,_ in others:
            box(d,(110,y,W-110,y+170),c['SUR'],50,o=8);cmid(d,n,92,y+85,c['FG']);y+=215
        ctext(d,"뜻은 다음 장  →",46,1265,c['ACC'],R);S.append(im)
        im,d=new(6);ctext(d,"뜻 확인",64,215,c['ACC']);ctext(d,"3개 다 알면 신세대  ·  0개면 아재 확정",44,320,c['FG'],R)
        y=400
        for n,o in others:
            box(d,(70,y,W-70,y+185),c['SUR'],44,o=8)
            d.text((120,y+26),n,font=F(62),fill=c['FG']);d.text((120,y+108),o,font=F(38,R),fill=c['SUB']);y+=205
        box(d,(190,y+25,W-190,y+145),c['ACC'],60,s=0,o=0);cmid(d,"ttudung.com",64,y+85,c['ON'])
        ctext(d,"모르는 말은 뚜둥에 쳐보세요",44,y+190,c['FG'],R);S.append(im)
        for i,im in enumerate(S,1):im.save(f"{out}_{i}.png")
    make("도파가키",["도파민에","푹 빠진 사람"],["나 요즘 숏폼 끊을 수가 없어","완전 도파가키 다 됐나 봐"],[("밤티","못생겼다, 엉성하다를 귀엽게 돌려 말하는 말"),("딸깍","힘 하나 안 들이고 뚝딱 해냈을 때"),("킹받다","엄청 열받는다는 뜻")],f"insta/card_out/ttudung{name}_dopagaki")
    ims=[Image.open(f'insta/card_out/ttudung{name}_dopagaki_{i}.png').resize((360,450)) for i in range(1,7)]
    s=Image.new('RGB',(1080,900));[s.paste(im,((i%3)*360,(i//3)*450)) for i,im in enumerate(ims)];s.save(f'insta/card_out/sheet{name}.png')
mkdir_p=__import__('os').makedirs('insta/card_out',exist_ok=True)
run('light')
