"""Check live-view icons against the local CN widget setup and hit test.

The icon configuration, computed touch padding and point tests come from
the matching image. Allocation, LCD contents and input points are simulated.
Nothing is sent to a device and no shooting or setting action runs.
"""
import hashlib,struct,sys
import run as r
from run import arm,uc,verify
from movie import fixture as movie_frame
from replay import BASE

image=r.Path(sys.argv[1]).read_bytes()
verify(hashlib.sha256(image).hexdigest()=='e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8','CN file required')
def part(a,n):return image[a-0x10020000:a-0x10020000+n]
R,pc,lr,sp=arm.UC_ARM_REG_R0,arm.UC_ARM_REG_PC,arm.UC_ARM_REG_LR,arm.UC_ARM_REG_SP
root=0xc201e6a0
slots=(0xc1827b00,0xc1828d90)
boxes=((8,164,87,211),(412,113,471,160))
stock=((2,128,82,176),(660,128,718,176))
point=0xc0420400

def test(movie):
    dev=r.Device(BASE+0x8000*movie)
    m=dev.m
    def put(a,v):r.put32(dev,a,v)
    def get(a):return int.from_bytes(m.mem_read(a,4),'little')
    def ensure_page(a):
        if not any(start<=a<=end for start,end,_ in m.mem_regions()):
            m.mem_map(a,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
    for a in (0x10163000,0x10170000,0x102f5000,0x102f8000,0x10387000,0x103fc000,
              0x103fd000,0x103fe000,0x1048c000,0x104bf000,0x104ed000,0x10651000):
        ensure_page(a)
        m.mem_write(a,part(a,4096))
    m.mem_write(0x10164148,part(0x10164148,50))
    for a in (0xc180f000,0xc1823000,0xc1827000,0xc1828000):ensure_page(a)
    m.mem_map(0xc0420000,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
    m.mem_protect(0xc201e000,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
    for a in (0xc1827000,0xc1828000):
        m.mem_write(a,part(a-0xc182dfa8+0x11ec2d7c,4096))
    put(0xc201d7fc,movie)
    put(root+0x4c,0x102973bf)
    widgets=[0xc0420000,0xc0420200]
    def invoke(a,*args):
        m.reg_write(sp,0x401000)
        m.reg_write(lr,r.END|1)
        for i,v in enumerate(args):m.reg_write(R+i,v)
        m.emu_start(a|1,r.END,count=5000)
        verify(m.reg_read(pc)==r.END and m.reg_read(sp)==0x401000,'native return')
        return m.reg_read(R)
    def copy(m,a,size,_):
        m.mem_write(m.reg_read(R),bytes(m.mem_read(m.reg_read(R+1),m.reg_read(R+2))))
        m.reg_write(pc,m.reg_read(lr))
    m.hook_add(uc.UC_HOOK_CODE,copy,begin=0x10170f80,end=0x10170f80)
    for i,index in enumerate((0x29,0x3a)):
        group=get(0x106515c0+index*4)
        entry=get(group+0x2c)
        verify(get(group+0x28)==2 and entry+0x24==slots[i],'LCD icon descriptor')
        m.mem_write(entry+1,bytes([1]))
        put(entry+0x24,widgets[i])
        put(widgets[i]+0x48,root)
    def initialize():
        for i,w in enumerate(widgets):
            invoke((0x102f8b26,0x102f8c3c)[i])
            verify(get(w+0x8c)==(0x102f8af5,0x102f8c0d)[i],'native callback')
            verify(get(w+0x88)==(0x048902ac,0x04890236)[i],'native action')
            verify(get(w+0x28)==get(w+0x80)==1,'native enable')
            verify(m.mem_read(w+16,8)==struct.pack('<4h',*stock[i]),'native icon rectangle')
            verify(m.mem_read(w+0x70,16)==struct.pack('<4I',0,0,40,0x280028),'native hit padding')
    def check(x,y,want):
        m.mem_write(point,struct.pack('<hh',x,y))
        got=[i for i,w in enumerate(widgets) if invoke(0x104bf9ba,w,point)]
        verify(got==([] if want is None else [want]),(movie,x,y,got,want))
    verify(dev.call(r.api[3])==1,'boot')
    initialize()
    original=[m.mem_read(w,0x120) for w in widgets]
    def restored():
        for i,w in enumerate(widgets):
            verify(original[i]==m.mem_read(w,0x120),('widget changed',i))
        check(42,152,0)
        check(689,152,1)
        check(122,216,0)
        check(620,216,1)
    restored()
    print('PASS native LCD icon setup, callbacks and padding, movie',movie)
    pixels=(movie_frame() if movie else r.fixture())[0].tobytes()
    dev.frame(1,False,args=(1,2,0),pixels=pixels)
    restored()
    for d in (1,2):
        def tap(u,v,want):
            x,y=(719-v,u) if d==1 else (v,479-u)
            check(x,y,want)
        def portrait():
            view=r.upright(dev.frame(d,pixels=pixels),d)
            for i,(l,t,right,b) in enumerate(boxes):
                x,y=(l+right)//2,(t+b)//2
                verify(view[y,x,3]!=0,'invisible centre')
                for u in (l,x,right):
                    for v in (t,y,b):tap(u,v,i)
                for u,v in ((l-1,y),(right+1,y),(x,t-1),(x,b+1)):tap(u,v,None)
                w=widgets[i]
                now=m.mem_read(w,0x120)
                verify(now[:0x70]+now[0x80:]==original[i][:0x70]+original[i][0x80:],
                       'paint, action or enable modified')
            check(42,152,None)
            check(689,152,None)
        portrait()
        # Native icon refresh can overwrite mapped fields between frames.
        initialize()
        portrait()
        # The LCD compositor can submit another, empty layer after painting
        # the HUD. The hit test must still work before a new HUD is painted.
        blank=bytes(r.N)
        for args in ((1,1,0),(2,1,0),(1,1,1)):
            if args!=(1,1,0):
                # Run the actual native setup, which clears the hit boxes.
                initialize()
                restored()
            dev.frame(d,False,args=args,pixels=blank)
            tap(48,188,0)
            tap(442,137,1)
            check(42,152,None)
            check(689,152,None)
        # A different grip may not inherit mapped icons on a blank layer.
        dev.frame(3-d,False,pixels=blank)
        restored()
        portrait()
        # An opening i palette owns input even before the grid appears.
        put(0xc2023884,(12<<16)|(1-movie))
        put(0xc20235f4,12)
        dev.frame(d,False,pixels=blank)
        restored()
        r.clear_menu(dev)
        dev.frame(d,False,pixels=blank)
        restored()
        portrait()
        # A grip flip without an intervening landscape frame must also
        # replace the previous touch area and release the opposite edge.
        dev.frame(3-d,pixels=pixels)
        for i,(l,t,right,b) in enumerate(boxes):
            u,v=(l+right)//2,(t+b)//2
            tap(u,v,None)
            tap(479-u,719-v,i)
        dev.frame(0,False,pixels=pixels)
        restored()
        put(widgets[0]+0x80,0)
        dev.frame(d,pixels=pixels)
        tap(48,188,None)
        verify(get(widgets[0]+0x80)==0,'disabled icon enabled')
        put(widgets[0]+0x80,1)
        dev.frame(0,False,pixels=pixels)
        restored()
        for offset,value in ((0x8c,0),(0x88,0),(0x48,root+0xc8),(0x78,17),(0x28,0)):
            w=widgets[1]
            was=get(w+offset)
            put(w+offset,value)
            other=m.mem_read(w,0x120)
            dev.frame(d,pixels=pixels)
            verify(other==m.mem_read(w,0x120),('foreign or hidden widget modified',offset))
            put(w+offset,was)
            dev.frame(0,False,pixels=pixels)
            restored()
        portrait()
        put(0xc181c778,0)
        dev.frame(d,False,pixels=pixels)
        restored()
        dev.set_live()
    print('PASS live-view touch and i native hits, both grips, edges, rebuild, blank layers, menu handoff, disabled, foreign callback, restore, movie',movie)

for movie in (0,1):test(movie)
