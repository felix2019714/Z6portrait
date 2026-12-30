"""Offline check for the Z6portrait v0.3.30 BATDISP file only.
Python 3.10+, unicorn==2.1.4. No camera access or firmware needed.
"""
from pathlib import Path
import struct
import hashlib
import binascii
import unicorn as uc
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_SP

EXPECTED = '5bc27f385348c4efad8ee59411fb6f425cbf76f27e2db4ca315ea349ffb89fd6'
SNAP, DRAW, DRAIN = 0x101fbd86, 0x10432350, 0x10451b2e
STATE = 0xc180ad88
MASK, DESC, END = 0xc0100000, 0xc0101000, 0x600000
STOCK = bytes([43])*2048
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from numerals import masks
GLYPHS=list(masks())
OUTPUT={}
def require(ok, info):
    if not ok:
        raise ValueError(info)

def load():
    buf = bytearray(Path(__file__).with_name('BATDISP.BIN').read_bytes())
    require(hashlib.sha256(buf).hexdigest()==EXPECTED, 'Unexpected SHA-256')
    head = struct.unpack_from('<8I',buf)
    require(head[:5]==(0x4352365a,2,0x03800600,64,16384) and head[6:]==(0,0), 'Header')
    require(len(buf)==16416 and buf[32:36]==b'BRD3', 'Size/identifier')
    buf[20:24]=bytes(4)
    require(binascii.crc_hqx(buf,0)==head[5], 'CRC')
    print(f'SHA-256 OK | Z6RC / BRD3 | CRC16 {head[5]:04X} OK | {len(buf)} bytes')
    return bytes(buf[32:])

def expected(n, edge):
    out = bytearray(STOCK)
    for y in range(9,23):
        out[y*64+12:y*64+56]=bytes(44)
    symbols=[int(c) for c in str(n)]+[10]
    base=34-5*len(symbols)
    for j,d in enumerate(symbols):
        for k,a in enumerate(GLYPHS[d]):
            if not a:continue
            row,col=divmod(k,10)
            for y in range(10+row-edge,11+row+edge):
                for x in range(base+j*10+col-edge,base+j*10+col+edge+1):
                    out[64*y+x]=max(out[64*y+x],a)
    return out
def test(body,base):
    cpu=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_THUMB)
    for p,size in [(base,16384),(0x700000,65536),(END,4096),(MASK,8192),
                   (STATE & ~4095,4096)]+[(a & ~4095,4096) for a in (SNAP,DRAW,DRAIN)]:
        cpu.mem_map(p,size)
    cpu.mem_write(base,body)
    cpu.mem_write(MASK,STOCK)
    events=[]
    def service(u,pc,size,data):
        r0=u.reg_read(UC_ARM_REG_R0)
        if pc==SNAP:
            snap=bytearray(56)
            snap[0]=present
            snap[9]=1
            struct.pack_into('<I',snap,24,charge)
            u.mem_write(r0,bytes(snap))
        elif pc==DRAW:
            actual=u.mem_read(r0,88)
            addr=struct.unpack_from('<I',actual,8)[0]
            actual[8:12]=desc[8:12]
            require(actual==desc,'Changed unrelated image fields')
            events.append((addr,u.mem_read(addr,2048)))
        else:
            events.append('drain')
    for a in (SNAP,DRAW,DRAIN):
        cpu.mem_write(a,b'\x70\x47')  # Thumb BX LR, simulated service returns.
        cpu.hook_add(uc.UC_HOOK_CODE,service,begin=a,end=a)
    def invoke(fn):
        cpu.reg_write(UC_ARM_REG_SP,0x70fff0)
        cpu.reg_write(UC_ARM_REG_LR,END|1)
        cpu.reg_write(UC_ARM_REG_R0,DESC)
        try: cpu.emu_start(fn,END,count=240000)
        except uc.UcError:
            addr=cpu.reg_read(UC_ARM_REG_PC)
            print(hex(fn),hex(addr),cpu.mem_read(addr,16).hex())
            raise
        require(cpu.reg_read(UC_ARM_REG_PC)==END,'Callback did not return')
        return cpu.reg_read(UC_ARM_REG_R0)
    callback=invoke(base+65)
    require(callback&1 and base<callback<base+len(body),'Callback range')
    cases=[(n,e,1,2,396) for n in range(101) for e in (0,1)]
    fallbacks=[(101,0,1,2,396),(0xffffffff,1,1,2,396),(32,0,0,2,396),
               (32,0,1,0,396),(32,0,1,2,395)]
    for idx,(charge,edge,present,state,y) in enumerate(cases+fallbacks):
        desc=bytearray(88)
        struct.pack_into('<4I8hI',desc,0,1,7,MASK,0,0,0,60,32,2,y,62,428,
                         255 if edge else 0xffffffff)
        struct.pack_into('<II',desc,72,64,32)
        cpu.mem_write(DESC,bytes(desc))
        cpu.mem_write(STATE,bytes([state]))
        events.clear()
        invoke(callback)
        require(cpu.mem_read(MASK,2048)==STOCK and cpu.mem_read(DESC,88)==desc,'Input changed')
        if idx<len(cases):
            require(len(events)==2 and events[1]=='drain','Draw order')
            addr,data=events[0]
            require(base<=addr<=base+len(body)-2048 and addr%64==0,'Mask allocation')
            OUTPUT[(charge,edge)]=bytes(data)
            require(data==expected(charge,edge),f'Pixels at {charge}, edge={edge}')
        else:
            require(events==[(MASK,STOCK)],f'Fallback {idx}')
    print(f'{base:#x}: {len(cases)} pixel checks + {len(fallbacks)} fallback checks OK')

if __name__=='__main__':
    body=load()
    for start in (0x100000,0x330000):
        test(body,start)
    assert len(set(OUTPUT.values()))==202
    from PIL import Image,ImageDraw
    out=Image.new('RGB',(960,310),'#15181b')
    draw=ImageDraw.Draw(out)
    for i,n in enumerate((100,85,50,20,9,0)):
        box=Image.new('RGB',(64,32),'#33383c')
        d=ImageDraw.Draw(box)
        d.rounded_rectangle((8,5,59,26),radius=3,outline='white',width=2)
        d.rectangle((4,12,6,19),fill='white')
        for edge in (1,0):
            values=OUTPUT[n,edge]
            box.paste('black' if edge else 'white',(12,9,56,23),
                      Image.frombytes('L',(64,32),values).crop((12,9,56,23)))
        out.paste(box.resize((256,128),Image.Resampling.NEAREST),(26+i%3*320,18+i//3*146))
    out.save(Path(__file__).resolve().parents[1]/'battery-test.png')
    print('PASS | ARM emulation with mock services only | No camera or loader tested')
