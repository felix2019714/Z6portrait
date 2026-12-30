"""Direct shutter return from i overlays. Synthetic LCD and RAM.
Pass v0.3.28 Grid.BIN to reproduce the centre-scaled live view.
"""
import sys
from submenu import device, read, menu, chooser, r, np, verify, SLOT, ORIGINAL
from white_balance import panel
from pc_detail import details
from movie import fixture as movie
from disp import sample

SHUTTER, STAGE, EVENT = 0xc1f90df8, 0xc182d78c, 0xc182d7e4
NATIVE, REAR, POOL = 0x1035cb37, 0xc201e6a0, 0xc0420000

def test(d, page, item, old):
    dev=device(page!=1)
    m=dev.m
    def put(a,v):r.put32(dev,a,v)
    def get(a):return int.from_bytes(m.mem_read(a,4),'little')
    pc=item==9 or item==6
    raw=(movie() if page==2 else r.fixture())[0]
    white=raw.copy()
    white[(raw&0xffffff)!=0]=0xffeeeeee
    white[228:254,345:375]=0xff2424ff
    white[230:252,347:373]=0
    m.mem_map(POOL,0x5000)
    put(EVENT,NATIVE)
    # Actual live HUD bindings, including their stock padding.
    hit=POOL+0x4000
    for i,(slot,action,callback) in enumerate(((0xc1827b00,0x048902ac,0x102f8af5),
                                               (0xc1828d90,0x04890236,0x102f8c0d))):
        w=hit+0x140*i
        put(slot,w)
        for off,value in ((0x88,action),(0x8c,callback),(0x48,REAR),(0x28,1),(0x80,1),(0x78,40),(0x7c,0x280028)):
            put(w+off,value)
    def hits():return bytes(m.mem_read(hit,0x280))
    stock=hits()
    def reset():
        dev.set_live()
        r.clear_menu(dev)
        for a in (0xc182e098,0xc182e0a4,STAGE,0xc1829b20,0xc2022aa4,0xc2022a8c,0xc2022aa8,SHUTTER):put(a,0)
    reset()
    normal=read(dev,d,white)
    mapped=hits()
    verify(mapped!=stock,'HUD icons unavailable')
    unmodified=read(dev,d,raw)
    compact=sample(page==2,0)
    focus=read(dev,d,compact)
    grid=menu(5,280,0xff888888)
    def open_page(editor=False):
        reset()
        put(0xc201e680,0)
        put(0xc2023884,(12<<16)|page)
        put(0xc20235f4,12)
        put(0xc182e098,(0xc186db40,0xc186e74c,0xc186e920)[page])
        put(0xc182e0a4,0xc20204f0 if page else 0xc2021ca0)
        put(0xc182e324,255 if page==2 else 5)
        put(0xc182e328,5)
        put(0xc2023af8+8,item<<16)
        read(dev,d,grid)
        verify(get(SLOT)!=ORIGINAL and hits()==stock,'opening i')
        p=panel(3)
        if pc:
            put(STAGE,1<<8)
            put(0xc1829b20,1)
            put(0xc2022a8c,0xc2022870)
            put(0xc2022aa4,POOL)
            put(0xc2022aa8,0xc187ec1c)
            p=chooser(3)
        def child(p):
            v=read(dev,d,p)
            verify(np.array_equal(v[200:520],p[np.arange(480)%3!=1][:,np.arange(720)%3!=1]),'child broken')
            verify(get(SLOT)==ORIGINAL,'root keys on child')
        child(p)
        if pc:verify(get(EVENT)!=NATIVE,'PC did not acquire keys')
        if editor:
            put(STAGE,2<<8)
            p=details(5)
            child(p)
        # The shutter bit can change before the actual pixels. Do not
        # relayout a still visible child as the shooting HUD.
        put(SHUTTER,0x80000000)
        put(0xc201e680,REAR)
        child(p)
    open_page()
    if old:
        v=read(dev,d,white)
        verify(np.array_equal(v[200:520],white[np.arange(480)%3!=1][:,np.arange(720)%3!=1]) and
               not v[:200].any() and not v[520:].any(),'expected shrunken HUD')
        print('Reproduced v0.3.28 480x320 live HUD',page,item,d)
        return
    def check(p,expected):
        v=read(dev,d,p)
        verify(np.array_equal(v,expected),('different HUD after shutter',page,item,d))
        verify(get(EVENT)==NATIVE and get(SLOT)==ORIGINAL,'stale menu keys')
        verify(hits()==mapped,'HUD touch not restored')
    check(white,normal)
    # The menu counts and layout can outlive more than one submission.
    put(SHUTTER,0)
    check(raw,unmodified)
    reset()
    check(white,normal)
    open_page(pc)
    dev.frame(d,False,pixels=bytes(r.N))
    check(compact,focus)
    put(SHUTTER,0)
    check(white,normal)
    open_page()
    put(SHUTTER,0xc0000000)
    if pc:put(STAGE,0) # LCD mirror only
    check(raw,unmodified)
    open_page()
    put(SHUTTER,0)
    check(white,normal)
    open_page()
    dev.switch=r.CLEAN
    dev.frame(d,False,pixels=white.tobytes())
    verify(r.CLEAN in dev.calls and get(EVENT)==NATIVE and hits()==stock,'late output change')
    dev.switch=None
    reset()
    check(white,normal)
    dev.frame(0,False,pixels=white.tobytes())
    verify(hits()==stock,'landscape HUD hits')
    print('PASS i shutter return, held/released/full, compact, repeated, menu keys, HUD touch, output handoff, page',page,'item',item,'grip',d)

if __name__=='__main__':
    old=len(sys.argv)>1
    if old:
        buf=r.Path(sys.argv[1]).read_bytes()
        verify(r.hashlib.sha256(buf).hexdigest()=='cccc0413382478955f7b378d3a9bbd81bcbee39ab90288565bd945ae2f53ad5a','expected v0.3.28')
        r.body,r.api=r.packet(buf)
    for page,item in [(1,9),(1,8),(2,5),(0,8),(0,9),(2,6)]:
        for d in (1,2):test(d,page,item,old)
