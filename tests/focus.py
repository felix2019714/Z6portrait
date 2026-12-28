"""Synthetic exposure overlay and two half-press cycles from the reference clip."""
from PIL import Image,ImageDraw,ImageFont
import run as r
import replay
from run import verify, np, sys, ROOT, struct

def font(n):
    try:return ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',n)
    except OSError:return ImageFont.load_default(n)

def compact(counter='r15',color='#ff3724',edge=False):
    panel=Image.new('RGBA',(720,480))
    d=ImageDraw.Draw(panel)
    def label(x,y,s,n):
        d.text((x,y),s,font=font(n),fill='white',anchor='lt')
    for x,w in [(129,128),(266,104),(433,152)]:
        d.rounded_rectangle((x,427,x+w-1,474),3,outline='#ededed',width=2)
    label(139,437,'1/15',33);label(277,437,'F4',34)
    label(441,434,'ISO',15);label(478,436,'500',35)
    label(594,435,'[',31);label(622,435,counter+']',31)
    d.rounded_rectangle((5,440,44,470),3,outline='white',width=3)
    d.ellipse((15,446,34,465),outline='white',width=2)
    d.rounded_rectangle((9,399,62,424),2,outline='white',width=2)
    d.rectangle((5,406,8,417),fill='white')
    label(16,404,'98%',16)
    label(682,226,'+',20);label(674,313,'0',14)
    for i in range(21):
        y=243+8*i
        d.rectangle((690-(i%5==0)*4,y,695,y+2),fill='white')
        if 7<=i<11:d.rectangle((698,y,710,y+2),fill='white')
    d.rectangle((683,416,703,418),fill='white')
    for y in (173,240,307):
        for x in (292,360,428):
            if (x,y)==(360,240):
                d.rectangle((343,223,377,257),outline=color,width=2)
            else:d.rectangle((x-3,y-3,x+3,y+3),fill=color)
    if edge:
        d.rectangle((645,232,668,255),outline=color,width=2)
        d.rectangle((340,8,348,16),fill=color)
    return np.frombuffer(panel.tobytes(),'<u4').reshape(480,720).copy()

def inspect(d,pix,out):
    buf=np.frombuffer(out,'<u4').reshape(480,720)
    upright=np.rot90(buf,1 if d==1 else -1)
    verify(np.array_equal(buf[136:336,260:461],pix[136:336,260:461]),'central AF moved')
    verify(not upright[80:185,110:370].any(),'stale icons')
    markers=np.zeros_like(pix)
    markers[232:256,645:669]=pix[232:256,645:669]
    markers[8:17,340:349]=pix[8:17,340:349]
    keep=np.rot90(markers,1 if d==1 else -1)
    verify(np.array_equal(buf[markers!=0],pix[markers!=0]),'edge or top AF changed')
    for x,w,u in [(129,128,8),(266,104,164),(433,152,320)]:
        active=keep[654:702,u:u+w]
        verify(np.array_equal(upright[654:702,u:u+w],np.where(active,active,pix[427:475,x:x+w])),'bottom control')
    verify(np.array_equal(upright[8:39,8:48],pix[440:471,5:45]),'metering')
    verify(np.count_nonzero(upright[:68,330:])==np.count_nonzero(pix[424:,589:]),'buffer')
    verify(np.count_nonzero(np.where(keep,0,upright)[344:555,400:])==np.count_nonzero(pix[198:424,674:]),'EV scale')
    verify(np.any(upright[547:580,8:80]),'battery')
    return upright

def start():
    dev=r.Device(replay.BASE)
    expect=replay.reader(dev)
    verify(dev.call(r.api[3])==1,'boot')
    return dev,expect

if len(sys.argv)>1:
    saved=r.body,r.api
    raw=r.Path(sys.argv[1]).read_bytes()
    verify(r.hashlib.sha256(raw).hexdigest()=='da34479c0e4c61a821c1e2f5c3fd215ff7d4db26a0af9b2f19b60253f8f3f8d0','baseline')
    r.body,r.api=r.packet(raw)
    dev,expect=start()
    for direction in [1,2]:
        dev.frame(direction,False,pixels=compact().tobytes())
        expect(70+direction)
    print('0.3.7 sparse overlay: stock output G71/G72 reproduced')
    r.body,r.api=saved

dev,expect=start()
normal=r.fixture()[0].tobytes()
display=[]
for d in (1,2):
    # Same device across entry, two successive half-presses and return.
    dev.frame(0,False,pixels=normal);expect(10)
    for i in range(2):
        dev.frame(d,pixels=normal);expect(90+d)
        for j in range(3):
            f=compact(('r15','r14','r13')[j],('#ff3724','#30ff33','#ff3724')[j],j>0)
            r.put32(dev,0xc24dc3dc,i)
            got=dev.frame(d,pixels=f.tobytes())
            expect(30+d)
            verify(dev.m.mem_read(r.SOURCE,r.N)==f.tobytes(),'stock data modified')
            u=inspect(d,f,got)
            if not j and not i:display.append(u.copy())
        dev.set_live()
        dev.frame(d,pixels=normal);expect(90+d)
    dev.frame(0,False,pixels=f.tobytes());expect(10)
    print('PASS two half-press bursts and release, direction',d)
verify(np.array_equal(display[0][:65],display[1][:65]),'direction asymmetry')
verify(np.array_equal(display[0][545:],display[1][545:]),'bottom asymmetry')
f=compact()
for k in (0,1,2):
    g=f.copy();x,w=[(115,147),(262,133),(417,172)][k]
    g[416:,x:x+w]=0
    dev.frame(1,False,pixels=g.tobytes());expect(71)
g=f.copy();g[416:]=0xffffffff
dev.frame(1,False,pixels=g.tobytes());expect(71)
r.put32(dev,0xc24dc3dc,2)
dev.frame(1,False,pixels=f.tobytes());expect(61)
dev.set_live()
dev.m.mem_map(0xc0410000,4096,r.uc.UC_PROT_READ)
r.put32(dev,0xc181f930,0xc0410000);r.put32(dev,0xc0410008,1)
dev.frame(2,False,pixels=f.tobytes());expect(262)
dev.set_live()
dev.frame(2,False,args=(1,4,0),pixels=f.tobytes())
dev.switch=r.CLEAN
dev.frame(2,False,pixels=f.tobytes());expect(262)
verify(int.from_bytes(dev.m.mem_read(replay.BASE+0x3ef0,4),'little')==52,'LCD handoff')
print('PASS sparse negatives, state and page gates, EVF and panel handoff')
im=Image.frombytes('RGBA',(480,720),display[0].tobytes())
board=Image.new('RGB',(480,720),'#16191f')
board.paste(im,(0,0),im)
board.save(ROOT/'focus-panel.png')
print('ARM with simulated services only. No camera test.')

# The video cannot expose the input word, grid state, or LCD backing alpha.
# Exercise hypothetical states against the old and new ARM modules.
LIVE=0xc1f90df8
GRID=0xc24dc3dc
held=0x80000000
shaded=compact()
shaded[416:,:]|=0x40000000
residual=compact(edge=True)
residual[2:13,230:249]=0xffdadada
cases=[('continuous footer',0,shaded),('alternate state',2,compact()),
       ('top residue + state',3,residual)]
if len(sys.argv)>2:
    saved=r.body,r.api
    raw=r.Path(sys.argv[2]).read_bytes()
    verify(r.hashlib.sha256(raw).hexdigest()=='b039546788a8516c2fa5ae108ea22542c97ee3d406e6b74804bb543533a841df','0.3.8')
    r.body,r.api=r.packet(raw)
    dev,expect=start()
    r.put32(dev,LIVE,held)
    for name,mode,f in cases:
        r.put32(dev,GRID,mode)
        for d in (1,2):dev.frame(d,False,pixels=f.tobytes())
        print('0.3.8 simulated stock fallback:',name)
    r.body,r.api=saved
for d in (1,2):
    dev,expect=start()
    rich=r.fixture()[0]
    rich[rich!=0]=0xffeeeeee
    for name,mode,f in cases:
        dev.frame(d,pixels=rich.tobytes())
        r.put32(dev,LIVE,held)
        dev.frame(d,pixels=rich.tobytes())
        r.put32(dev,GRID,mode)
        got=dev.frame(d,pixels=f.tobytes());expect(130+d)
        verify(dev.m.mem_read(r.SOURCE,r.N)==f.tobytes(),'source changed')
        view=np.rot90(np.frombuffer(got,'<u4').reshape(480,720),1 if d==1 else -1)
        for x,w,u in [(129,128,8),(266,104,164),(433,152,320)]:
            check=f[427:475,x:x+w]
            if f is residual:
                # When the edge AF point intersects an exposure control it wins.
                keep=np.zeros_like(f)
                keep[232:256,645:669]=f[232:256,645:669]
                edge=np.rot90(keep,1 if d==1 else -1)[654:702,u:u+w]
                check=np.where(edge,edge,check)
            verify(np.array_equal(view[654:702,u:u+w],check),('exposure',name,d,u))
        verify(np.array_equal(np.frombuffer(got,'<u4').reshape(480,720)[130:350,260:460],f[130:350,260:460]),'AF')
        verify(np.count_nonzero(view[:70,330:]&0xffffff)==np.count_nonzero(f[424:,589:]&0xffffff),'counter')
        dev.set_live()
        dev.frame(d,pixels=rich.tobytes());expect(130+d)
        r.put32(dev,LIVE,0)
        dev.frame(d,pixels=normal);expect(130+d)
        print('PASS 0.3.12 held + release latch',name,d)
dev,expect=start()
r.put32(dev,LIVE,held)
expect(105)
r.put32(dev,LIVE,0);expect(105)
r.put32(dev,LIVE,held)
dev.frame(0,False,pixels=compact().tobytes());expect(110)
dev.frame(1,False,desc=r.lcd[:16]+[1]);expect(140)
dev.frame(1,False,pixels=bytes(r.N));expect(173)
dev.m.mem_map(0xc0410000,4096,r.uc.UC_PROT_READ)
r.put32(dev,0xc181f930,0xc0410000);r.put32(dev,0xc0410008,1)
dev.frame(2,False,pixels=shaded.tobytes());expect(122)
dev.set_live()
dev.frame(2,False,args=(1,4,0),pixels=shaded.tobytes())
dev,expect=start()
r.put32(dev,GRID,2)
for bits in [0,0xc0000000,0x90000000]:
    r.put32(dev,LIVE,bits)
    dev.frame(1,False,pixels=shaded.tobytes());expect(61)
r.put32(dev,LIVE,held)
for i,(x,w) in enumerate([(115,147),(262,133),(417,172)]):
    g=shaded.copy();g[416:,x:x+w]=0x40000000
    dev.frame(1,False,pixels=g.tobytes());expect(173+i)
g=shaded.copy()
g[390:,:80]=0;g[416:,589:]=0
dev.frame(1,False,pixels=g.tobytes());expect(176)
dev.switch=r.CLEAN
dev.frame(1,False,pixels=shaded.tobytes());expect(151)
print('PASS reader-only half signal, landscape, descriptor, menu, EVF, full flags, missing values and panel switch')
