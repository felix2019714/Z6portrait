"""Check transitions from native-size Picture Control previews to adjustment.
Synthetic LCD frames and RAM. The CN image is used only for the three tables
of native coordinates, never for writing the camera or applying a setting.
Run pc_review27.py EG162080.BIN [v025-Grid.BIN v026-Grid.BIN].
"""
import hashlib
import struct
import sys
from pathlib import Path
from submenu import device, menu, read, SLOT, ORIGINAL, verify, np, r
from pc_detail import details

CN = 'e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8'
POOL, ENTRIES, FIRST = 0xc0420000, 0xc0421000, 0xc0423000
MIRROR, STAGE = 0xc2022a80, 0xc182d78c


def positions(image):
    verify(hashlib.sha256(image).hexdigest() == CN, 'matching local CN image required')
    def off(addr):
        return addr - 0x10020000 if addr < 0xc0000000 else addr - 0xc182dfa8 + 0x11ec2d7c - 0x10020000
    n, *tables = struct.unpack_from('<4I', image, off(0xc187dfd8))
    verify(n == 5 and tables == [0x11470564, 0x1147058c, 0x114705b4], 'LCD geometry')
    return [[struct.unpack_from('<4h', image, off(base)+8*i) for i in range(n)] for base in tables]


def previews(rects, ruled):
    # The last scanline of each 103 x 77 image lies at y=348, inside
    # the old grid detector's y=343..361 band. Natural gradients can
    # already produce long separators, even with no explicit rule.
    p = np.full((480, 720), 0x18000000, '<u4')
    p[215:245, 260:461] = 0xffeeeeee
    p[261:263, :] = 0xffaaaaaa
    p[393:395, :] = 0xffaaaaaa
    p[422:463, 360:427] = p[422:463, 441:554] = 0xffcccccc
    for i, (box, text, picture) in enumerate(zip(*rects)):
        l,t,x,y = box
        p[t:y+1,l:x+1] = 0xff11cefe if i==2 else 0xff252525
        l,t,x,y = picture
        yy,xx = np.indices((y-t+1,x-l+1), dtype='<u4')
        # A sky, a hill and a sloping foreground, repeated across five
        # color variants. Every crop is asymmetric within its own frame.
        sky = (68+xx//2+i*3)<<16 | (111+yy)<<8 | (235-yy)
        hill = (39+xx+yy)<<16 | (167+xx//3-yy)<<8 | (57+xx//2+i*3)
        p[t:y+1,l:x+1] = 0xff000000 | np.where(yy*2+xx<111, sky, hill)
        l,t,x,y = text
        for j in range(4):
            p[t+4:y-3, l+3+j*15:l+12+j*15] = 0xffefefef-i
    if ruled:
        p[352, 61:661] = 0xffaaaaaa
    return p


def case(rects, page, grip, ruled, transition=False):
    dev = device(page != 1)
    layer = (1,1,int(page != 1))
    def put(addr,val):
        r.put32(dev,addr,val)
    def word(addr):
        return int.from_bytes(dev.m.mem_read(addr,4),'little')
    def stage(n,layout):
        put(STAGE, (n<<8) | ((1,0,2)[page]<<16))
        put(MIRROR+40,layout)
    def whole(view, panel):
        return np.array_equal(view[200:520],panel[np.arange(480)%3!=1][:,np.arange(720)%3!=1])
    def touches():
        # Check the centre of every visible hit box in native LCD space.
        for i,(l,t,x,y) in enumerate(rects[0]):
            w=FIRST+i*0x140
            u,v=(l+x)//3,200+(t+y)//3
            px,py=(719-v,u) if grip==1 else (v,479-u)
            left,top,right,bottom=struct.unpack('<4h',dev.m.mem_read(w+0x70,8))
            if not (left<=px<=right and top<=py<=bottom):
                return False
        return True
    def cleared():
        return all(dev.m.mem_read(FIRST+i*0x140+0x70,8)==bytes(8) for i in range(5))
    put(0xc201e680,0)
    put(0xc2023884,(12<<16)|page)
    put(0xc182e098,(0xc186db40,0xc186e74c,0xc186e920)[page])
    put(0xc182e0a4,0xc20204f0 if page else 0xc2021ca0)
    put(0xc182e324,0xff if page==2 else 7)
    put(0xc182e328,7)
    put(0xc2023af8+12,(5 if page==2 else 9)<<16)
    first = menu(7,280,0xff888888)
    before = read(dev,grip,first,layer)
    bound = word(SLOT)
    verify(bound!=ORIGINAL,'root navigation missing')
    dev.m.mem_map(POOL,0x5000)
    put(POOL,0x008c053c)
    put(POOL+4,1200)
    put(POOL+8,ENTRIES)
    put(MIRROR+12,0xc2022870)
    put(MIRROR+36,POOL)
    style = (0xc187ec34,0xc187ec1c,0xc187ec4c)[page]
    for i,box in enumerate(rects[0]):
        w = FIRST+0x140*i
        put(ENTRIES+4800+i*4,w)
        put(w,0x8000+i)
        put(w+4,15)
        dev.m.mem_write(w+16,struct.pack('<4h',*box))
        put(w+0x28,1)
        put(w+0x48,0xc2022870)
        put(w+0x80,1)
        put(w+0x84,0x1038617d)
        put(w+0x88,0x00890261)
    stage(1,style)
    panel=previews(rects,ruled)
    view=read(dev,grip,panel,layer)
    result=(whole(view,panel), touches(), word(SLOT)==ORIGINAL)
    if transition:
        verify(all(result),('preview pixels, hits, keys',page,grip,ruled,result))
        stage(2,style)  # The chooser descriptor can outlive the first key.
        adjustment=details(3)
        verify(whole(read(dev,grip,adjustment,layer),adjustment),'fragmented slider')
        verify(cleared() and word(SLOT)==ORIGINAL,'preview input retained in editor')
        stage(2,0xc187f4e0)
        adjustment=details(4)
        verify(whole(read(dev,grip,adjustment,layer),adjustment),'editor layout')
        stage(1,style)
        verify(whole(read(dev,grip,panel,layer),panel) and touches(),'preview return')
        stage(0,style)
        verify(np.array_equal(read(dev,grip,first,layer),before),'i grid return')
        verify(cleared() and word(SLOT)==bound,'i grid input return')
        dev.frame(0,False,args=layer,pixels=first.tobytes())
        verify(word(SLOT)==ORIGINAL,'landscape input')
    return result


if __name__=='__main__':
    rects=positions(Path(sys.argv[1]).read_bytes())
    if len(sys.argv)>2:
        original=r.body,r.api
        for path in sys.argv[2:]:
            r.body,r.api=r.packet(Path(path).read_bytes())
            for ruled in (False,True):
                print(path, 'photo ruled, (continuous, touch, native keys)',ruled,case(rects,1,1,ruled))
        r.body,r.api=original
    for page in (1,0,2):
        for grip in (1,2):
            for ruled in (False,True):
                case(rects,page,grip,ruled,True)
            print('PASS five native-size previews, horizontal rule, adjustment, return, page',page,'grip',grip)
