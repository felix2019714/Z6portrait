"""Card files only. Run with ziglang==0.13.0 and pyelftools==0.32."""
import struct, binascii, subprocess, sys, tempfile, os
from pathlib import Path
from elftools.elf.elffile import ELFFile
import ziglang

ROOT=Path(__file__).resolve().parent.parent
ZIG=Path(ziglang.__file__).parent/('zig.exe' if os.name=='nt' else 'zig')

def check(test,detail):
    if not test: raise RuntimeError(detail)

def build(tmp):
    def run(*args):
        subprocess.run([ZIG,*args],cwd=ROOT/'src',check=True)
    obj=tmp/'grid.o'
    elf=tmp/'grid.elf'
    run('cc','-target','thumb-freestanding-eabi','-mcpu=cortex_a9-neon','-mthumb',
        '-mfloat-abi=soft','-ffreestanding','-fno-builtin','-fno-stack-protector',
        '-fno-unwind-tables','-fno-asynchronous-unwind-tables','-fpie','-Oz',
        '-fno-inline','-Wall','-Werror','-c','grid.c','-o',obj)
    run('ld.lld','-T','grid.ld','--no-undefined','--fatal-warnings',obj,'-o',elf)
    body=bytearray(16384)
    with elf.open('rb') as f:
        image=ELFFile(f)
        check(image['e_machine']=='EM_ARM' and image.little_endian,'architecture')
        symbols={s.name:s['st_value'] for s in image.get_section_by_name('.symtab').iter_symbols()}
        for s in image.iter_sections():
            check(s['sh_type'] not in ('SHT_REL','SHT_RELA'),'relocation')
            if not s['sh_flags']&2: continue
            check(s.name in ('.entry','.init','.nav','.api','.guide','.state','.layout','.report','.itrace','.touch'),s.name)
            off=s['sh_addr']
            check(off+s['sh_size']<=len(body),'overflow')
            print(s.name,hex(off),s['sh_size'])
            if s.name not in ('.state','.report','.itrace'): body[off:off+s['sh_size']]=s.data()
        check([symbols[x] for x in ['idle','init','guide_submit']]==[1,17,0x2c5d],'fixed entry')
        names='none none grid_text grid_boot grid_count none grid_view none none'.split()
        offsets=[symbols[x]-1 for x in names]
        check(all(0x1f10<=x<0x2c5c and not x%2 for x in offsets),'exports')
    check(symbols['menu_note']==0x3ee8,'menu diagnostic placement')
    struct.pack_into('<I',body,0x3eec,0x49333131)
    check(symbols['report']==0x3ef0,'status placement')
    struct.pack_into('<II',body,0x3ef8,0x37474450,0x3143525a)
    pair=0x45564e47
    struct.pack_into('<I',body,0x8e4,pair)
    struct.pack_into('<15I',body,0x1eb4,0x31584947,pair,9,0x1400,*offsets,0x3247584e,0x2c5c)
    data=bytearray(struct.pack('<8I',0x4352365a,2,0x03800600,0,len(body),0,0,0))+body
    struct.pack_into('<I',data,20,binascii.crc_hqx(data,0))
    (ROOT/'modules'/'Grid.BIN').write_bytes(data)
    print('Grid.BIN',len(data),'bytes')
    subprocess.run([sys.executable,ROOT/'src/numerals.py'],check=True)
    for source,folder in [('battery.c','modules'),('diagnostic.c','optional'),('menu_reader.c','i-only')]:
        (ROOT/folder).mkdir(exist_ok=True)
        run('cc','-target','thumb-freestanding-eabi','-mcpu=cortex_a9-neon','-mthumb',
            '-mfloat-abi=soft','-ffreestanding','-fno-builtin','-fno-stack-protector',
            '-fno-unwind-tables','-fno-asynchronous-unwind-tables','-fpie','-fno-vectorize','-fno-slp-vectorize','-Oz',
            '-Wall','-Werror','-c',source,'-o',obj)
        run('ld.lld','-T','battery.ld','--no-undefined','--fatal-warnings',obj,'-o',elf)
        with elf.open('rb') as f:
            image=ELFFile(f)
            check(image['e_entry']==65,'battery entry')
            sym={s.name:s['st_value'] for s in image.get_section_by_name('.symtab').iter_symbols()}
            check(sym['draw']==0x81 and sym['panel_api']==0x101,'paired panel entry')
            for s in image.iter_sections():
                check(s['sh_type'] not in ('SHT_REL','SHT_RELA'),'battery relocation')
                if s['sh_flags']&2: check(s.name=='.module' and s['sh_addr']==64,'battery section')
            code=image.get_section_by_name('.module').data()
        body=bytearray(16384)
        body[:12]=b'BRD3IM301NAP'
        body[64:64+len(code)]=code
        data=bytearray(struct.pack('<8I',0x4352365a,2,0x03800600,64,len(body),0,0,0))+body
        struct.pack_into('<I',data,20,binascii.crc_hqx(data,0))
        (ROOT/folder/'BATDISP.BIN').write_bytes(data)
        print('BATDISP.BIN',len(data),'bytes')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        build(Path(tmp))
