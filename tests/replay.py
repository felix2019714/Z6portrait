"""Replay the same simulated poses on the release BIN and optional prior one."""
import sys,struct,hashlib,binascii
import run as r
from run import ROOT,verify,uc,arm,np
BASE=0xc3200000
MASK,BAT,IMAGE,OWNER=0xc6000000,0xc5000000,0xc6001000,0xc7000000
STATE,LOOK,SNAP,DRAW,DRAIN=0xc180ad88,0x10d327e4,0x101fbd86,0x10432350,0x10451b2e

def reader(dev,menu_only=False):
    raw=(ROOT/('i-only' if menu_only else 'optional')/'BATDISP.BIN').read_bytes()
    verify(len(raw)==16416 and raw[32:36]==b'BRD3' and
          binascii.crc_hqx(raw[:20]+bytes(4)+raw[24:],0)==struct.unpack_from('<I',raw,20)[0],'reader')
    m=dev.m
    m.mem_map(BAT,16384)
    m.mem_write(BAT,raw[32:])
    for addr in {a&~4095 for a in (STATE,LOOK,SNAP,DRAW,DRAIN,MASK,IMAGE,OWNER)}:
        if addr!=0x10d32000:m.mem_map(addr,4096,uc.UC_PROT_READ|uc.UC_PROT_EXEC)
    def w(a,v):m.mem_write(a,struct.pack('<I',v))
    w(STATE,2)
    desc=bytearray(88)
    struct.pack_into('<4I8hI',desc,0,1,7,MASK,0,0,0,60,32,2,396,62,428,0xffffffff)
    struct.pack_into('<II',desc,72,64,32)
    m.mem_write(IMAGE,bytes(desc))
    events=[]
    owner=0
    def service(m,pc,size,_):
        a=m.reg_read(arm.UC_ARM_REG_R0)
        if pc==LOOK:m.reg_write(arm.UC_ARM_REG_R0,owner)
        if pc==SNAP:
            snap=bytearray(56);snap[0]=snap[9]=1;snap[24]=74
            m.mem_write(a,bytes(snap))
        if pc==DRAW:
            p=struct.unpack('<I',m.mem_read(a+8,4))[0]
            verify(BAT<=p<=BAT+16384-2048,'mask')
            events.append(bytes(m.mem_read(p,2048)))
        if pc==DRAIN:events.append('drain')
    for a in (LOOK,SNAP,DRAW,DRAIN):
        m.mem_write(a,bytes.fromhex('7047'))
        m.hook_add(uc.UC_HOOK_CODE,service,begin=a,end=a)
    callback=dev.call(BAT+64-BASE)
    sys.path.insert(0,str(ROOT/'src'))
    from numerals import masks
    font=list(masks())
    g=bytes({'.':0,'+':128,'#':255}[c] for x in '.+####+. +######+ ##+..+## ##....## ##...... ##...... ##..#### ##..#### ##....## ##+..+## +######+ .+####+.'.split() for c in x+'..')
    h=bytes([255,255,0,0,0,0,255,255,0,0])*5
    h=h+bytes([255]*8+[0,0])*2+h
    bar=bytes([255]*8+[0,0])*2
    letter=bar+bytes([0,0,0,255,255,0,0,0,0,0])*8+bar
    def expect(code):
        prefix=letter if code>=200 else h if code>=100 else g
        code%=100
        events.clear()
        dev.call(callback-BASE,IMAGE)
        verify(len(events)==2 and events[-1]=='drain','order')
        icon=np.frombuffer(events[0],np.uint8).reshape(32,64)
        verify(icon[10:22,19:49].tobytes()==np.concatenate([np.frombuffer(x,np.uint8).reshape(12,10) for x in (prefix,font[code//10],font[code%10])],axis=1).tobytes(),('reader pixels',code))
    expect(0);owner=OWNER;expect(1)
    w(OWNER,1);w(OWNER+16,1);w(OWNER+8,BASE+4);expect(2)
    w(OWNER+8,BASE);expect(200 if menu_only else 4)
    return expect

def cases():
    f=r.fixture()[0]
    yield 'regular',f
    for label,alpha in [('low',1),('medium',64),('opaque',255)]:
        g=f.copy();g[g==0]=alpha<<24
        yield label,g
    g=f.copy();g[g!=0]=0xff707070
    yield 'dim',g
    g=f.copy();g[416:,589:]|=0x30000000
    yield 'shaded_count',g
    g=f.copy();g[:44,:]|=0x40000000;g[416:,589:]|=0x30000000;g[430:,0:80]|=0x40000000
    yield 'wide_header',g

def replay(old):
    dev=r.Device(BASE)
    if not old:expect=reader(dev)
    verify(dev.call(r.api[3])==1,'allocation')
    if not old:expect(30)
    for name,pix in cases():
        for d in (0,1,0,2,0):
            expected=bool(d) and (not old or name=='regular')
            dev.direction=d
            dev.m.mem_write(r.DESC,struct.pack('<17I',*r.lcd))
            dev.m.mem_write(r.SOURCE,pix.tobytes())
            dev.call(0x2c5c,r.DESC,1,1,0)
            verify(len(dev.drawn)==1 and dev.drawn[0][2]==(r.DEST if expected else r.SOURCE),(name,d,old,dev.drawn))
            verify(dev.m.mem_read(r.SOURCE,r.N)==pix.tobytes(),'source changed')
            if not old:
                expect(90+d if d else 10)
                if d:
                    view=np.rot90(np.frombuffer(dev.m.mem_read(r.DEST,r.N),'<u4').reshape(480,720),1 if d==1 else -1)
                    verify(view[14,15]==pix[12,10],('mode orientation',name,d))
        print('0.3.6' if old else '0.3.12',name,'PASS', 'portrait submitted' if expected or not old or name=='regular' else 'old fallback reproduced')
    if old:return
    for trigger in (r.WAIT,r.CLEAN):
        for d in (1,2):
            def rotate(m,pc,size,u):dev.direction=0
            hook=dev.m.hook_add(uc.UC_HOOK_CODE,rotate,begin=trigger,end=trigger)
            dev.frame(d,False,pixels=r.fixture()[0].tobytes())
            dev.m.hook_del(hook)
            expect(50)
    dev.frame(1,False,desc=r.lcd[:16]+[1]);expect(40)
    r.put32(dev,0xc24dc3dc,1)
    dev.frame(1,False);expect(61)
    dev.set_live()
    dev.frame(2,False,pixels=bytes(r.N));expect(72)
    print('PASS optional reader, descriptor, state, empty, orientation races and both return directions')
if __name__=='__main__' and len(sys.argv)>1:
    saved=r.body,r.api
    raw=r.Path(sys.argv[1]).read_bytes()
    verify(hashlib.sha256(raw).hexdigest()=='04a5cc4fdbaba7b39194a7d760f65735891df9ed463f5ba86b90327eed2d3972','0.3.6')
    r.body,r.api=r.packet(raw)
    replay(True)
    r.body,r.api=saved
if __name__=="__main__":replay(False)
