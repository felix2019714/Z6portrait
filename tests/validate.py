"""Run the upstream grid_validate assembly separately from the Python checker."""
from pathlib import Path
import os,struct,subprocess,tempfile
import ziglang
from elftools.elf.elffile import ELFFile
import unicorn as uc
from unicorn.arm_const import UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_PC
here=Path(__file__).resolve().parent
zig=Path(ziglang.__file__).parent/('zig.exe' if os.name=='nt' else 'zig')
with tempfile.TemporaryDirectory() as t:
    o=Path(t)/'check.o'
    subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_a9','-mthumb',
                    '-c',here/'validate.s','-o',o],check=True)
    with o.open('rb') as f:
        e=ELFFile(f)
        code=e.get_section_by_name('.text').data()
m=uc.Uc(uc.UC_ARCH_ARM,uc.UC_MODE_THUMB)
m.mem_map(0x10000,4096)
m.mem_write(0x10000,code)
m.mem_map(0x20000,16384,uc.UC_PROT_READ)
data=(here.parent/'modules/Grid.BIN').read_bytes()[32:]
for pos in [None,0x8e4,*range(0x1eb4,0x1ee8,4)]:
    bad=bytearray(data)
    if pos is not None:struct.pack_into('<I',bad,pos,0)
    m.mem_write(0x20000,bytes(bad))
    m.reg_write(UC_ARM_REG_R0,0x20000)
    m.reg_write(UC_ARM_REG_LR,0x10f01)
    m.emu_start(0x10001,0x10f00,count=500)
    if m.reg_read(UC_ARM_REG_PC)!=0x10f00 or m.reg_read(UC_ARM_REG_R0)!=int(pos is None):
        raise ValueError(f'upstream validator: {pos}')
print('Upstream ARM grid_validate: accepted Grid body and rejected 14 malformed bodies.')
