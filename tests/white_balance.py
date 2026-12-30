"""i white balance on a retained root. No settings or camera I/O.
The original selector runs from the matching local image. LCD pixels and
RAM are synthetic. Pass v0.3.27 Grid.BIN as argument 2 to replay the fault.
"""
import sys, hashlib
from submenu import device, menu, read, np, r, verify, SLOT, ORIGINAL
from run import arm, uc

def panel(index):
    p=np.full((480,720),0x18000000,dtype='<u4')
    p[218:253,216:481]=0xffdddddd
    p[264:267]=p[396:399]=0xff808080
    for i in range(5):
        x=65+i*120
        p[290:365,x:x+110]=0xff11cefe if i==index else 0xff282828
        p[309:346,x+17:x+75]=0xff202020 if i==index else 0xffeeeeee-i
        p[309:317,x+70:x+92]=0xff999999
    p[274:279,314:395:16]=0xffeeeeee
    p[432:466,281:377]=p[432:466,403:514]=0xffeeeeee
    return p

def test(image,page,d,old):
    dev=device(page!=1)
    m=dev.m
    def put(a,v):r.put32(dev,a,v)
    def get(a):return int.from_bytes(m.mem_read(a,4),'little')
    for a in (0x103e0000,0x1048c000,0x112c2000,0x112cc000):
        if a!=0x103e0000:m.mem_map(a,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        else:m.mem_protect(a,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        m.mem_write(a,image[a-0x10020000:a-0x10020000+4096])
    put(0xc2023884,0xc0000|page)
    put(0xc182e098,(0xc186db40,0xc186e74c,0xc186e920)[page])
    put(0xc182e0a4,0xc20204f0 if page else 0xc2021ca0)
    put(0xc181f930,0)
    put(0xc201e680,0)
    cursor=0xc182e328 if page==2 else 0xc182e324
    if page==2:put(0xc182e324,0xff)
    wb=5 if page==2 else 8
    def select(slot,item):
        order=list(range(12))
        order[slot],order[item]=order[item],order[slot]
        m.mem_write(0xc2023af8,r.struct.pack('<12H',*order))
        put(cursor,slot)
        m.reg_write(arm.UC_ARM_REG_SP,0x401000)
        m.reg_write(arm.UC_ARM_REG_LR,r.END|1)
        m.emu_start(0x103e016b,r.END,count=3000)
        verify(m.reg_read(arm.UC_ARM_REG_PC)==r.END,'native selector did not return')
        return m.reg_read(arm.UC_ARM_REG_R0)
    for slot in (0,5,11):
        verify(select(slot,wb)==(18 if page==2 else 17),'native WB select')
        data=panel(slot%5)
        grid=menu(slot,280,0xff888888)
        layer=(1,1,int(slot==11))
        if slot==0:dev.frame(d,False,pixels=data.tobytes(),args=layer)
        before=read(dev,d,grid,layer)
        bound=get(SLOT)
        verify(bound!=ORIGINAL,'no root navigation')
        dev.frame(d,False,pixels=bytes(r.N),args=layer)
        if old and page!=2:
            dev.frame(d,False,pixels=data.tobytes(),args=layer)
            verify(r.CLEAN not in dev.calls,'expected original orientation')
            continue
        for p in (data,panel((slot+2)%5)):
            view=read(dev,d,p,layer)
            expected=p[np.arange(480)%3!=1][:,np.arange(720)%3!=1]
            verify(np.array_equal(view[200:520],expected),'WB chopped, mirrored or shifted')
            verify(get(SLOT)==ORIGINAL and get(cursor)==slot,'WB retained grid keys or changed cursor')
        verify(np.array_equal(read(dev,d,grid,layer),before) and get(SLOT)==bound,'return to grid')
        dev.frame(0,False,pixels=data.tobytes(),args=layer)
        verify(get(SLOT)==ORIGINAL,'landscape kept keys')
    if not old:
        # On a different item an unrecognised layer must remain native.
        for other in ((4,7) if page==2 else (7,10)):
            verify(select(3,other) not in (17,18,19),'negative fixture')
            read(dev,d,menu(3,280,0xff888888))
            dev.frame(d,False,pixels=data.tobytes())
        select(3,wb)
        read(dev,d,grid)
        def move(*args):put(cursor,4)
        h=m.hook_add(uc.UC_HOOK_CODE,move,begin=r.CLEAN,end=r.CLEAN)
        try:
            dev.frame(d,False,pixels=data.tobytes())
            verify(r.CLEAN in dev.calls,'late selector change not tested')
        finally:m.hook_del(h)
    print('Reproduced sideways' if old and page!=2 else 'PASS upright',
          'i WB, native selector, slots 1/6/12, page',page,'grip',d)

if __name__=='__main__':
    image=r.Path(sys.argv[1]).read_bytes()
    verify(hashlib.sha256(image).hexdigest()=='e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8','matching CN file required')
    old=len(sys.argv)>2
    if old:
        binary=r.Path(sys.argv[2]).read_bytes()
        verify(hashlib.sha256(binary).hexdigest()=='6811d95eba42d286d02915dc7550d82770b27bbf6d339c05611fc8286881a985','expected v0.3.27')
        r.body,r.api=r.packet(binary)
    for page in (1,0,2):
        for d in (1,2):test(image,page,d,old)
