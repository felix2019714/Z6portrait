"""Compiled module regression tests for the physical i menu. No camera I/O."""
import run as r
import replay
from run import verify, np
from movie import fixture as movie

STACK=0xc0410000
def start():
    dev=r.Device(replay.BASE)
    expect=replay.reader(dev)
    verify(dev.call(r.api[3])==1,'boot')
    dev.m.mem_map(STACK,4096,r.uc.UC_PROT_READ)
    return dev,expect

def menu(selected,origin,edge,back=0,wide=False):
    p=np.full((480,720),back,dtype='<u4')
    p[origin-48:origin-12,280:440]=0xffeeeeee
    if wide:p[origin-43:origin-18,70:650]=0xffeeeeee
    p[origin+151:origin+182,465:700]=0xffeeeeee
    for i in range(12):
        x=120*(i%6);y=origin+72*(i//6)
        if selected==i:p[y+2:y+70,x+2:x+118]=0xff11cefe
        p[y+20:y+54,x+18:x+99]=0xffcacaca+i if i!=selected else 0xff121212
        p[y+20:y+26,x+18:x+23]=0xff373737
    for y in range(origin,origin+145,72):p[y:y+2,:]=edge
    for x in range(0,720,120):p[origin:origin+145,x:x+2]=edge
    return p

def enter(dev):
    r.put32(dev,0xc181f930,STACK)
    r.put32(dev,STACK+8,1)

def run():
    for d in [1,2]:
        dev,expect=start()
        for index in range(12):
            dev.set_live()
            standby=movie()[0] if index%2 else r.fixture()[0]
            dev.frame(d,pixels=standby.tobytes())
            if index:expect(295)
            else:expect(90+d)
            origin=[280,275,286][index%3]
            edge=[0xff646464,0x14000000,0xffdddddd][index%3]
            panel=menu(index,origin,edge,0x22000000,index==10)
            if index in (1,4):panel[4:36,50:90]=0xffffffff
            if index!=6:enter(dev)
            r.root_menu(dev,index%2)
            before=panel.tobytes()
            data=dev.frame(d,pixels=before)
            view=np.rot90(np.frombuffer(data,'<u4').reshape(480,720),1 if d==1 else -1)
            expect(295)
            verify(dev.m.mem_read(r.SOURCE,r.N)==before,'source changed')
            for i in range(12):
                x,y=(i%6)*120,origin+72*(i//6)
                u,v=(i%4)*120,438+72*(i//4)
                verify(np.array_equal(view[v:v+72,u:u+120],panel[y:y+72,x:x+120]),('cell',i,index,d))
            verify(view[382,240]==0xffeeeeee and view[665,240]==0xffeeeeee,'title or footer')
            verify(view[10,220]==0x22000000,'background')
        dev.set_live()
        dev.frame(d,pixels=standby.tobytes());expect(295)
        dev.frame(0,False,pixels=panel.tobytes())
        dev.frame(d,False,args=(1,4,0),pixels=panel.tobytes())
        print('PASS i menu: all 12 selections, photo and movie, shifted/dim/alpha-only borders, title, footer, return and reader',d)

    dev,expect=start()
    enter(dev)
    p=menu(2,280,0xff888888)
    dev.frame(0,False,pixels=p.tobytes());expect(210)
    dev.frame(1,False,desc=r.lcd[:16]+[1]);expect(240)
    dev.frame(1,False,pixels=bytes(r.N));expect(261)
    noise=np.random.default_rng(2).integers(0,2**32,(480,720),dtype='<u4')
    dev.frame(1,False,pixels=noise.tobytes())
    q=p.copy();q[282:352]=0;q[354:424]=0
    dev.frame(1,False,pixels=q.tobytes());expect(271)
    q=p.copy()
    for i in range(12):
        x=120*(i%6);y=280+72*(i//6)
        q[y+2:y+72,x+2:x+120]=0
    dev.frame(1,False,pixels=q.tobytes());expect(275)
    r.root_menu(dev)
    dev.switch=r.CLEAN
    dev.frame(1,False,pixels=p.tobytes());expect(286)
    dev.switch=None;dev.set_live()
    dev.frame(1,pixels=r.fixture()[0].tobytes());expect(286)
    print('PASS i diagnostic retention, noise, empty table, missing columns, output change, landscape and EVF')
if __name__=='__main__':run()
