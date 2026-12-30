"""Execute the compiled Grid.BIN with synthetic host services. No hardware I/O."""
from pathlib import Path
import binascii, struct, hashlib, sys, subprocess
import unicorn as uc
from unicorn import arm_const as arm
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
W,H=720,480
N=W*H*4
SOURCE,DEST,DESC=0xd045f200,0xc4000040,0xc0011000
END=0x300000
GPU,ORIENT,ALLOC,CLEAN,WAIT,FREE,TEXT,VIEW=(
    0x104335c8,0x101b4dc2,0x10164a44,0x100398b0,0x104315ca,0x10164a56,0x10489f56,0x10243606)
services=(GPU,ORIENT,ALLOC,CLEAN,WAIT,FREE,TEXT,VIEW)
gates={0xc201e680:0xc201e6a0,0xc24dc3dc:0,0xc201d7a0:0,0xc181c778:1,0xc1821394:SOURCE,0xc181f930:0}
lcd=[0,1,SOURCE,0,0,0x1e002d0,0,0x2aa0400,0,0,0,1,0,0,0,0,0]
tests=0
def verify(condition,why):
    if not condition: raise AssertionError(why)

def packet(buf):
    header=struct.unpack_from('<8I',buf)
    verify(len(buf)==16416 and header[:5]==(0x4352365a,2,0x03800600,0,16384) and
           header[6:]==(0,0),'header')
    verify(binascii.crc_hqx(buf[:20]+bytes(4)+buf[24:],0)==header[5],'bad CRC')
    body=buf[32:]
    exp=struct.unpack_from('<15I',body,0x1eb4)
    verify(exp[:4]==(0x31584947,0x45564e47,9,0x1400) and
           exp[-2:]==(0x3247584e,0x2c5c) and
           struct.unpack_from('<I',body,0x8e4)[0]==exp[1],'grid identity')
    verify(all(0x1f10<=v<=0x3ffe and not v%2 for v in exp[4:13]),'exports')
    return body,exp[4:13]

class Device:
    def __init__(self,base):
        self.base=base
        m=self.m=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_THUMB)
        m.mem_map(base,0x4000)
        m.mem_write(base,body)
        m.mem_protect(base,0x3000,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        m.mem_map(0xc1f90000,4096,uc.UC_PROT_READ)
        m.mem_map(0xc1827000,8192,uc.UC_PROT_READ)
        m.mem_map(0xc182d000,8192,uc.UC_PROT_READ)
        m.mem_map(0xc2022000,8192,uc.UC_PROT_READ)
        m.mem_map(END,4096)
        m.mem_map(0x400000,4096)
        m.mem_map(DESC,4096,uc.UC_PROT_READ)
        m.mem_map(SOURCE&~4095,(N+0x200+4095)&~4095,uc.UC_PROT_READ)
        m.mem_map(DEST&~4095,(N+64+4095)&~4095,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
        for addr in set(x&~4095 for x in (*gates,*services)):
            m.mem_map(addr,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        for addr in services:
            m.mem_write(addr,bytes.fromhex('1eff2fe1') if addr==CLEAN else bytes.fromhex('7047'))
            m.hook_add(uc.UC_HOOK_CODE,self.host,begin=addr,end=addr)
        # Model the published, aligned BATDISP and the matching C3.80
        # LIVE_MOUNT result. No UI callbacks run during publication.
        self.companion=0xc5600000
        self.mount=0xc5610000
        m.mem_map(self.companion,0x4000)
        m.mem_write(self.companion,(ROOT/'modules/BATDISP.BIN').read_bytes()[32:])
        m.mem_map(self.mount,4096)
        m.mem_write(self.mount+64,struct.pack('<I',self.companion+0x81))
        m.mem_map(0x10d32000,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
        m.mem_write(0x10d32024,bytes.fromhex('00487047')+struct.pack('<I',self.mount))
        self.alloc=DEST-37
        self.direction=0
        self.switch=None
        self.state_change=None
        self.set_live()
    def set_live(self):
        for a,v in gates.items(): self.m.mem_write(a,struct.pack('<I',v))
    def host(self,m,pc,size,_):
        a,b=[m.reg_read(r) for r in (arm.UC_ARM_REG_R0,arm.UC_ARM_REG_R1)]
        self.calls.append(pc)
        if pc==GPU: self.drawn.append(struct.unpack('<17I',m.mem_read(a,68)))
        if pc==ALLOC: verify((a,b)==(N+63,0),'allocation size')
        if pc==CLEAN: verify((a,b)==(DEST,N),'cache range')
        if pc==self.state_change: m.mem_write(0xc24dc3dc,struct.pack('<H',1))
        if pc==self.switch: m.mem_write(0xc201d7a0,b'\1\0\0\0')
        m.reg_write(arm.UC_ARM_REG_R0,{ORIENT:self.direction,ALLOC:self.alloc,
                     TEXT:77,VIEW:88}.get(pc,0))
    def call(self,offset,*args):
        global tests
        m=self.m
        self.calls,self.drawn=[],[]
        for i,arg in enumerate(args):m.reg_write(arm.UC_ARM_REG_R0+i,arg)
        for i in range(4,12):m.reg_write(arm.UC_ARM_REG_R0+i,0x800+i)
        m.reg_write(arm.UC_ARM_REG_SP,0x401000)
        m.reg_write(arm.UC_ARM_REG_LR,END|1)
        m.emu_start((self.base+offset)|1,END,count=68000000)
        verify(m.reg_read(arm.UC_ARM_REG_PC)==END,'did not return')
        verify(m.reg_read(arm.UC_ARM_REG_SP)==0x401000,'stack')
        verify(all(m.reg_read(arm.UC_ARM_REG_R0+i)==0x800+i for i in range(4,12)),'registers')
        tests+=1
        return m.reg_read(arm.UC_ARM_REG_R0)
    def frame(self,direction=1,modified=True,desc=lcd,args=(1,1,0),pixels=None):
        self.direction=direction
        m=self.m
        raw=struct.pack('<17I',*desc)
        m.mem_write(DESC,raw)
        if pixels is not None:m.mem_write(SOURCE,pixels)
        m.mem_write(DEST-64,bytes([55])*64)
        m.mem_write(DEST+N,bytes([66])*64)
        self.call(0x2c5c,DESC,*args)
        out=list(desc)
        if modified:out[2]=DEST
        verify(self.drawn==[tuple(out)],('draw',self.drawn,out))
        verify(m.mem_read(DESC,68)==raw,'input descriptor modified')
        verify(m.mem_read(DEST-64,64)==bytes([55])*64 and
               m.mem_read(DEST+N,64)==bytes([66])*64,'canary')
        if modified:
            verify(self.calls==[ORIENT,WAIT,CLEAN,ORIENT,GPU],self.calls)
            return bytes(m.mem_read(DEST,N))


body,api=packet((ROOT/'modules/Grid.BIN').read_bytes())
def upright(pixels,d):
    return np.rot90(np.frombuffer(pixels,dtype=np.uint8).reshape(H,W,4),1 if d==1 else -1)

def fixture():
    z=np.zeros((480,720),'<u4')
    # Unique, asymmetric marks and independent expected upright destinations.
    poses=[
     (5,5,34,32,8,9), (132,8,32,33,131,9),(5,441,39,30,189,10),
     (357,7,41,29,254,11),(591,436,8,30,392,10),(623,436,68,30,404,10),
     (422,5,57,31,8,60),(203,6,56,30,416,60),(287,6,46,29,320,11),
     (591,6,62,30,8,113),(617,48,98,29,374,602),(505,6,58,29,8,602),
     (4,316,36,33,8,222),(655,128,60,48,412,113),(7,195,34,24,427,180),
     (676,215,31,182,441,344),(6,399,57,25,8,547),(5,129,81,48,8,164),
     (129,427,128,48,8,654),(266,427,104,48,164,654),(433,427,152,48,320,654),(677,6,38,30,68,10)]
    for i,(x,y,w,h,u,v) in enumerate(poses):
        z[y:y+h,x:x+w]=0xffeee000+i
        z[y,x]=0xffddee00+i
    z[227:259,344:376]=0xff1111ee
    return z,poses

def put32(dev,a,v):
    dev.m.mem_write(a,struct.pack('<I',v))

def root_menu(dev,video=False):
    """Model a confirmed root palette, including its navigation table."""
    m=dev.m
    if not getattr(dev,'has_table',False):
        dev.has_table=True
        m.mem_protect(0xc182d000,4096,uc.UC_PROT_READ|uc.UC_PROT_WRITE)
        for addr in (0x1046c000,0x103e0000):m.mem_map(addr,4096,uc.UC_PROT_READ)
        for a,words in [(0x1046cc1c,[0x780a49e9,0xeb011d09]),(0x1046cd74,[0x41fce92d,0x46074c93]),
                        (0x103e0a28,[0x4cc041fc,0x26004605]),(0xc182dfac,[0x1046cd75,1,0x1046cdeb])]:
            for k,value in enumerate(words):put32(dev,a+4*k,value)
    put32(dev,0xc2023884,(12<<16)|(1-video))
    put32(dev,0xc20235f4,12)

def clear_menu(dev):
    put32(dev,0xc2023884,0)
    put32(dev,0xc20235f4,0)

def suite():
    raw=(ROOT/'modules/Grid.BIN').read_bytes()
    print('Grid SHA256',hashlib.sha256(raw).hexdigest())
    for ix in (0,4,8,12,16,20,24,28,60,8192,16415):
        bad=bytearray(raw)
        bad[ix]^=1
        try:packet(bad)
        except AssertionError:continue
        raise AssertionError('corrupt packet accepted')
    f,poses=fixture()
    for base in (0xc3050000,0xc3220580):
        def start():
            d=Device(base&~4095)
            if base&4095:
                d.m.mem_map((base&~4095)+0x4000,4096)
                d.base=base
                d.m.mem_write(base,body)
            return d
        dev=start()
        verify(dev.call(0)==dev.call(16)==0,'entry')
        dev.frame(modified=False)
        dev.alloc=0
        verify(dev.call(api[3])==0,'alloc fail')
        dev.frame(modified=False)
        dev=start()
        for i,result in enumerate([0,0,77,1,31,0,88,0,0]):
            verify(dev.call(api[i],2,3,31)==result,('API',i))
        verify(dev.call(api[3])==1 and not dev.calls,'idempotent boot')
        for d in (0,3,4,255):dev.frame(d,False,pixels=f.tobytes())
        for d in [1,2]:
            got=dev.frame(d,pixels=f.tobytes())
            verify(bytes(dev.m.mem_read(SOURCE,N))==f.tobytes(),'source modified')
            b=np.frombuffer(got,'<u4').reshape(480,720)
            verify(np.array_equal(f[227:259,344:376],b[227:259,344:376]),'focus moved')
            verify(np.count_nonzero(b)==np.count_nonzero(f)+65*29-57*25,'missing or duplicate ink')
            screen=np.rot90(b,1 if d==1 else -1)
            for i,(x,y,w,h,u,v) in enumerate(poses):
                if i==16:
                    verify(screen[v,u]==f[y,x] and screen[v+28,u+64]==f[y+h-1,x+w-1],'battery ends')
                    verify(np.count_nonzero(screen[v:v+29,u:u+65])==65*29,'enlarged battery')
                    continue
                verify(np.array_equal(screen[v:v+h,u:u+w],f[y:y+h,x:x+w]),('1:1 slot',i,d))
            framed=f.copy()
            framed[192:222,4:44]=0xffffffff
            framed[194:220,6:42]=f[194:220,6:42]
            v=upright(dev.frame(d,pixels=framed.tobytes()),d)
            verify(not np.any(np.all(v[176:214,413:471,:]==255,axis=2)),'VR border')
            verify(np.count_nonzero(v[176:214,413:471,3])==34*24,'VR hand intact')
            for flash,af in [(True,46),(False,53),(True,63),(False,36)]:
                alt=f.copy()
                if not flash:alt[8:41,132:164]=0
                alt[6:35,274:346]=0
                alt[6:35,278:278+af]=0xffeee008
                b=np.rot90(np.frombuffer(dev.frame(d,pixels=alt.tobytes()),'<u4').reshape(480,720),1 if d==1 else -1)
                cols=np.flatnonzero(b[:51].any(0))
                gaps=np.diff(cols)-1
                spaces=gaps[gaps>4]
                verify(cols[0]==8 and cols[-1]==471 and len(spaces)==(6 if flash else 5) and np.ptp(spaces)<=1,('spacing',spaces))
        print('PASS two poses, 21 unscaled marks, 8/7 battery, bracket gap, focus, VR, variable AF width and flash visibility',hex(base))
        dev.frame(0,False)
        dev.m.mem_map(0xc0410000,4096,uc.UC_PROT_READ)
        put32(dev,0xc181f930,0xc0410000)
        for depth in [1,2,3,0xffffffff]:
            put32(dev,0xc0410008,depth)
            dev.frame(modified=False,pixels=f.tobytes())
        for unknown in (np.zeros_like(f),np.full_like(f,0xffffffff)):
            dev.frame(modified=False,pixels=unknown.tobytes())
        for d in [1,2]:
            put32(dev,0xc0410008,1)
            root_menu(dev)
            grid=np.zeros_like(f)
            grid[230:266,280:433]=0xffffffff
            for y in [280,352,424]:grid[y:y+2,:]=0xffcccccc
            for x in range(0,720,120):grid[280:425,x:x+2]=0xffcccccc
            for i in range(12):
                x,y=i%6*120,280+i//6*72
                grid[y+15:y+60,x+11:x+91]=0xffeeee00+i
            grid[431:472,470:682]=0xffeeeeee
            v=np.rot90(np.frombuffer(dev.frame(d,pixels=grid.tobytes()),'<u4').reshape(480,720),1 if d==1 else -1)
            for i in range(12):
                x,y=i%6*120,280+i//6*72
                u,j=i%4*120,438+i//4*72
                verify(np.array_equal(v[j:j+72,u:u+120],grid[y:y+72,x:x+120]),'i tile order or size')
            clear_menu(dev)
            dev.frame(d,False,pixels=grid.tobytes())
            grid[350:358]=0
            dev.frame(d,False,pixels=grid.tobytes())
            for wb in (False,True):
                fn=np.zeros_like(f)
                fn[425:]=f[425:]
                fn[231:267,280:438]=0xffdddddd
                fn[161:194,632:668]=0xffeeefff
                if wb:
                    fn[151:154,172:548]=0xfffddfff
                    fn[109:140,350:370]=0xff55ffff
                for i in range(5):
                    fn[162:196,130+100*i:188+100*i]=0xffeeee00+i
                v=np.rot90(np.frombuffer(dev.frame(d,pixels=fn.tobytes()),'<u4').reshape(480,720),1 if d==1 else -1)
                for i in range(5):verify(v[319,52+i*94]==0xffeeee00+i,'dial item')
                verify(v[394,240]==0xffdddddd and bool(v[246,240])==wb,'title and WB subrow')
                fn[158:210,624:]=0
                dev.frame(d,False,pixels=fn.tobytes())
        print('PASS i grid: 12 cells, both orientations. Fn1/Fn2: 5 positions and WB subrow. Unknown pages unchanged.')
        dev.set_live()
        dev.m.mem_write(SOURCE,f.tobytes())
        for args in ((0,1,0),(1,4,0),(1,2,0),(1,1,1)):dev.frame(args=args,modified=False)
        for a in gates:
            put32(dev,a,gates[a]^1)
            dev.frame(modified=False)
            dev.set_live()
        for i in range(17):
            bad=lcd.copy()
            bad[i]^=1
            dev.frame(desc=bad,modified=False)
        for dev.switch in (WAIT,CLEAN):
            dev.frame(modified=False)
            dev.set_live()
        dev.switch=None
        for dev.state_change in (WAIT,CLEAN):
            dev.frame(modified=False)
            dev.set_live()
    sys.path.insert(0,str(ROOT/'modules'))
    import check
    check.test(check.load(),0x100000)
    dev=Device(0xc3200000)
    verify(dev.call(api[3])==1,'battery test boot')
    outputs=[]
    for percent in (0,8,57,97,100):
        z=f.copy()
        z[390:430,:80]=0
        mask=np.frombuffer(check.OUTPUT[percent,0],np.uint8).reshape(32,64)
        z[396:428,2:66]=np.where(mask>0,(mask.astype('<u4')<<24)|0xffffff,0)
        for d in (1,2):
            v=upright(dev.frame(d,pixels=z.tobytes()),d)
            icon=v[547:584,8:81,3]
            verify(icon.shape==(37,73) and icon[0,0]>0 and icon[-1,-1]>0 and not v[584:602,:90,3].any(),'battery bounds')
            if d==1:outputs.append(icon.tobytes())
            else:verify(outputs[-1]==icon.tobytes(),'battery pose mismatch')
    verify(len(set(outputs))==5,'dynamic battery')
    print('PASS projected battery masks 0, 8, 57, 97, 100 in both poses')
    print('PASS',tests,'ARM calls. Mock services only. No camera or loader test.',flush=True)
    subprocess.run([sys.executable,'-B',ROOT/'modules/check.py'],check=True)
if __name__=='__main__':
    suite()
