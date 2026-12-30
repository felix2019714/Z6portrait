"""Render synthetic native controls through both compiled ARM modules."""
from large_menu import CASES, test, read, local_image, np, Path, r
from PIL import Image, ImageFont, ImageDraw
from functools import lru_cache
import os

@lru_cache
def font(size):
    return ImageFont.truetype(os.environ.get('Z6_FONT','C:/Windows/Fonts/msyh.ttc'),size)

def label(draw,x,y,s,size,fg='#f5f6f7'):
    draw.text((x,y),s,font=font(size),fill=fg,anchor='mm')

def sample(dev,args,boxes):
    wheel=len(boxes)==5
    indices=(1,2,3) if wheel else (10,)
    for index in indices:
        im=Image.new('RGBA',(720,480),'#1b2128')
        g=ImageDraw.Draw(im)
        title=['精细','单点 AF','动态区域 AF','宽区域 AF（S）','宽区域 AF（L）'][index] if wheel else '图像品质'
        label(g,360,314 if wheel else 164,title,34)
        values=['RAW + F★','RAW + F','RAW + N★','RAW + N','RAW + B★','RAW + B','RAW','FINE★','FINE','NORM★','NORM','BASIC★','BASIC','TIFF']
        for i,(x,y,u,v) in enumerate(boxes):
            fg='#16191e' if i==index else '#f1f3f5'
            g.rectangle((x-3,y-3,u+3,v+3),'#343a43',outline='#aab1b8',width=2)
            g.rectangle((x,y,u,v),'#ffca0d' if i==index else '#343a43')
            cx,cy=(x+u)//2,(y+v)//2
            if not wheel:
                label(g,cx,cy,values[i],21,fg)
                continue
            cy-=12 if i in (0,3,4) else 0
            w=19 if i in (0,3,4) else 25
            h=11 if i in (0,3,4) else 16
            for s in (-1,1):
                a=cx+s*w
                g.line([(a-6*s,cy-h),(a,cy-h),(a,cy+h),(a-6*s,cy+h)],fg,3)
            g.rectangle((cx-6,cy-6,cx+6,cy+6),outline=fg,width=3)
            if i==2:
                for a,b in ((0,12),(0,-12),(12,0),(-12,0)):
                    g.rectangle((cx+a-1,cy+b-1,cx+a+1,cy+b+1),fg)
            if i in (0,3,4):label(g,cx,cy+26,('PIN','','','WIDE-S','WIDE-L')[i],18,fg)
        for x,txt in ((432,'i   返回'),(566,'OK  确定')):
            g.rounded_rectangle((x,428,x+126,470),4,'#10151a',outline='#c0c5ca',width=2)
            label(g,x+63,447,txt,23)
        r.put32(dev,0xc20235f8,index)
        p=np.frombuffer(im.tobytes(),'<u4').reshape(480,720)
        view=read(dev,1,p,args)
        out=Image.frombytes('RGBA',(480,720),view.tobytes()).convert('RGB')
        panels.append(out.crop((0,334,480,572) if wheel else (0,256,480,592)))

if __name__=='__main__':
    panels=[]
    image=local_image()
    for c in (CASES[0],CASES[3]):test(image,c,1,sample)
    board=Image.new('RGB',(1020,742),'#0d1116')
    draw=ImageDraw.Draw(board)
    for i,(x,y,t) in enumerate([(20,73,'01   选择第 2 项'),(520,73,'02   向右移动一格'),(20,380,'03   继续向右'),(520,380,'04   图像品质')]):
        draw.text((x+2,y-43),t,fill='#d6dbe0',font=font(20))
        board.paste(panels[i],(x,y if i!=2 else y+48))
    board.save(Path(__file__).resolve().parents[1]/'wheel-sim.png')
