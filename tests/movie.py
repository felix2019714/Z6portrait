"""Run the actual card module on synthetic movie OSD layers (no camera access)."""
import run as r
import replay
from run import np,verify

# Sample sizes and independent expected positions, including the old seams.
# Rectangles are filled asymmetrically so mirroring, clipping and overlap fail.
common = dict(
    mode=(4,4,36,35), meter=(4,439,40,31), still=(595,438,80,32),
    wb=(590,5,64,32), touch=(5,128,82,50), info=(657,127,60,49),
    vr=(4,194,38,27), evr=(4,230,38,36), wind=(4,272,110,34),
    mic=(6,313,49,31), lr=(4,354,132,37), battery=(3,399,56,25),
    spec=(490,46,228,37), speed=(130,427,126,50), f=(268,427,104,50),
    bias=(409,442,25,26), iso=(438,427,152,50))
idle = dict(fx=(678,5,39,31), af=(285,6,47,32), area=(355,4,47,36),
            dl=(422,5,58,36), pt=(505,5,63,32))
pos = dict(wb=(8,113),touch=(8,164),info=(412,113),vr=(423,180),
           evr=(423,225),wind=(108,602),mic=(8,242),lr=(340,602),
           spec=(244,60),speed=(8,654),f=(158,654),bias=(278,665),
           iso=(320,654),dl=(8,60),pt=(8,602),rec=(8,492))

def fixture(rec=False,step=0,quiet=False):
    p=np.zeros((480,720),'<u4')
    fields={**common}
    if not rec: fields.update(idle)
    else: fields['rec']=(88,7,82,30)
    if quiet:
        for k in ('evr','lr','wind','mic'):fields.pop(k)
    for i,(key,(x,y,w,h)) in enumerate(fields.items()):
        t=p[y:y+h,x:x+w]
        t[:]=0xffeeee90+i
        t[0,:5]=0xff999999
        if key=='lr':
            t[:]=0
            for j in (0,20):
                t[j:j+17,:14]=0xffffffff
                for k in range(14):
                    t[j:j+17,22+8*k:28+8*k]=0xff38ef20 if k<(step+j)%14 else 0xff858585
        if key=='spec':
            t[:,71:76]=0
            t[3:-3,-35:-15]=0xffdadad0+step
        if key=='rec':
            t[:,:32]=0
            v,u=np.mgrid[:30,:32]
            t[:,:32][(u-14.5)**2+(v-14.5)**2<15**2]=0xff1515ff
        if key=='battery':t[:]=0xffffffff
    p[174:276,350:449]=0xff1313ee
    p[176:274,352:447]=0
    return p,fields

def check(dev,expect,d,rec,step,quiet):
    p,fields=fixture(rec,step,quiet)
    raw=p.tobytes()
    out=dev.frame(d,pixels=raw)
    expect(93+d)
    verify(dev.m.mem_read(r.SOURCE,r.N)==raw,'source changed')
    b=np.frombuffer(out,'<u4').reshape(480,720)
    verify(np.array_equal(b[150:310,320:458],p[150:310,320:458]),'central AF moved')
    screen=np.rot90(b,1 if d==1 else -1)
    for key,(u,v) in pos.items():
        if key not in fields:continue
        x,y,w,h=fields[key]
        verify(np.array_equal(screen[v:v+h,u:u+w],p[y:y+h,x:x+w]),(key,d,rec,step))
    verify(np.all(screen[547:576,8:72]==0xffffffff),'battery scale')
    verify(np.count_nonzero(screen)==np.count_nonzero(p)-56*25+64*29,'missing or repeated pixels')
    verify(not screen[207:225,410:].any(),'fragment under VR')
    if not rec:verify(not screen[492:545,:148].any(),'stale REC')
    if quiet:
        verify(not screen[225:269,410:].any(),'stale eVR')
        verify(not screen[600:650,100:].any(),'stale audio')
    return screen

def suite():
    dev=r.Device(replay.BASE);expect=replay.reader(dev)
    verify(dev.call(r.api[3])==1,'boot')
    for d in (1,2):
        dev.frame(0,False,pixels=fixture()[0].tobytes());expect(10)
        for i in range(6):
            check(dev,expect,d,i in (1,2,3,4),i,i in (3,5))
        dev.frame(d,pixels=r.fixture()[0].tobytes());expect(90+d)
        print('PASS movie standby / REC / changing time and stereo levels / mute / stop / photo',d)
    p=fixture()[0]
    p[:44]|=0x30000000
    p[416:]|=0x30000000
    dev.frame(1,pixels=p.tobytes());expect(94)
    dev.frame(2,False,args=(1,4,0),pixels=p.tobytes())
    dev.switch=r.CLEAN
    dev.frame(1,False,pixels=p.tobytes());expect(51)
    print('PASS movie shaded bars, EVF passthrough, LCD handoff. ARM emulation only.')

if __name__=='__main__':suite()
