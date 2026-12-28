"""Synthetic tracking UI for visual inspection in the ARM emulator on Windows."""
from PIL import Image,ImageFont,ImageDraw
from tracking import corners,device,screen,r,np,verify
def preview():
    layer=np.zeros((480,720),'<u4')
    corners(layer,52,65,0xff3736ff)
    src=Image.fromarray(layer.view('u1').reshape(480,720,4))
    d=ImageDraw.Draw(src)
    ink='#ecf6ff'
    def text(x,y,value,n,face='arialbd.ttf',color=ink):
        d.text((x,y),value,font=ImageFont.truetype('C:/Windows/Fonts/'+face,n),fill=color,anchor='mm')
    def rect(x,y,w,h,fill=None):
        d.rounded_rectangle((x,y,x+w-1,y+h-1),4,outline=ink,fill=fill,width=2)
    text(24,22,'M',39)
    rect(675,10,36,27)
    text(693,23,'FX',20)
    text(152,21,'⚡',30,'seguisym.ttf')
    text(310,22,'AF-S',26,'ARIALNB.TTF')
    rect(356,9,44,26)
    rect(360,13,36,18,ink)
    text(451,21,'D-L  H',20)
    rect(206,10,24,19)
    rect(211,15,24,19)
    text(248,22,'H',25)
    text(625,21,'WB A1',20)
    text(545,22,'A',26)
    text(657,65,'RAW  L',22)
    rect(654,124,58,46)
    text(683,147,'i',32,'arialbi.ttf')
    rect(4,124,78,46)
    text(43,147,'OFF',21)
    text(26,208,'VR',18)
    rect(8,310,31,25)
    text(23,323,'M',18)
    rect(4,398,56,23)
    text(32,410,'97%',16)
    rect(5,440,37,27)
    d.ellipse((13,443,33,463),outline=ink,width=2)
    for x,w,label in [(128,128,'1/30'),(268,104,'F4'),(435,152,'ISO  500')]:
        rect(x,428,w,48)
        text(x+w//2,452,label,29,'ARIALNB.TTF')
    text(414,452,'±',28)
    text(651,453,'[ 4.7 ]k',29,'ARIALNB.TTF')
    text(698,232,'+',25)
    for j in range(21):
        y=245+j*8
        d.line((692 if j%5 else 687,y,702,y),fill=ink,width=3)
        if j>9:d.line((672,y,685,y),fill=ink,width=4)
    text(710,325,'0',19)
    d.line((689,416,705,416),fill=ink,width=3)
    rect(327,207,66,66)
    for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
        d.polygon([(360+45*dx,240+45*dy),(360+37*dx+6*dy,240+37*dy+6*dx),
                   (360+37*dx-6*dy,240+37*dy-6*dx)],fill=ink)
    for x,value in [(208,'确定'),(363,'退出')]:
        rect(x,370,145,48)
        rect(x+6,376,58,36,ink)
        if x==208:text(x+35,394,'OK',24,'arialbd.ttf','#101727')
        else:
            d.ellipse((x+14,382,x+31,399),outline='#101727',width=3)
            d.line((x+28,397,x+36,405),fill='#101727',width=3)
            d.line((x+18,391,x+27,391),fill='#101727',width=2)
            for i in range(3):
                for j in range(3):
                    if (i+j)%2==0:d.rectangle((x+40+i*6,385+j*6,x+45+i*6,390+j*6),fill='#101727')
        text(x+104,394,value,30,'msyhbd.ttc')
    p=np.frombuffer(src.tobytes(),'<u4').reshape(480,720).copy()
    v=screen(device(),1,p)
    verify(np.array_equal(v[480:528,90:390],p[370:418,208:508]),'prompt mismatch')
    bg=Image.new('RGBA',(480,720),'#0e1220')
    bg.alpha_composite(Image.fromarray(v.copy().view('u1').reshape(720,480,4)))
    bg.convert('RGB').save(r.ROOT/'tracking-sim.png')
if __name__=='__main__':preview()
