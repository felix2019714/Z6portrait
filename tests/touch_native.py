"""Offline integration with the matching local CN image.

Run native pool creation, palette construction, ordered hit-testing and item
lookup. RAM, links, events, drawing and allocation are simulated. No device
access or confirmation of settings.
"""
from imenu import r,verify,enter,menu,STACK,replay
from submenu import chooser
from run import arm,uc,struct,hashlib,sys

image=r.Path(sys.argv[1]).read_bytes()
verify(hashlib.sha256(image).hexdigest()=='e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8','CN file required')
def part(a,n):return image[a-0x10020000:a-0x10020000+n]
R=arm.UC_ARM_REG_R0
pc,lr,sp=arm.UC_ARM_REG_PC,arm.UC_ARM_REG_LR,arm.UC_ARM_REG_SP
pool,widgets,point=0xc0420000,0xc0421000,0xc0423000
page,table,links=pool+512,pool+1024,pool+1280
entries,aux=pool+0x4000,pool+0x6000
native=0x112c3a94

def test(movie, page2=False):
    root_id=2 if page2 else 1-movie
    root_layout=0xc20204f0 if page2 or not movie else 0xc2021ca0
    dev=r.Device(replay.BASE+0x8000*movie)
    m=dev.m
    def put(a,v):r.put32(dev,a,v)
    def get(a):return int.from_bytes(m.mem_read(a,4),'little')
    for a in [0x100ce000,0x10163000,0x10170000,0x1030f000,0x10386000,0x103d8000,0x103db000,
              0x103dc000,0x103de000,0x103df000,0x103fd000,0x103fe000,0x103ff000,0x103e0000,0x103e1000,
              0x103e2000,0x103e4000,0x10401000,0x1046c000,0x104bf000,0x112c3000,0x112c7000]:
        m.mem_map(a,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        m.mem_write(a,part(a,4096))
    m.mem_write(0x10164148,part(0x10164148,50))
    m.mem_write(0x101646a6,part(0x101646a6,0x270))
    m.mem_map(pool,0x7000)
    for a in (STACK,0xc180f000,0xc1829000,0xc182c000):m.mem_map(a,4096,uc.UC_PROT_READ)
    m.mem_protect(0xc182d000,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
    m.mem_write(0xc182dfa8,part(0x11ec2d7c,16))
    put(0xc2023884,(12<<16)|root_id)
    put(0xc20235f4,12)
    put(0xc182e098,page)
    if page2:
        put(0xc182e0a4,root_layout)
        put(0xc182e030,82)
        put(0xc182e324,255)
        put(0xc182e328,5)
    put(page+4,table)
    m.mem_write(0xc2023af8,struct.pack('<12H',9,2,11,6,3,0,1,10,7,5,4,8))
    def invoke(addr,*args):
        m.reg_write(sp,0x400fc0)
        m.reg_write(lr,r.END|1)
        for i,val in enumerate(args):
            if i<4:m.reg_write(R+i,val)
            else:put(0x400fc0+(i-4)*4,val)
        try:m.emu_start(addr|1,r.END,count=30000)
        except uc.UcError:
            print(hex(m.reg_read(pc)),hex(m.reg_read(lr)))
            raise
        verify(m.reg_read(pc)==r.END and m.reg_read(sp)==0x400fc0,'native return')
        return m.reg_read(R)

    # Let the native initializer set all pool bounds. The v0.3.20 test
    # modeled 19 entries and missed a rejection of the actual 1340-entry pool.
    def allocate(m,a,size,_):
        n=m.reg_read(R)
        m.reg_write(R,{16:pool,1340*4:entries,140*28:aux}[n])
        m.reg_write(pc,(a+size)|1)
    def zero(m,a,size,_):
        m.mem_write(m.reg_read(R),bytes(m.reg_read(R+1)))
        m.reg_write(pc,m.reg_read(lr))
    hooks=[m.hook_add(uc.UC_HOOK_CODE,allocate,begin=a,end=a)
           for a in (0x103ffb1e,0x103ffb38,0x103ffb50)]
    hooks.append(m.hook_add(uc.UC_HOOK_CODE,zero,begin=0x10170f2c,end=0x10170f2c))
    put(0xc182e0ac,invoke(0x103ffb18))
    for h in hooks:m.hook_del(h)
    verify(get(0xc182e0ac)==pool and get(pool)==(140<<16)+1340 and
           get(pool+4)==1200 and get(pool+8)==entries,'native pool')
    first=entries+4*1200
    # Supply 12 descriptors and run the native palette loop, including
    # bucket selection. Mock the display services and child icon rendering.
    slots=[widgets+0x140*((i*7)%12) for i in range(12)]
    ids=[110+(i*5)%12 for i in range(12)]
    for i in range(12):
        meta=pool+2048+i*64
        put(table+8*(i+1),meta-24)
        put(meta-20,meta)
        put(meta+12,native+8*i)
        put(meta+16,native+8*i)
    made=[]
    def service(m,a,size,_):
        value=0
        if a==0x10170f80:
            m.mem_write(m.reg_read(R),bytes(m.mem_read(m.reg_read(R+1),m.reg_read(R+2))))
        elif a==0x103ffa90:
            verify(m.reg_read(R)==1,'unexpected bucket')
            value=slots[len(made)]
            made.append(value)
        elif a==0x103dfed2:value=ids[len(made)-1]
        elif a==0x1030f662:value=14 if movie else 3
        m.reg_write(R,value)
        m.reg_write(pc,m.reg_read(lr))
    def construct(addr,*args):
        hooks=[m.hook_add(uc.UC_HOOK_CODE,service,begin=a,end=a) for a in
               (0x10170f80,0x103dfed2,0x103d816c,0x103d8a62,0x103fe08e,0x103fe084,
                0x1030f662,0x10401c00,0x103ffa90,0x103de09a,0x103fdb6e)]
        try:invoke(addr,*args)
        finally:
            for h in hooks:m.hook_del(h)
    construct(0x103de18c,1,2)
    verify(made==slots and invoke(0x103ffb66,pool,1)==12,'native bucket length')
    for i,w in enumerate(slots):
        verify(get(first+4*i)==w and get(w)==ids[i],'native slot')
        verify(get(w+0x8c)==0x103dc189 and get(w+0x80)==1,'native touch setup')
    def link(items):
        put(links+4,links+16)
        put(links+8,len(items))
        for i,w in enumerate(items):
            node=links+16+12*i
            put(node,node+12 if i+1<len(items) else links+16)
            put(node+8,w)
    link(slots)
    original=m.mem_read(widgets,4096)
    verify(dev.call(r.api[3])==1,'boot')
    enter(dev)
    put(0xc201e680,0)
    panel=menu(5,280,0xff888888).tobytes()
    def frame(d):dev.frame(d,bool(d),pixels=panel)
    def hit(x,y):
        m.mem_write(point,struct.pack('<hh',x,y))
        return invoke(0x104bfa36,links,point)
    def check(x,y,expected):
        found=hit(x,y)
        verify(found==(0 if expected is None else slots[expected]),(movie,x,y,hex(found),expected))
        if found:
            put(point+8,0xff)
            invoke(0x103dc044,found,point+4)
            verify(get(point+8)==expected,'wrong native menu index')
    for i in range(12):check(i%6*120+60,280+i//6*72+36,i)
    print('PASS native pool, 1200+140 slots, palette construction and landscape hit order',movie)
    for addr,val in [(pool,15),(pool+4,1199),(first+44,0),(slots[6]+0x8c,0),
                     (slots[11]+0x78,1),(slots[4]+0x7c,1),(slots[0]+0x84,0),
                     (slots[2]+16,0),(slots[1]+0x74,123),(0xc182e0ac,1)]:
        old=get(addr)
        put(addr,val)
        snapshot=m.mem_read(widgets,4096)
        frame(1)
        verify(snapshot==m.mem_read(widgets,4096),('partial/unknown palette changed',hex(addr)))
        put(addr,old)
    # A deferred navigation count is allowed only if the root layout
    # is confirmed. Test the missing-layout guard separately.
    if page2:put(0xc182e0a4,0)
    for addr in (0xc20235f4,0xc182dfac):
        if page2 and addr==0xc182dfac:put(0xc182e0a4,root_layout)
        old=get(addr)
        put(addr,0)
        dev.call(0x2c5c,r.DESC,1,1,0)
        verify(original==m.mem_read(widgets,4096),'unrelated page/table')
        put(addr,old)
    dev.frame(1,False,args=(1,2,0),pixels=panel)
    verify(original==m.mem_read(widgets,4096),'non LCD')
    for d in [1,2]:
        put(slots[7]+0x80,0)
        frame(d)
        put(slots[7]+0x80,1)
        if movie:dev.frame(d,False,pixels=bytes(r.N))
        def tap(u,v,want):
            x,y=(719-v,u) if d==1 else (v,479-u)
            check(x,y,want)
        tap(420,546,7)
        for i,w in enumerate(slots):
            u,v=(i%4)*120,438+(i//4)*72
            for du,dv in [(60,36),(0,0),(119,71),(0,71),(119,0)]:tap(u+du,v+dv,i)
            verify(m.mem_read(w+16,8)==part(native+8*i,8),'paint changed')
        for y in (437,654):tap(240,y,None)
        put(slots[7]+0x80,0)
        frame(d)
        tap(420,546,None)
        tap(300,546,6)
        put(slots[7]+0x80,1)
        m.mem_write(slots[7]+0x70,part(native+56,8))
        frame(d)
        tap(420,546,7)
    frame(0)
    verify(original==m.mem_read(widgets,4096),'landscape restore')
    # The Picture Control mirror can still exist after returning to the
    # grid.  A following blank submission is not itself a page transition.
    nav,stock_nav=0xc182dfac,0x1046cd75
    blank=bytes(r.N)
    put(0xc182e0a4,root_layout)
    def centres(d):
        for i in range(12):
            u,v=(i%4)*120+60,474+(i//4)*72
            x,y=(719-v,u) if d==1 else (v,479-u)
            check(x,y,i)
    for d in (1,2):
        put(0xc2022a8c,0xc2022870)
        put(0xc2022aa4,point+64)
        put(0xc2022aa8,0xc187ec34 if movie else 0xc187ec1c)
        frame(d)
        centres(d)
        dev.frame(d,False,args=(1,1,1),pixels=blank)
        centres(d)
        verify(get(nav)!=stock_nav,'stale Picture Control mirror unbound the grid')
        labels=menu(5,280,0xff888888)
        labels[280:425]=0
        dev.frame(d,False,args=(1,1,1),pixels=labels.tobytes())
        centres(d)
        verify(get(nav)!=stock_nav,'caption overlay unbound the grid')
        for addr in (0xc2022a8c,0xc2022aa4,0xc2022aa8):put(addr,0)
        # Rebuild the native hit rectangles after drawing, before the
        # blank primary pass. Retaining only the callback is insufficient.
        for i,w in enumerate(slots):m.mem_write(w+0x70,part(native+8*i,8))
        dev.frame(d,False,pixels=blank)
        centres(d)
        frame(0)
        verify(get(nav)==stock_nav and original==m.mem_read(widgets,4096),
               'landscape release after blank primary')
        # An identified palette with all twelve native widgets can accept
        # taps before the direction dispatcher is ready. No second visible
        # grid frame should be needed when the navigation count catches up.
        put(0xc20235f4,0)
        frame(d)
        verify(get(nav)==stock_nav,'direction dispatcher installed too early')
        centres(d)
        put(0xc20235f4,12)
        dev.frame(d,False,pixels=blank)
        centres(d)
        verify(get(nav)!=stock_nav,'late navigation was not registered')
        frame(0)
        verify(get(nav)==stock_nav and original==m.mem_read(widgets,4096),
               'late navigation or touch survived landscape')
    if not page2:put(0xc182e0a4,0)
    print('PASS both grips, stale Picture Control mirror, rebuilt grid on blank primary, late navigation and release',movie)
    frame(1)
    put(first+44,0)
    frame(0)
    for i in range(11):
        verify(m.mem_read(slots[i]+0x70,8)==part(native+8*i,8),'partial rebuild release')
    put(first+44,slots[11])
    m.mem_write(slots[11]+0x70,part(native+8*11,8))
    frame(1)
    put(0xc181c778,4)
    dev.frame(1,False,args=(1,4,0),pixels=panel)
    verify(original==m.mem_read(widgets,4096),'EVF release')
    put(0xc181c778,1)
    for i in range(12):check(i%6*120+60,280+i//6*72+36,i)
    frame(1)
    put(0xc20235f4,0)
    put(0xc182e0a4,0)
    dev.set_live()
    dev.frame(1,pixels=r.fixture()[0].tobytes())
    verify(original==m.mem_read(widgets,4096),'menu close restore')
    print('PASS', 'movie' if movie else 'photo','both grips, 12 centres and all corners, outside, rebuild, restore, negative guards')
    # Reuse the pool for a second page, preserving inactive root entries.
    # The native child loop chooses the second rectangle of each descriptor.
    enter(dev)
    put(0xc201e680,0)
    put(0xc20235f4,12)
    if page2:put(0xc182e0a4,root_layout)
    frame(1)
    subtable=pool+3200
    buttons=[widgets+4096+0x140*i for i in range(3)]
    slots.extend(buttons)
    ids.extend([211,209,213])
    def child_state():
        put(0xc2023884,(3<<16)|3)
        put(0xc20235f4,3)
        put(0xc182dfa4,1)
        put(0xc182e0a4,0xc2021d68 if root_id==0 else 0xc2020680)
        put(0xc181f930,0)
        put(page+4,subtable)
        link(buttons)
    child_state()
    for i in range(3):
        meta=pool+3500+i*64
        put(subtable+8*(i+1),meta-24)
        put(meta-20,meta)
        put(meta+4,pool+3800+i*20)
        put(pool+3804+i*20,6)
        put(meta+12,0x112c3c24+8*i)
        put(meta+16,0x112c3c0c+8*i)
    construct(0x103dc310)
    verify(made==slots and invoke(0x103ffb66,pool,1)==15,'native child bucket')
    snapshot=m.mem_read(widgets+4096,4096)
    for i,w in enumerate(buttons):
        verify(m.mem_read(w+16,8)==part(0x112c3c0c+8*i,8),'child bounds')
        verify(get(w+0x88)==0x058302ac,'native child event class')
    panel2=chooser(1,3).tobytes()
    for d in (1,2):
        # The previous root direction-table entry can be unavailable
        # while the child already has validated native touch controls.
        saved=get(0xc182dfb4)
        put(0xc182dfb4,0)
        dev.frame(d,pixels=panel2,args=(1,1,movie))
        put(0xc182dfb4,saved)
        verify(original==m.mem_read(widgets,4096),'inactive parent remapped')
        verify(m.mem_read(buttons[1]+0x70,8)!=m.mem_read(buttons[1]+16,8),
               'child depends on root direction-table entry')
        # The native UI can reconstruct the options between the visible
        # overlay and a blank pass. Rebind only on the same session.
        m.mem_write(buttons[1]+0x70,bytes(m.mem_read(buttons[1]+16,8)))
        dev.frame(d,False,pixels=bytes(r.N))
        def press(u,v,w):
            x,y=(719-v,u) if d==1 else (v,479-u)
            verify(hit(x,y)==w,('child hit',d,x,y,hex(w)))
            if w:
                put(point+8,0xff)
                invoke(0x103dc044,w,point+4)
                verify(get(point+8)==buttons.index(w),'wrong child index')
        for i,w in enumerate(buttons):
            left,top,right,bottom=struct.unpack('<4h',part(0x112c3c0c+8*i,8))
            # Independent pixel reference matches the displayed samples.
            xs=[x for x in range(480) if left<=round_sample(x)<=right]
            ys=[200+y for y in range(320) if top<=round_sample(y)<=bottom]
            for x in (xs[0],xs[-1],xs[len(xs)//2]):
                for y in (ys[0],ys[-1],ys[len(ys)//2]):press(x,y,w)
            press(xs[0]-1,ys[0],0)
            press(xs[-1]+1,ys[0],0)
            press(xs[0],ys[0]-1,0)
            press(xs[0],ys[-1]+1,0)
            press(xs[0],199,0)
            press(xs[0],520,0)
        put(buttons[1]+0x80,0)
        press(240,453,0)
        put(buttons[1]+0x80,1)
        put(0xc20235f4,2)
        dev.frame(d,False,pixels=panel2)
        verify(snapshot==m.mem_read(widgets+4096,4096),'stale page hit areas')
        child_state()
        dev.frame(d,pixels=panel2)
        press(240,453,buttons[1])
        if d==1:
            put(0xc2023884,(12<<16)|root_id)
            put(0xc20235f4,12)
            put(0xc182dfa4,0)
            put(0xc182e0a4,root_layout)
            put(page+4,table)
            link(slots[:12])
            frame(d)
            check(719-474,60,0)
            verify(snapshot==m.mem_read(widgets+4096,4096),'return to grid')
            child_state()
        else:
            dev.frame(0,False,pixels=panel2)
            verify(snapshot==m.mem_read(widgets+4096,4096),'child restore')
            verify(original==m.mem_read(widgets,4096),'parent restore')
            for i,w in enumerate(buttons):verify(hit(240+120*i,380)==w,'landscape child')
            dev.frame(d,pixels=panel2)
            press(240,453,buttons[1])
            dev.frame(0,False,pixels=panel2)
            verify(snapshot==m.mem_read(widgets+4096,4096),'second landscape release')
    print('PASS three native child widgets and indices, edges, gaps, disabled, stale page, blank movie layer, partial rebuild, EVF, parent/landscape restore',movie)

def round_sample(x):
    return (x//2)*3+(2 if x%2 else 0)
for movie in (0,1):test(movie)
test(1,True)
print('PASS video page 2 native grid and child hit checks')
