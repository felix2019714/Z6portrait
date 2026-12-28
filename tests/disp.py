"""Exercise the actual packaged Grid in both orientations on mock LCD layers.
Dimensions estimated from four supplied rear-panel photos. No media needed."""
from imenu import r,verify,menu,enter,replay,movie,STACK,np
from PIL import Image,ImageFont,ImageDraw
import sys
def sample(video,kind):
    p=r.fixture()[0] if not video else movie()[0]
    p=p.copy()
    p[:44]=0
    if not video:
        p[44:100]=0
        p[187:390,:100]=0
        p[198:424,642:]=0
    # White icons, colored target markers, varying EV needle.
    p[p!=0]=0xffeeeeee
    p[226:419:8,695:702]=0xffcccccc
    p[310:324,680:700]=0xffefefef
    p[416:419,692:706]=0xffdddddd
    p[226:256,345:375]=0xff1717ff
    p[228:254,347:373]=0
    if kind==1:
        p[272:374,474:674]=0x65000000
        p[272:374,474:674:50]=0x9b444444
        for x in range(200):
            h=10+((x*7+13)%25 if x>25 else 85)
            p[374-h:374,x+474]=0xffffffff
    if kind==2:
        y,x=np.mgrid[-115:116,-115:116]
        circle=x*x+y*y
        p[125:356,245:476][(circle<110**2)&(circle>106**2)]=0xffeeeeee
        p[238:243,254:466]=0xff0055ff
    return p

def info():
    font=lambda n:ImageFont.truetype('C:/Windows/Fonts/arial.ttf',n)
    img=Image.new('RGBA',(720,480),'black')
    d=ImageDraw.Draw(img)
    d.rectangle((0,44,719,423),'#efefef')
    def label(x,y,t,n,fill='black'):
        d.text((x,y),t,font=font(n),fill=fill,anchor='mm')
    for x,t in [(272,'M'),(448,'+'),(656,'[||||]')]:label(x,22,t,26,'white')
    d.rounded_rectangle((40,66,126,141),4,'black')
    label(83,103,'M',54,'white')
    for x,y,w,h,t in [(160,62,278,80,'1/15'),(466,62,208,80,'F4'),(176,194,277,70,'ISO 500')]:
        d.rounded_rectangle((x,y,x+w,y+h),4,outline='#555555',width=2)
        label(x+w//2,y+h//2,t,53)
    label(585,226,'[ 4.9 ]k',44)
    label(406,166,'-  . . | . . | . . 0 . . | . . | . .  +',19)
    label(640,450,'[ i   SET ]',29,'white')
    for i,t in enumerate('A RAW OFF BT H AF WB L M H ON AF-C'.split()):
        x,y=120*(i%6),280+72*(i//6)
        d.rectangle((x,y,x+119,y+71),'#dedede',outline='#737373')
        label(x+60,y+36,t,30)
    return np.frombuffer(img.tobytes(),'<u4').reshape(480,720).copy()

def view(dev,d,p,**kw):
    data=dev.frame(d,pixels=p.tobytes(),**kw)
    verify(dev.m.mem_read(r.SOURCE,r.N)==p.tobytes(),'source changed')
    return np.rot90(np.frombuffer(data,'<u4').reshape(480,720),1 if d==1 else -1)

def check_info(v,p):
    for i in range(12):
        x,y=120*(i%6),280+72*(i//6)
        u,j=120*(i%4),438+72*(i//4)
        verify(np.array_equal(v[j:j+72,u:u+120],p[y:y+72,x:x+120]),('info cell',i))
    for x,y,w,h,u,j in [(40,66,87,76,52,80),(160,62,279,81,172,76),
                          (466,62,209,81,10,183),(176,194,278,71,101,338),
                          (490,195,195,75,272,176),(275,148,270,40,105,277)]:
        verify(np.array_equal(v[j:j+h,u:u+w],p[y:y+h,x:x+w]),('param',x,y))

def info_variants(dev,d,p):
    dark=p.copy()
    dark[44:424]^=0xffffff
    dark[dark==0xff101010]=0xff000000
    transparent=dark.copy()
    transparent[transparent==0xff000000]=0
    gradient=p.copy()
    for y in range(44,280):
        gradient[y,gradient[y]==0xffefefef]=0xffeeeeee-(y//32)*0x10101
    # If both rows lose their rule layer, the camera still paints the icons.
    gradient[280:424][gradient[280:424]==0xff737373]=0xffdedede
    for q in (dark,transparent,gradient):
        check_info(view(dev,d,q),q)
    for token,args in [(0,(0,1,0)),(0xc0421000,(1,1,1))]:
        r.put32(dev,0xc201e680,token)
        check_info(view(dev,d,p,args=args),p)
        dev.set_live()
    for token in (0xc201e830,0xc201e768):
        r.put32(dev,0xc201e680,token)
        dev.frame(d,False,pixels=p.tobytes())
        dev.set_live()
    # Non-shooting context, with incomplete page contents.
    enter(dev)
    for y,b,x,w in [(280,424,0,720),(58,146,32,106)]:
        empty=gradient.copy()
        empty[y:b,x:x+w]=0xffeeeeee
        dev.frame(d,False,pixels=empty.tobytes())
    dev.set_live()
    print('PASS DISP info dark, transparent, graded, no dividers, auxiliary LCD, wrong channels, partial pages, grip',d)

def main():
    dev=r.Device(replay.BASE)
    dev.m.mem_map(STACK,4096,r.uc.UC_PROT_READ)
    verify(dev.call(r.api[3])==1,'boot')
    for d in (1,2):
        for vid in (False,True):
            for kind in (0,1,2,0):
                dev.set_live()
                p=sample(vid,kind)
                r.put32(dev,0xc24dc3dc,kind+1)
                v=view(dev,d,p)
                if not vid:
                    verify(np.array_equal(v[164:212,8:89],p[129:177,5:86]),'photo touch')
                    verify(np.array_equal(v[113:161,412:472],p[128:176,655:715]),'photo i')
                    verify(v[654,164]==0xffeeeeee,'photo aperture')
                else:
                    verify(np.array_equal(v[164:214,8:90],p[128:178,5:87]),'video touch')
                    verify(np.array_equal(v[113:162,412:472],p[127:176,657:717]),'video i')
                    verify(np.array_equal(v[602:639,340:472],p[354:391,4:136]),'levels')
                    verify(np.array_equal(v[60:97,244:472],p[46:83,490:718]),'movie spec')
                raw=np.rot90(v,-1 if d==1 else 1)
                verify(np.array_equal(raw[125:356,245:466],p[125:356,245:466]),'level/AF altered')
                verify((v==0xffdddddd).sum()==42,'lost EV minus')
                if kind==1:
                    x,y=(424,594) if vid else (472,646)
                    verify(np.array_equal(v[y-102:y,x-200:x],p[272:374,474:674]),'histogram')
                    verify((v==0x65000000).sum()==(p==0x65000000).sum(),'histogram copies')
                if kind==2:verify(np.array_equal(raw[125:356,245:476],p[125:356,245:476]),'level')
                dev.frame(0,False,pixels=p.tobytes())
            print('PASS DISP minimal, histogram, level, EV, i/touch, portrait and landscape, video',vid,'grip',d)
        dev.set_live()
        p=info()
        v=view(dev,d,p)
        check_info(v,p)
        verify(r.struct.unpack('<I',dev.m.mem_read(dev.base+0x3ee8,4))[0]==89,'info submitted')
        info_variants(dev,d,p)
        if '--render' in sys.argv and d==1:
            Image.fromarray(v.copy().view('u1').reshape(720,480,4)).save('info-sim.png')
        dev.frame(0,False,pixels=p.tobytes())
        dev.frame(d,False,args=(1,4,0),pixels=p.tobytes())
        print('PASS DISP photo information, mode/time/F/ISO/count/EV and 12 native cells, grip',d)
def before(path):
    raw=r.Path(path).read_bytes()
    verify(r.hashlib.sha256(raw).hexdigest()=='38f836605e55cb39db596d93e156d5a336d5e0dcc731d2ae7719843d47136654','baseline')
    saved=r.body,r.api
    r.body,r.api=r.packet(raw)
    try:
        dev=r.Device(replay.BASE)
        verify(dev.call(r.api[3])==1,'baseline boot')
        r.put32(dev,0xc2023884,12<<16)
        r.put32(dev,0xc20235f4,12)
        r.put32(dev,0xc201e680,0)
        dev.frame(1,False,pixels=menu(5,280,0xff888888).tobytes())
        dev.set_live()
        dev.frame(1,pixels=movie()[0].tobytes())
        r.put32(dev,0xc201e680,0)
        dev.frame(1,False,args=(1,1,1),pixels=menu(5,280,0xff888888).tobytes())
        dev.frame(1,False,pixels=menu(5,264,0xff888888).tobytes())
        q=menu(5,280,0xff888888)
        q[352:354]=0
        dev.frame(1,False,pixels=q.tobytes())
        print('Reproduced v0.3.16 unrotated i on synthetic movie cold start / secondary / shifted / partial grid. Real cause unconfirmed.')
    finally:
        r.body,r.api=saved

if __name__=='__main__':
    if '--before' in sys.argv:before(sys.argv[sys.argv.index('--before')+1])
    main()
