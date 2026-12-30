"""Run the local CN hit tester on simulated Picture Control LCD widgets.

The app context, pool and widgets are simulated. Read the five LCD
rectangles, menu item descriptors and hit-testing code from the local CN
file. Never dispatch an action or change any settings.
"""
from run import Path, hashlib, sys, arm, uc, struct
from submenu import r, device, menu, chooser, verify, SLOT, ORIGINAL, read, np

CN_SHA256 = 'e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8'
POOL, ENTRIES, POINT, WIDGETS = 0xc0420000, 0xc0421000, 0xc0423000, 0xc0424000
MIRROR = 0xc2022a80
SURFACE = 0xc2022870
NATIVE = 0x11470564


def test(image, variant):
    video = variant != 0
    dev = device(video)
    m = dev.m

    def put(a, v):
        r.put32(dev, a, v)

    def word(a):
        return int.from_bytes(m.mem_read(a, 4), 'little')

    def part(a, n):
        if a >= 0xc1800000:
            a -= 0xc182dfa8 - 0x11ec2d7c  # initialized data image
        return image[a - 0x10020000:a - 0x10020000 + n]

    for addr in (0x10163000, 0x104bf000, 0x11470000):
        m.mem_map(addr, 4096, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        m.mem_write(addr, part(addr, 4096))
    m.mem_write(0x10164148, part(0x10164148, 50))
    if not any(lo <= MIRROR <= hi for lo, hi, _ in m.mem_regions()):
        m.mem_map(MIRROR & -4096, 4096, uc.UC_PROT_READ)
    m.mem_map(POOL, 0x8000)
    put(0xc181f930, 0)
    put(0xc201e680, 0)
    put(0xc2023af8, 9)
    root = menu(0, 280, 0xff888888).tobytes()
    layer = (1, 1, 1) if video else (1, 1, 0)
    dev.frame(1, args=layer, pixels=root)
    verify(word(SLOT) != ORIGINAL, 'root did not bind')

    layout = 0xc187ec1c + 24 * variant
    _, positions, _, items, _, count, visible = struct.unpack('<5I2H', part(layout, 24))
    verify((count, visible) == (37, 5), 'expected 37 entries and 5 visible')
    verify(int.from_bytes(part(positions + 4, 4), 'little') == NATIVE, 'unexpected LCD style')
    put(POOL, 0x008c053c)
    put(POOL + 4, 1200)
    put(POOL + 8, ENTRIES)
    put(0xc182d78c, variant << 16)
    for ctx in (MIRROR, 0xc182d7f4 if video else 0xc201e674):
        put(ctx + 12, SURFACE)
        put(ctx + 36, POOL)
        put(ctx + 40, layout)
    slots = [WIDGETS + i * 0x140 for i in range(count)]
    for i, w in enumerate(slots):
        # Native item constructor 0x1035b712 and visible-page layout
        # 0x10404cbe. Empty +70 uses +10 as the native hit rectangle.
        item, _, _, _, flags, _, uid = struct.unpack('<7I', part(items + 28 * i, 28))
        verify(uid == 0x8000 + i, 'unexpected item ID')
        put(ENTRIES + (1200 + i) * 4, w)
        put(w, uid)
        put(w + 4, 15)
        put(w + 8, item)
        put(w + 12, 2)
        m.mem_write(w + 16, part(NATIVE + 8 * (i % visible), 8))
        put(w + 0x28, 1)
        put(w + 0x2c, 1)
        put(w + 0x48, SURFACE)
        put(w + 0x80, 1)
        put(w + 0x84, 0x1038617d)
        put(w + 0x88, 0x890261 | (0x2000000 if flags & 0x20000000 else 0))

    def hit(w, x, y):
        m.mem_write(POINT, struct.pack('<hh', x, y))
        m.reg_write(arm.UC_ARM_REG_SP, 0x400fc0)
        m.reg_write(arm.UC_ARM_REG_LR, r.END | 1)
        m.reg_write(arm.UC_ARM_REG_R0, w)
        m.reg_write(arm.UC_ARM_REG_R1, POINT)
        m.emu_start(0x104bf9bb, r.END, count=256)
        verify(m.reg_read(arm.UC_ARM_REG_PC) == r.END, 'native hit tester did not return')
        return m.reg_read(arm.UC_ARM_REG_R0)

    def snapshot():
        return bytes(m.mem_read(WIDGETS, 0x140 * count))

    original = snapshot()
    panel = chooser(0).tobytes()
    for w in slots[:visible]:
        l, t, right, bottom = struct.unpack('<4h', m.mem_read(w + 16, 8))
        verify(hit(w, l, t) and hit(w, right, bottom), 'native hit fallback')
    put(MIRROR + 40, 0)
    dev.frame(1, args=layer, pixels=panel)
    verify(snapshot() == original, 'unknown mirrored layout')
    put(MIRROR + 40, layout)
    # The separate chooser may outlive the twelve-slot i counters.
    # Only the active rear mirror can identify this case.
    if variant == 2:
        r.clear_menu(dev)
    for d in (1, 2):
        saved = word(0xc182dfb4)
        put(0xc182dfb4, 0)
        dev.frame(d, args=layer, pixels=panel)
        put(0xc182dfb4, saved)
        verify(snapshot() != original, 'Picture Control depends on root direction-table entry')
        verify(word(SLOT) == ORIGINAL, 'root callback in chooser')
        shown = snapshot()
        # Rebuilt preview after rendering and before a blank pass.
        m.mem_write(slots[0] + 0x70, bytes(8))
        dev.frame(d, False, pixels=bytes(r.N))
        verify(snapshot() == shown, 'blank pass did not refresh Picture Control touch')
        for i, w in enumerate(slots):
            l, t, right, bottom = struct.unpack('<4h', part(NATIVE + 8 * (i % visible), 8))
            # Derive bounds from the exact source samples, independent of
            # the firmware module's integer edge arithmetic.
            us = [u for u in range(480) if l <= (3*u+1)//2 <= right]
            vs = [200+v for v in range(320) if t <= (3*v+1)//2 <= bottom]
            for u, v, inside in ((us[0], vs[0], 1), (us[-1], vs[-1], 1),
                                 (us[len(us)//2], vs[len(vs)//2], 1),
                                 (us[0]-1, vs[0], 0), (us[-1]+1, vs[-1], 0),
                                 (us[0], vs[0]-1, 0), (us[-1], vs[-1]+1, 0)):
                x, y = (719-v, u) if d == 1 else (v, 479-u)
                verify(hit(w, x, y) == inside, ('native hit', variant, i, d, x, y, inside))
        after = bytearray(snapshot())
        for i in range(count):
            offset = i * 0x140 + 0x70
            after[offset:offset+8] = bytes(8)
        verify(after == original, 'paint, control state or command changed')
        # A final page can show one preview. Low-contrast previews also
        # need to stay upright without two textured grid separators.
        for n in (1, 5):
            strip = chooser(0, n)
            if n == 5:
                for k in range(n):
                    x = 64 + 120*k
                    strip[289:355, x:x+112] = 0xff323232 + 0x010101*k
            upright = read(dev, d, strip, layer)
            scaled = strip[np.arange(480) % 3 != 1][:, np.arange(720) % 3 != 1]
            verify(np.array_equal(upright[200:520], scaled), ('partial or flat strip', n, variant, d))
            verify(word(SLOT) == ORIGINAL, 'stale root callback on final page')
            x, y = (301, 80) if d == 1 else (418, 399)
            verify(hit(slots[0], x, y), 'first preview lost its hit area')
        from pc_detail import details
        put(0xc182d78c, (variant << 16) | (2 << 8))
        edit = details(4)
        actual = read(dev,d,edit,layer)
        verify(np.array_equal(actual[200:520],edit[np.arange(480)%3!=1][:,np.arange(720)%3!=1]),'editor split')
        verify(snapshot()==original and word(SLOT)==ORIGINAL,'thumbnail touches or grid keys in editor')
        put(0xc182d78c, (variant << 16) | (1 << 8))
        dev.frame(d,args=layer,pixels=panel)
        verify(snapshot()!=original,'chooser hit areas not restored after editing')
        # Early LCD pass: native context published before the mirror.
        # Simulate a rebuilt strip with native extra padding and verify
        # the actual expanded hit test, not just the stored rectangles.
        dev.frame(0, False, args=layer, pixels=panel)
        put(MIRROR+36,0)
        put(0xc182dfa4,1)
        put(0xc182e098,0)
        r.put32(dev,0xc181f930,0xc0410000)
        put(0xc0410008,1)
        for w in slots:
            put(w+0x78,34)
            put(w+0x7c,0x000a0014)
        padded=snapshot()
        dev.frame(d,args=layer,pixels=panel)
        for w in slots[:5]:
            l,t,right,bottom=struct.unpack('<4h', m.mem_read(w+16,8))
            u0,u1=(2*l+1)//3,(2*right)//3
            v0,v1=200+(2*t+1)//3,200+(2*bottom)//3
            for u,v,want in ((u0,v0,1),(u1,v1,1),(u0-1,v0,0),(u0,v0-1,0),
                             (u1+1,v1,0),(u1,v1+1,0)):
                x,y=(719-v,u) if d==1 else (v,479-u)
                verify(hit(w,x,y)==want,('early padded hit',variant,d,u,v,want))
        dev.frame(0,False,args=layer,pixels=panel)
        verify(snapshot()==padded,'native padding not restored')
        m.mem_write(WIDGETS,original)
        put(MIRROR+36,POOL)
        put(0xc182dfa4,0)
        put(0xc181f930,0)
        dev.frame(d,args=layer,pixels=panel)
    dev.frame(0, False, args=layer, pixels=panel)
    verify(snapshot() == original, 'landscape did not restore native fallback')
    dev.frame(1, args=layer, pixels=panel)
    verify(snapshot() != original, 'portrait touch was not restored')
    r.root_menu(dev, video)
    dev.frame(1, args=layer, pixels=root)
    verify(snapshot() == original, 'return to i did not restore native fallback')
    # A replacement widget and an already-owned rectangle must be left
    # alone even if the previous pool and layout are still present.
    put(slots[0] + 0x88, 0)
    put(slots[1] + 0x70, 0x120012)
    put(slots[1] + 0x74, 0x780078)
    unchanged = snapshot()[:2 * 0x140]
    dev.frame(1, args=layer, pixels=panel)
    verify(snapshot()[:2 * 0x140] == unchanged, 'foreign action or rectangle changed')
    print('PASS Picture Control, native hit edges and centres, 37 simulated controls, single/flat previews, '
          'both grips, landscape and return, style', hex(layout))


if __name__ == '__main__':
    source = Path(sys.argv[1]).read_bytes()
    verify(hashlib.sha256(source).hexdigest() == CN_SHA256, 'matching local CN image required')
    for style in range(3):
        test(source, style)
