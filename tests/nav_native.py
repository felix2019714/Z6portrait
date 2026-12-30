"""Local integration check. Requires the matching user's CN image. No hardware I/O.
Run stock Thumb callsites, dispatch, selection getter, flags and setter against
synthetic menu RAM. Stop at the external refresh routine, then check Grid drawing
with a synthetic frame keyed by the cursor the native setter actually committed.
"""
from imenu import r,verify,enter,menu,np,STACK,movie,replay
from run import arm,uc
import hashlib,sys
image=r.Path(sys.argv[1]).read_bytes()
verify(hashlib.sha256(image).hexdigest()=='e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8','CN file required')
def part(a,n):return image[a-0x10020000:a-0x10020000+n]
table,orig,shared,cursor=0xc182dfac,0x1046cd75,0xc182e32c,0xc20235f8
pages=[0x1038a000,0x1040f000,0x10410000,0x1046c000,0x103e0000,0x10303000,0x1048c000,0x112c2000,0x112cc000]
entries=[(0x1038a196,0x1038a1be,0x1038a048,0x1038a158),
         (0x1040fe38,0x1040fe60,0x1040fd5c,0x1040fe1e)]
pc,lr,sp=arm.UC_ARM_REG_PC,arm.UC_ARM_REG_LR,arm.UC_ARM_REG_SP
# Physical body U D L R. Independent expected screen delta (column,row).
cases=[(0x1038a1a4,0x1038a1fa,0x1038a05a,0x1038a168),
       (0x1040fe46,0x1040fe92,0x1040fd6a,0x1040fe2a)]
delta=[(-1,0),(1,0),(0,1),(0,-1)]
def test(page,d):
    # The two shooting palettes use the same input handler but separate
    # cursor storage. The other twelve-slot palette has a second route.
    video=page!=1
    route=int(page==0)
    cur=0xc182e328 if page==2 else 0xc182e324
    dev=r.Device(replay.BASE+0x8000*page+0x20000*d)
    m=dev.m
    def put(a,v):r.put32(dev,a,v)
    def get(a):return int.from_bytes(m.mem_read(a,4),'little')
    for a in pages:
        m.mem_map(a,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        m.mem_write(a,part(a,4096))
    for a in [0xc182d000,0xc182e000,0xc2023000]:
        m.mem_protect(a,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
    m.mem_map(0xc1829000,4096,uc.UC_PROT_READ)
    m.mem_map(0xc182c000,4096,uc.UC_PROT_READ)
    # Custom menu order. Verify that the native confirmation handler reads
    # the assigned item at the new index, stopping before any setting action.
    order=[9,2,11,6,3,0,1,10,7,5,4,8]
    if page==2:
        order=[5,17,6,0,1,23,10,13,4,14,7,9]
        # One native id for the shooting selector, another for the
        # palette renderer. Read the stock mapping table in the CN file.
        def mapped(base,key):
            number,value=r.struct.unpack('<II',part(base+8*key,8))
            verify(number==key,'unexpected native key')
            return value
        verify(mapped(0x112ccbd0,41)==2 and mapped(0x112cc9b0,41)==0
               and mapped(0x112cc790,41)==82,'native page 2 mapping')
        verify(mapped(0x112cc5b0,5)==49 and mapped(0x112ccbd0,49)==18,
               'video white balance mapping')
        put(0xc18298e4,41<<8)
        put(0xc182e030,82)
        put(0xc182e098,0xc186e920)
        put(0xc182e0a4,0xc20204f0)
        put(0xc182e324,0xff)  # poison the unused photo cursor
    m.mem_write(0xc2023af8,r.struct.pack('<12H',*order))
    def confirm(expected):
        begin,stop,slot,item=((0x1040fea8,0x1040fec4,4,6) if route else
                              (0x1038a210,0x1038a232,5,4))
        m.reg_write(sp,0x401000)
        m.emu_start(begin|1,stop,count=3000)
        verify(m.reg_read(pc)==stop,'confirmation path')
        verify(m.reg_read(arm.UC_ARM_REG_R0+slot)==expected,'wrong index')
        if page==2:
            want=mapped(0x112ccbd0,mapped(0x112cc5b0,order[expected]))
        else:
            want=int.from_bytes(part(0x112ccbd4+8*(order[expected]+1),4),'little')
        verify(m.reg_read(arm.UC_ARM_REG_R0+item)==want,'wrong menu mapping')
        if not route:verify(m.reg_read(arm.UC_ARM_REG_R7)==order[expected],'item')
    m.mem_map(STACK,4096,uc.UC_PROT_READ)
    m.mem_write(table-4,part(0x11ec2d7c,16))
    put(0xc2023884,(12<<16)|page)
    put(0xc20235f4,12)
    refresh=[]
    def redraw(m,a,size,_):
        refresh.append(get(cur))
        m.reg_write(pc,m.reg_read(lr))
    m.hook_add(uc.UC_HOOK_CODE,redraw,begin=0x103e05d0,end=0x103e05d0)
    def press(site,start):
        refresh.clear()
        for a in [cur,shared,cursor]:put(a,start)
        m.reg_write(sp,0x401000)
        begin,end=(entries[route][sites.index(site)],r.END) if site in sites else (site-2,site+4)
        m.reg_write(lr,r.END|1)
        try:m.emu_start(begin|1,end,count=5000)
        except uc.UcError:
            print('PC',hex(m.reg_read(pc)),'LR',hex(m.reg_read(lr)))
            raise
        verify(m.reg_read(pc)==end and m.reg_read(sp)==0x401000,'return')
        verify(get(cur)==get(cursor)==get(shared),'cursor divergence')
        if page==2:verify(get(0xc182e324)==0xff,'modified photo cursor')
        return get(cur)
    verify(dev.call(r.api[3])==1,'boot')
    idle=(movie()[0] if video else r.fixture()[0]).tobytes()
    if not video:dev.frame(d,pixels=idle)
    sites=cases[route]
    verify(get(table)==orig and press(sites[1],0)==6,'stock 1->7')
    enter(dev)
    put(0xc201e680,0)
    panel=menu(5,280,0xff888888).tobytes()
    if video:
        # Direct start in movie i with no full portrait frame, first on a
        # secondary submission, then partial rules on the normal layer.
        for args,origin in [((1,1,1),280),((1,1,0),264),((1,1,0),280)]:
            scene=menu(5,origin,0xff888888)
            if origin==280:scene[352:354]=0
            data=dev.frame(d,args=args,pixels=scene.tobytes())
            view=np.rot90(np.frombuffer(data,'<u4').reshape(480,720),1 if d==1 else -1)
            for i in range(12):
                x,y=120*(i%6),origin+72*(i//6)
                u,j=120*(i%4),438+72*(i//4)
                verify(np.array_equal(view[j:j+72,u:u+120],scene[y:y+72,x:x+120]),'movie tile order')
            # The movie overlay and the next regular pass are distinct
            # submissions. No second picture should be needed to keep keys.
            active=get(table)
            dev.frame(d,False,pixels=bytes(r.N))
            verify(get(table)==active!=orig,'empty primary after movie overlay')
            dev.frame(d,False,desc=r.lcd[:16]+[1])
            verify(get(table)==active,'foreign descriptor after movie overlay')
            verify(press(sites[1 if d==1 else 0],5)==6,'movie first input')
            confirm(6)
            dev.frame(0,False,pixels=panel)
            verify(get(table)==orig,'between frames')
        dev.frame(d,False,pixels=bytes(r.N))
        verify(get(table)==orig,'empty primary must not bind')
        dev.frame(d,pixels=panel)
        put(0xc201e680,0xc0421000)
        dev.frame(d,False,pixels=bytes(r.N))
        verify(get(table)==orig,'changed selector must release')
        put(0xc201e680,0)
        dev.frame(d,pixels=panel)
        dev.frame(3-d,False,pixels=bytes(r.N))
        verify(get(table)==orig,'changed grip must release')
        print('PASS video i empty primary and descriptor after overlay, input, selector and grip release',d)
        print('PASS video i cold entry, null root, secondary layer, missing separator, shifted grid, 4x3 and first key',d)
    dev.frame(d,pixels=panel)
    ours=get(table)
    verify(get(dev.base+0x3ee8)==95,'ready')
    if not video:
        dev.frame(d,False,pixels=bytes(r.N))
        verify(get(table)==orig,'photo still releases on empty primary')
        dev.frame(d,pixels=panel)
    verify(ours&1 and dev.base+32<=ours<dev.base+0x8e4,('bind',hex(ours),get(dev.base+0x3ee8)))
    for k,site in enumerate(sites):
        dx,dy=delta[k]
        if d==2:dx,dy=-dx,-dy
        for start in range(12):
            x,y=start%4+dx,start//4+dy
            expected=y*4+x if 0<=x<4 and 0<=y<3 else start
            end=press(site,start)
            verify(end==expected and refresh==([] if end==start else [end]),(video,d,k,start,end,expected,refresh))
            verify(get(dev.base+0x3ee8)==96,'event status')
            confirm(expected)
            if k==0 or start==5:
                p=menu(end,280,0xff888888)
                data=dev.frame(d,pixels=p.tobytes())
                view=np.rot90(np.frombuffer(data,'<u4').reshape(480,720),1 if d==1 else -1)
                verify(view[448+72*(expected//4),10+120*(expected%4)]==0xff11cefe,'display')
    verify(press(0x104102ca if route else 0x1038a6ae,3)==4,'other route')
    right=sites[1 if d==1 else 0]
    put(0xc2023a18+8,1)
    verify(press(right,0)==2,'skip')
    put(0xc2023a18+8,0)
    pos=0
    for _ in range(6):pos=press(right,pos)
    verify(pos==3,'repeat at edge')
    dev.frame(3-d,pixels=panel)
    verify(press(right,5)==4,'grip switch while open')
    dev.frame(d,pixels=panel)
    verify(press(right,5)==6,'grip restored')
    dev.direction=0
    verify(press(sites[1],0)==6,'stale grip')
    dev.direction=d
    verify(get(dev.base+0x3ee8)==98,'stale status')
    put(0xc181c778,4)
    verify(press(sites[1],0)==6,'other output')
    put(0xc181c778,1)
    if page==2:
        # Switch to an actual secondary palette, then restore the root.
        # Neither stale page 2 counters nor a 12-option child suffice.
        put(0xc182e0a4,0xc2020680)
        put(0xc182e098,0xc186e92c)
        put(0xc182e030,83)
        put(0xc18298e4,42<<8)
        put(0xc182dfa4,1)
        put(0xc2023884,12<<16|4)
    else:
        put(0xc2023884,12<<16|2)
    dev.frame(d,pixels=panel)
    verify(get(table)==orig,'subpage release')
    if page==2:
        put(0xc2023884,12<<16|2)
        dev.frame(d,pixels=panel)
        verify(get(table)==orig,'stale root counters on child')
        put(0xc182e0a4,0xc20204f0)
        put(0xc182e098,0xc186e920)
        put(0xc182e030,82)
        put(0xc18298e4,41<<8)
        put(0xc182dfa4,0)
    put(0xc2023884,(12<<16)|page)
    dev.frame(d,pixels=panel)
    verify(get(table)==ours,'rebind')
    if page==2:
        verify(press(right,5)==6,'video cursor after child')
        confirm(6)
        # A movie overlay can release the GUI selector between its draw
        # and the next event. Only the two known rear selectors may alternate.
        selector,rear=0xc201e680,0xc201e6a0
        verify(get(selector)==0 and get(table)==ours,'initial overlay')
        put(selector,rear)
        verify(press(right,5)==6 and refresh==[6],'page 2 selector before key')
        confirm(6)
        for token in (rear,0):
            put(selector,token)
            dev.frame(d,False,pixels=bytes(r.N))
            verify(get(table)==ours,'page 2 selector on empty pass')
            verify(press(right,5)==6 and refresh==[6],'page 2 key after empty pass')
            confirm(6)
        # The descriptor can be cleared during a refresh while the rear
        # palette group and its surface still identify the same grid.
        put(0xc182e098,0)
        verify(get(0xc182e030)==82 and get(0xc182e0a4)==0xc20204f0,'page 2 fixture')
        dev.frame(d,False,pixels=bytes(r.N))
        verify(get(table)==ours and press(right,5)==6,'page 2 transient descriptor')
        confirm(6)
        dev.frame(d,args=(1,1,1),pixels=panel)
        verify(get(table)==ours and press(right,5)==6,'page 2 descriptor redraw')
        confirm(6)
        put(0xc182e098,0xc186e920)
        put(selector,0xc0421000)
        dev.frame(d,False,pixels=bytes(r.N))
        verify(get(table)==orig,'page 2 unfamiliar selector must release')
        put(selector,0)
        dev.frame(d,pixels=panel)
        verify(get(table)==ours,'page 2 rebind after unfamiliar selector')
        print('PASS page 2 selector change before key, blank passes, transient descriptor and release',d)
    dev.frame(0,False,pixels=panel)
    verify(get(table)==orig and press(sites[1],0)==6,'horizontal release')
    dev.frame(d,pixels=panel)
    verify(get(table)==ours,'return portrait')
    dev.set_live()
    dev.frame(d,pixels=idle)
    verify(get(table)==orig,'exit')
    if not video:
        from disp import info
        dev.frame(d,pixels=info().tobytes())
        verify(get(table)==orig,'DISP info must not arm keys')
    put(table+8,0)
    dev.frame(d,pixels=panel)
    verify(get(table)==orig and get(dev.base+0x3ee8)==97,'unknown table')
    put(table+8,0x1046cdeb)
    dev.frame(d,pixels=panel)
    verify(get(table)==ours,'reopened')
    put(table,0x103e0135)
    dev.frame(d,pixels=panel)
    verify(get(table)==0x103e0135,'other owner')
    dev.frame(0,False,pixels=panel)
    verify(get(table)==0x103e0135,'release after other owner')
    print('PASS',('page 0','photo page 1','video page 2')[page],'grip',d,'48 native button handlers, cursor, custom item confirmation lookup, mock repaint, edge/repeat, skip, dial route, release and ownership')
for p in (1,0,2):
    for g in (1,2):test(p,g)
