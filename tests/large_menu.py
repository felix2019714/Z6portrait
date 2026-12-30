"""Offline i-panel tests. Native dispatch stops before actions. No camera I/O."""
from submenu import device, menu, read, verify, np, r, SLOT, ORIGINAL
from run import arm, uc, struct, sys, hashlib, Path
from white_balance import panel as wb_panel

PAGE, TOTAL, NAV, GROUP = 0xc2023884, 0xc20235f4, 0xc182dfa4, 0xc182e030
ACTIVE, OBJECTS, POOL = 0xc1829b20, 0xc2020a98, 0xc0420000
R, SP, LR, PC = arm.UC_ARM_REG_R0, arm.UC_ARM_REG_SP, arm.UC_ARM_REG_LR, arm.UC_ARM_REG_PC
YELLOW = 0xff11cefe
# Root, page, group, count, navigation, native bounds table
CASES = [(1,33,62,5,1,0x112c3db4), (2,35,95,4,1,0x112c3c6c),
         (0,22,92,5,1,0x112c3db4), (1,5,43,14,3,0x112c4174),
         (1,6,44,6,9,0x112c44f4), (2,53,104,8,9,0x112c4384),
         # Extra geometry fixtures for two, three and six single-row options.
         (1,3,57,3,1,0x112c3c0c), (1,12,52,2,1,0x112c3bcc),
         (1,13,53,6,1,0x112c3cec)]

def layer(boxes, index):
    p = np.full((480,720),0x18000000,dtype='<u4')
    y = min(b[1] for b in boxes)
    p[y-42:y-12,312:408] = 0xffeeeeee
    for i,(x,y,u,v) in enumerate(boxes):
        p[y:v+1,x:u+1] = YELLOW if i == index else 0xff333333
        p[y+15:v-16,x+35:u-33] = 0xff202020+i if i == index else 0xffeeeeee-i
    p[432:467,403:505] = p[432:467,530:705] = 0xffeeeeee
    return p

def test(image, case, grip, preview=None):
    root, page, group, n, nav, table = case
    movie = root != 1
    dev = device(movie)
    m = dev.m
    def part(a, size):
        if a >= 0xc1800000:
            a -= 0xc182dfa8 - 0x11ec2d7c
        return image[a-0x10020000:a-0x10020000+size]
    def get(a): return int.from_bytes(m.mem_read(a,4),'little')
    def put(a,v): r.put32(dev,a,v)
    def call(addr,*args,stop=r.END):
        m.reg_write(SP,0x401000)
        m.reg_write(LR,r.END|1)
        for i,v in enumerate(args): m.reg_write(R+i,v)
        m.emu_start(addr|1,stop,count=3000)
        verify(m.reg_read(PC)==stop and m.reg_read(SP)==0x401000,('native call',hex(addr),hex(m.reg_read(PC))))
        return m.reg_read(R)
    for a in (0x112c3000,0x1030f000,0x10378000,0x10163000,0x104bf000,0x10389000,0x1040f000,0x1037c000):
        m.mem_map(a,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        m.mem_write(a,part(a,4096))
    m.mem_write(0x10164148,part(0x10164148,50))
    m.mem_protect(0xc1829000,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
    m.mem_map(0xc2020000,4096)
    m.mem_map(POOL,0x5000)
    # Resolve the companion through the actual published-mount checks.
    m.mem_write(0x10d32024,part(0x10d32024,64))
    m.mem_map(0x1002d000,4096)
    descriptor=dev.mount+256
    m.mem_write(0x1002dab4,bytes.fromhex('00487047')+struct.pack('<I',descriptor))
    put(descriptor+244,dev.mount)
    put(descriptor+248,0x52425353)
    put(dev.mount+32,descriptor)
    put(dev.mount+36,0x52425353)
    verify(call(dev.companion+64)==get(dev.mount+64),'published BATDISP entry')
    verify(call(0x10d32024)==dev.mount,'mount')
    owner, slot = (14,0xc182d054) if root==0 else (3,0xc18299b0)
    wb, wbslot = (20 if root==0 else 9),0xc182db60
    for i,a in ((owner,slot),(wb,wbslot)):
        put(OBJECTS+4*i,a-20)
        m.mem_write(a,part(a,4))
    stock, wbstock = get(slot),get(wbslot)
    def keys(orig, turn=True):
        for base in (2,0x38):
            for k,code in enumerate(((4,5,3,2),(5,4,2,3))[grip-1]):
                key=base+k
                out=call(0x1030f60e,key,stop=orig-1)
                verify(out==(base+code-2 if turn else key),(case,grip,key,out,turn))
        for key in (0,1,0x1b,0x1c,0x40,0x41,0x42,0x43):
            verify(call(0x1030f60e,key,stop=orig-1)==key,'OK or dial changed')
    args=(1,1,int(movie))
    grid=menu(0,280,0xff888888)
    def home():
        put(ACTIVE,owner)
        put(0xc201e680,0)
        put(PAGE,12<<16|root)
        put(TOTAL,12)
        put(NAV,0)
        put(GROUP,(0,41,82)[root])
        put(0xc182e098,(0xc186db40,0xc186e74c,0xc186e920)[root])
        put(0xc182e0a4,0xc20204f0 if root else 0xc2021ca0)
        put(0xc2023af8,5 if root==2 else 8)
        read(dev,grip,grid,args)
        verify(get(SLOT)!=ORIGINAL and get(slot)==stock and get(wbslot)==wbstock,'root keys')
    home()
    if nav==1 and not preview:
        put(ACTIVE,wb)
        read(dev,grip,wb_panel(1),args)
        verify(get(wbslot)!=wbstock and get(SLOT)==ORIGINAL,'WB ownership')
        keys(wbstock)
        home()
    put(PAGE,n<<16|page)
    put(TOTAL,n)
    put(NAV,nav)
    put(GROUP,group)
    put(0xc182e0a4,0xc2020680 if root else 0xc2021d68)
    entries=POOL+0x1000
    put(0xc182e0ac,POOL)
    put(POOL,0x008c053c)
    put(POOL+4,1200)
    put(POOL+8,entries)
    boxes=[struct.unpack('<4h',part(table+8*i,8)) for i in range(n)]
    widgets=[POOL+0x3000+320*i for i in range(n)]
    for i,w in enumerate(widgets):
        put(entries+4800+4*i,w)
        for off,v in ((4,15),(0x28,1),(0x80,1),(0x84,0x1038617d),(0x88,0x058302ac),(0x8c,0x103dc189)):
            put(w+off,v)
        for off in (16,0x70): m.mem_write(w+off,part(table+8*i,8))
    def restored():
        verify(get(slot)==stock and get(wbslot)==wbstock,'did not restore direction keys')
        for w in widgets: verify(m.mem_read(w+0x70,8)==m.mem_read(w+16,8),'did not restore touch')
    def hit(w,x,y):
        px,py=(719-y,x) if grip==1 else (y,479-x)
        put(POOL+32,px+(py<<16))
        return call(0x104bf9ba,w,POOL+32)
    for iteration,index in enumerate(list(range(n))+[1,0] if nav==1 else [0,n-1]):
        put(0xc20235f8,(index+1)%n)  # The drawn highlight wins over stale state.
        p=layer(boxes,index)
        if iteration==0 and nav==1:
            for a in (dev.companion+4,dev.mount+64,descriptor+248):
                save=get(a)
                put(a,0)
                dev.frame(grip,False,args=args,pixels=p.tobytes())
                restored()
                put(a,save)
        v=read(dev,grip,p,args)
        if nav==1:
            first=max(0,min(index-1,n-3))
            sx,sy,x,y,width,height,num,den=360-60*max(3,n)+120*first,342,15,405,450,95,4,5
            verify((v[452,2]==0xffeeeeee)==(first>0),'left marker')
            verify((v[452,477]==0xffeeeeee)==(first+3<n),'right marker')
        elif nav==3:
            sx,sy,x,y,width,height,num,den=60,198,0,346,480,176,5,4
        else:
            sx,sy,x,y,width,height,num,den=120,198,0,320,480,220,1,1
        xs=sx+(np.arange(width)*num+den//2)//den
        ys=sy+(np.arange(height)*num+den//2)//den
        verify(np.array_equal(v[y:y+height,x:x+width],p[np.ix_(ys,xs)]),('visible pixels',case,index))
        verify(get(SLOT)==ORIGINAL and get(slot)!=stock,'child ownership')
        if index==0:
            keys(stock)
            dev.direction=3-grip
            keys(stock,False)
            dev.direction=grip
            put(TOTAL,n+1)
            keys(stock,False)
            put(TOTAL,n)
            dev.frame(grip,False,args=args,pixels=bytes(r.N))
            keys(stock)
        for w,(l,t,u,b) in zip(widgets,boxes):
            xx=x+np.where((xs>=l)&(xs<=u))[0]
            yy=y+np.where((ys>=t)&(ys<=b))[0]
            if not len(xx):
                verify(get(w+0x70)==0x04000400 and not hit(w,(l+u)//3,200+(t+b)//3),'hidden hit')
                continue
            for i in (xx[0],xx[-1],xx[len(xx)//2]):
                for j in (yy[0],yy[-1],yy[len(yy)//2]):
                    verify(hit(w,int(i),int(j)),('missing touch',case,index,i,j))
            for i,j in ((xx[0]-1,yy[0]),(xx[-1]+1,yy[0]),(xx[0],yy[0]-1),(xx[0],yy[-1]+1)):
                verify(not hit(w,int(i),int(j)),('extra hit',case,index,i,j))
    if nav==1 and n>=4 and case in CASES[:3]:
        # The native cursor alone must work when the highlight is in a different layer.
        put(0xc20235f8,n-1)
        mono=layer(boxes,-1)
        view=read(dev,grip,mono,args)
        left=360-60*n+120*(n-3)
        verify(np.array_equal(view[405:500,15:465],mono[np.ix_(ys,xs-sx+left)]),'cursor fallback')
        # No writes for unchanged touch geometry, but reattach rebuilt controls.
        writes=[]
        hook=m.hook_add(uc.UC_HOOK_MEM_WRITE,lambda m,t,a,s,v,d: writes.append(a),
                        begin=widgets[0],end=widgets[-1]+319)
        read(dev,grip,mono,args)
        m.hook_del(hook)
        verify(not writes,'transient stock touch state')
        w=widgets[-1]
        m.mem_write(w+0x70,bytes(m.mem_read(w+16,8)))
        read(dev,grip,mono,args)
        verify(hit(w,390,452),'rebuilt last option')
    if preview: preview(dev,args,boxes)
    dev.frame(0,False,args=args,pixels=p.tobytes())
    restored()
    keys(stock,False)
    read(dev,grip,p,args)
    home()
    restored()
    print('PASS native dispatch, repeat, buttons, pixels, touch edges, restore | root/page/count/grip',root,page,n,grip)

def local_image():
    image=Path(sys.argv[1]).read_bytes()
    verify(hashlib.sha256(image).hexdigest()=='e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8','CN image required')
    return image

if __name__=='__main__':
    image=local_image()
    for case in CASES:
        for grip in (1,2): test(image,case,grip)
