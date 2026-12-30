"""Run real module binaries against simulated LCD menu/context transitions."""
from imenu import r,verify,menu,enter,replay,movie,STACK,np

ROOT=0xc201e680
ALT=0xc0421000  # Intentionally unmapped. Never a pixel source.
def device(direction,video,prime=True):
    dev=r.Device(replay.BASE)
    expect=replay.reader(dev,menu_only=True)
    dev.m.mem_map(STACK,4096,r.uc.UC_PROT_READ)
    verify(dev.call(r.api[3])==1,'boot')
    idle=(movie()[0] if video else r.fixture()[0]).tobytes()
    if prime:
        dev.frame(direction,pixels=idle)
        expect(200)
    return dev,expect,idle

panel=menu(5,280,0xff999999).tobytes()
for video in (False,True):
    for d in (1,2):
        dev,expect,idle=device(d,video)
        enter(dev)
        r.root_menu(dev,video)
        expected=dev.frame(d,pixels=panel)
        expect(295)
        for root in (0,ALT):
            dev,expect,idle=device(d,video)
            if video:enter(dev)
            r.put32(dev,ROOT,root)
            r.root_menu(dev,video)
            actual=dev.frame(d,pixels=panel)
            verify(expected==actual,'different pixels on same menu')
            expect(295)
            for j in range(12):
                p=menu(j,280,0x99000000,0x11000000)
                out=dev.frame(d,pixels=p.tobytes())
                view=np.rot90(np.frombuffer(out,'<u4').reshape(480,720),1 if d==1 else -1)
                for idx in range(12):
                    x,y=120*(idx%6),280+72*(idx//6)
                    u,v=120*(idx%4),438+72*(idx//4)
                    verify(np.array_equal(view[v:v+72,u:u+120],p[y:y+72,x:x+120]),'tile')
                verify(dev.m.mem_read(r.SOURCE,r.N)==p.tobytes(),'source changed')
            dev.set_live()
            dev.frame(d,pixels=idle)
            expect(295)
            dev.frame(0,False,pixels=panel)
        print('PASS i menu, 12 highlights, return, contexts null/alternate, video',video,'direction',d)

for token,code in [(0xc201e830,57),(0xc201e768,56),(1,58),(0xffffffff,58)]:
    dev,expect,idle=device(1,True)
    r.put32(dev,ROOT,token)
    dev.frame(1,False,pixels=panel)
    verify(dev.calls==[r.GPU],'non-LCD service')
    expect(200+code)
for token in (0,ALT):
    dev,expect,idle=device(1,False,False)
    r.put32(dev,ROOT,token)
    dev.frame(1,False,pixels=panel)
    verify(dev.calls==[r.GPU],'no portrait yet')
    for address,value,code in [(0xc201d7a0,1,51),(0xc181c778,4,52),(0xc1821394,0,59)]:
        dev,expect,idle=device(1,True)
        r.put32(dev,ROOT,token)
        r.put32(dev,address,value)
        dev.frame(1,False,pixels=panel)
        verify(dev.calls==[r.GPU],'blocked frame')
        expect(200+code)
    dev,expect,idle=device(1,True)
    r.put32(dev,ROOT,token)
    dev.frame(1,False,desc=r.lcd[:16]+[1],pixels=panel)
    expect(241)
    dev.frame(0,False,pixels=panel)
    expect(260)
    for p in [idle, r.fixture()[0].tobytes(),bytes(r.N)]:
        dev.frame(1,False,pixels=p)
        verify(r.CLEAN not in dev.calls,'unrelated UI')
    expect(264 if token else 263)
    for pc in [r.WAIT,r.CLEAN]:
        dev,expect,idle=device(1,True)
        r.put32(dev,ROOT,token)
        def switch(m,addr,n,ctx):
            r.put32(dev,ROOT,r.gates[ROOT])
        r.root_menu(dev,True)
        dev.m.hook_add(r.uc.UC_HOOK_CODE,switch,begin=pc,end=pc)
        dev.frame(1,False,pixels=panel)
        if pc==r.CLEAN:expect(286)
        else:verify(r.CLEAN not in dev.calls,'switched during wait')
print('PASS wrong channels, token changes during wait/clean, invalid selectors, source, event, descriptor, launch, landscape and non-menu frames')
