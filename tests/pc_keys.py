"""Exercise the local CN page dispatcher and Picture Control key routing.

Stop at the original event handler. Separately run the native stage-1
jump table, stopping before each action. No settings or device I/O.
"""
from submenu import r, device, menu, chooser, options, verify, SLOT, ORIGINAL
from run import arm, uc, Path, hashlib, struct, sys

OBJECT = 0xc182d7d0
EVENT = OBJECT + 0x14
STOCK = 0x1035cb37
ACTIVE, OBJECTS = 0xc1829b20, 0xc2020a98
POOL = 0xc0420000
R0, PC, SP, LR = arm.UC_ARM_REG_R0, arm.UC_ARM_REG_PC, arm.UC_ARM_REG_SP, arm.UC_ARM_REG_LR
# Native event order is right, left, up, down. These are dispatch
# destinations in 0x1035c9fa, before any selection or editor action.
ROUTES = (0x1035cac0, 0x1035caba, 0x1035cb10, 0x1035cac6)
ROTATED = {1: (4, 5, 3, 2), 2: (5, 4, 2, 3)}


def test(image, page, grip):
    dev = device(page == 0)
    m = dev.m

    def put(a, v):
        r.put32(dev, a, v)

    def get(a):
        return int.from_bytes(m.mem_read(a, 4), 'little')

    def part(a, n):
        if a >= 0xc1800000:
            a -= 0xc182dfa8 - 0x11ec2d7c
        return image[a - 0x10020000:a - 0x10020000 + n]

    for a in (0x1030f000, 0x10357000, 0x1035c000, 0x10378000):
        m.mem_map(a, 4096, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        m.mem_write(a, part(a, 4096))
    for a in (0xc1829000, 0xc2020000):
        if not any(lo <= a <= hi for lo, hi, _ in m.mem_regions()):
            m.mem_map(a, 4096, uc.UC_PROT_READ)
    m.mem_map(POOL, 0x3000)
    put(POOL, 0x008c053c)
    put(POOL + 4, 1200)
    put(POOL + 8, POOL + 0x1000)
    m.mem_write(OBJECT, part(OBJECT, 0x24))
    verify((get(EVENT - 4), get(EVENT), get(EVENT + 4)) ==
           (0x1035bdbd, STOCK, 0x1035cca9), 'native PC event slot')
    m.reg_write(LR, r.END | 1)
    m.emu_start(0x10357ad5, r.END, count=8)
    verify(m.reg_read(PC) == r.END and m.reg_read(R0) == OBJECT, 'native PC getter')
    # 0x1030f218 / 0x1030f296 install the same object in both contexts.
    for index in (1, 22):
        put(OBJECTS + 4 * index, OBJECT)
    put(ACTIVE, 14 if page == 0 else 3)
    put(0xc201e680, 0)
    put(0xc2023884, 12 << 16 | page)
    put(0xc182e098, (0xc186db40, 0xc186e74c, 0xc186e920)[page])
    put(0xc182e0a4, 0xc2021ca0 if page == 0 else 0xc20204f0)
    put(0xc182e030, (0, 41, 82)[page])
    put(0xc2023af8, 5 if page == 2 else 9)
    root = menu(0, 280, 0xff888888).tobytes()
    strip = chooser(2).tobytes()
    layer = (1, 1, int(page != 1))
    dev.frame(grip, args=layer, pixels=root)
    verify(get(EVENT) == STOCK and get(SLOT) != ORIGINAL, 'root key ownership')
    variant = (0, 1, 2)[page]
    layout = 0xc187ec1c + variant * 24
    verify(struct.unpack('<2H', part(layout + 20, 4)) == (37, 5), 'native PC style')
    put(ACTIVE, 22 if page == 0 else 1)
    put(0xc2022a8c, 0xc2022870)
    put(0xc2022aa4, POOL)

    def stage(number):
        put(0xc182d78c, number << 8 | (int(page == 0) << 16) | variant << 24)
        put(0xc2022aa8, layout if number == 1 else 0xc187f4f8 if number == 2 else 0)

    received = []

    def original(m, addr, size, data):
        received.append(m.reg_read(R0))
        m.reg_write(PC, m.reg_read(LR))

    m.hook_add(uc.UC_HOOK_CODE, original, begin=STOCK - 1, end=STOCK - 1)

    def event(key, expected):
        received.clear()
        m.reg_write(SP, 0x401000)
        m.reg_write(LR, r.END | 1)
        m.reg_write(R0, key)
        # Active-object lookup -> 0x10378a40 -> current object + 0x14.
        m.emu_start(0x1030f60f, r.END, count=2000)
        verify(m.reg_read(PC) == r.END and m.reg_read(SP) == 0x401000, 'event return')
        verify(received == [expected], (page, grip, key, received, expected))

    def check_strip():
        verify(get(SLOT) == ORIGINAL and get(EVENT) != STOCK, 'strip key ownership')
        for base in (2, 0x38):
            for physical, mapped in enumerate(ROTATED[grip]):
                event(base + physical, base + mapped - 2)
                # Start after the native context getter. Execute SUBS,
                # MOVS, CMP, BHS and the actual TBB, before any action.
                m.reg_write(R0 + 5, received[0])
                m.emu_start(0x1035ca03, r.END, count=5)
                verify(m.reg_read(PC) == ROUTES[mapped - 2], 'wrong native action')
        for key in (0x1b, 0x1c, 0x40, 0x41, 0x42, 0x43):
            event(key, key)

    stage(1)
    # Active chooser while the previous grid is briefly visible.
    dev.frame(grip, args=layer, pixels=root)
    check_strip()
    # Deactivated i controls and old count must not mask the chooser.
    put(0xc182dfa4,1)
    put(0xc182e098,0)
    put(0xc182e0a4,0)
    dev.frame(grip, args=layer, pixels=strip)
    check_strip()
    dev.frame(grip, False, pixels=bytes(r.N))
    check_strip()
    # These changes can precede the repaint.
    dev.direction=3-grip
    event(2,2)
    dev.direction=grip
    put(0xc181c778,4)
    event(2,2)
    put(0xc181c778,1)
    put(0xc182dfa4,0)
    put(0xc182e098,(0xc186db40,0xc186e74c,0xc186e920)[page])
    put(0xc182e0a4,0xc2021ca0 if page==0 else 0xc20204f0)
    stage(2)
    event(2,2)
    dev.frame(grip, args=layer, pixels=options().tobytes())
    verify(get(SLOT) == ORIGINAL and get(EVENT) == STOCK, 'editor key release')
    for key in (2, 3, 4, 5, 0x1b):
        event(key, key)
    stage(1)
    dev.frame(grip, args=layer, pixels=strip)
    check_strip()
    dev.frame(0, False, args=layer, pixels=strip)
    verify(get(EVENT) == STOCK, 'horizontal release')
    for key in (2, 3, 4, 5):
        event(key, key)
    dev.frame(grip, args=layer, pixels=strip)
    check_strip()
    stage(0)
    put(ACTIVE, 14 if page == 0 else 3)
    dev.frame(grip, args=layer, pixels=root)
    verify(get(EVENT) == STOCK and get(SLOT) != ORIGINAL, 'back to root')
    verify(m.mem_read(OBJECT, 0x24) == part(OBJECT, 0x24), 'native PC table changed')
    # A foreign callback must survive both registration and release.
    put(ACTIVE,1)
    stage(1)
    put(EVENT,0x1035cca9)
    dev.frame(grip,args=layer,pixels=strip)
    verify(get(EVENT)==0x1035cca9,'replaced foreign PC handler')
    dev.frame(0,False,args=layer,pixels=strip)
    verify(get(EVENT)==0x1035cca9,'released foreign PC handler')
    print('PASS PC dispatch, directions and repeat, OK/dials, editor, landscape, return, page', page, 'grip', grip)


if __name__ == '__main__':
    image = Path(sys.argv[1]).read_bytes()
    verify(hashlib.sha256(image).hexdigest() ==
           'e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8',
           'matching CN image required')
    for page in range(3):
        for grip in (1, 2):
            test(image, page, grip)
