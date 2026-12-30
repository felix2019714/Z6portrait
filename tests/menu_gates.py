"""Check i-only diagnostics after early pass-through. No new LCD sources."""
from imenu import r,verify,menu,enter,replay
def newdev():
    dev=r.Device(replay.BASE)
    expect=replay.reader(dev,menu_only=True)
    verify(dev.call(r.api[3])==1,'boot')
    dev.m.mem_map(0xc0410000,4096,r.uc.UC_PROT_READ)
    dev.frame(1,pixels=r.fixture()[0].tobytes())
    expect(200)
    return dev,expect

page=menu(5,280,0xff888888)
for address,value,code in [(0xc201d7a0,1,51),(0xc181c778,4,52),
                           (0xc201e680,0xc201e830,57),(0xc1821394,0,54)]:
    dev,expect=newdev()
    r.put32(dev,address,value)
    dev.frame(1,False,pixels=page.tobytes())
    expect(200+code)
    dev.set_live()
    dev.frame(1,pixels=r.fixture()[0].tobytes())
    expect(200+code)
for args,code in [((0,1,0),31),((1,1,1),32)]:
    dev,expect=newdev()
    enter(dev)
    dev.frame(1,False,args=args,pixels=page.tobytes())
    expect(200+code)
dev,expect=newdev()
dev.frame(1,False,desc=r.lcd[:16]+[1])
expect(241)
dev,expect=newdev()
page[:80]=0xffffffff
enter(dev)
r.root_menu(dev)
dev.frame(1,pixels=page.tobytes());expect(295)
dev.frame(2,pixels=page.tobytes());expect(295)
print("PASS early panel gates, output handoff, menu-first recognition, retained I codes")
