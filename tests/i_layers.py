"""i overlay sequences with no global page stack, simulated RAM and LCD."""
from submenu import device, menu, options, chooser, read, r, np, verify, SLOT, ORIGINAL

PAGE, TOTAL, NAV = 0xc2023884, 0xc20235f4, 0xc182dfa4
ID, DESC, LAYOUT = 0xc182e030, 0xc182e098, 0xc182e0a4
CURRENT, ORDER = 0xc182e324, 0xc2023af8


def test(video, d):
    dev = device(video)
    m = dev.m

    def put(a, v):
        r.put32(dev, a, v)

    def get(a):
        return int.from_bytes(m.mem_read(a, 4), 'little')

    # Menu drawing and the global page stack are distinct. Use both a
    # null stack and a valid stack of depth zero. Never map page pointers.
    if video:
        put(0xc181f930, 0)
    else:
        put(get(0xc181f930) + 8, 0)
    put(0xc201e680, 0)
    put(CURRENT, 0)
    m.mem_write(ORDER, r.struct.pack('<12H', 9, 1, 17, 5, 28, 20, 8, 2, 14, 11, 23, 19))
    layer = (1, 1, 1) if video else (1, 1, 0)
    blank = bytes(r.N)
    grid = menu(0, 280, 0xff888888)
    root_layout, child_layout = ((0xc2021ca0, 0xc2021d68) if video else
                                 (0xc20204f0, 0xc2020680))
    root_desc, child_desc = ((0xc186db40, 0xc186db58) if video else
                             (0xc186e74c, 0xc186e764))

    def root():
        put(PAGE, (12 << 16) | (1 - video))
        put(TOTAL, 12)
        put(NAV, 0)
        put(ID, 0 if video else 41)
        put(DESC, root_desc)
        put(LAYOUT, root_layout)

    def child():
        # Local item 2 on both palettes. The menu has fourteen entries,
        # even when only a subset fits on this LCD frame.
        put(PAGE, (14 << 16) | 5)
        put(TOTAL, 14)
        put(NAV, 3)
        put(ID, 2 if video else 43)
        put(DESC, child_desc)
        put(LAYOUT, child_layout)

    def check_child(panel):
        v = read(dev, d, panel, layer)
        if get(PAGE) & 255 == 5:
            # File-quality page now fills the width with its five columns.
            ys = 198 + (np.arange(176)*5+2)//4
            xs = 60 + (np.arange(480)*5+2)//4
            verify(np.array_equal(v[346:522], panel[np.ix_(ys,xs)]), 'file-page pixels')
        else:
            expected = panel[np.arange(480) % 3 != 1][:, np.arange(720) % 3 != 1]
            verify(np.array_equal(v[200:520], expected), ('child pixels', video, d, get(PAGE)))
        verify(get(SLOT) == ORIGINAL, 'stale root callback on child')

    root()
    dev.frame(d, False, pixels=blank)

    # The live grid surface can predate navigation setup. Do not install
    # input handlers on an incomplete table. Simulate split submissions
    # with no title or footer on the layer containing the icons.
    isolated = grid.copy()
    isolated[:280] = 0
    isolated[425:] = 0
    put(TOTAL, 0)
    early = read(dev, d, isolated, layer)
    verify(get(SLOT) == ORIGINAL, 'premature input registration')
    for i in range(12):
        x, y = i%6*120, 280+i//6*72
        u, v = i%4*120, 438+i//4*72
        verify(np.array_equal(early[v:v+72,u:u+120], grid[y:y+72,x:x+120]), 'early grid')
    put(TOTAL, 12)
    verify(np.array_equal(early, read(dev, d, isolated, layer)), 'late navigation changed grid')
    verify(get(SLOT) != ORIGINAL, 'missing late input registration')

    # The second byte of PAGE is not part of either the ID or item count.
    def change_padding(m, addr, size, user):
        put(PAGE, get(PAGE) ^ 0x8000)

    hook = m.hook_add(r.uc.UC_HOOK_CODE, change_padding, begin=r.CLEAN, end=r.CLEAN)
    try:
        expected = read(dev, d, grid, layer)
    finally:
        m.hook_del(hook)
    verify(get(PAGE) & 0x8000 and get(SLOT) != ORIGINAL, 'root padding or navigation')
    verify(np.array_equal(expected[438:510, :120], grid[280:352, :120]), 'root tile')
    dev.frame(d, False, pixels=blank)
    if video:
        verify(get(SLOT) != ORIGINAL, 'movie overlay lost navigation on blank layer')
    child()
    dev.frame(d, False, pixels=blank)
    check_child(options())
    dev.frame(d, False, pixels=blank)
    check_child(options())
    put(DESC, 0)
    dev.frame(d, False, args=layer, pixels=options().tobytes())
    verify(get(SLOT) == ORIGINAL, 'missing child descriptor')
    root()
    verify(np.array_equal(read(dev, d, grid, layer), expected), 'back to i')
    verify(get(SLOT) != ORIGINAL, 'back to i keys')

    # Special item 9 delegates to a separate chooser. The counters can
    # still name the root while the rendered page is a single filmstrip.
    check_child(chooser(0))
    check_child(chooser(4))
    root()
    verify(np.array_equal(read(dev, d, grid, layer), expected), 'return from preview')
    verify(get(SLOT) != ORIGINAL, 'return from preview keys')
    dev.frame(0, False, pixels=grid.tobytes())
    verify(get(SLOT) == ORIGINAL, 'landscape release')
    print('PASS early grid, split labels, zero-depth i overlay, padding, blank layers, list, cleared descriptor, '
          'item 9 strip and return, video', video, 'grip', d)


def video_root(d):
    from imenu import movie
    dev=device(True)
    dev.set_live()
    r.clear_menu(dev)
    dev.frame(d,pixels=movie()[0].tobytes())
    # The video i palette has its own root route, independent cursor,
    # and the same twelve source rectangles. No global MENU stack.
    for addr,value in [(0xc201e680,0),(PAGE,0xc0002),(TOTAL,12),(NAV,0),
                       (ID,82),(DESC,0xc186e920),(LAYOUT,0xc20204f0),
                       (CURRENT,255),(CURRENT+4,5)]:
        r.put32(dev,addr,value)
    def check(panel, layer):
        view=read(dev,d,panel,layer)
        for i in range(12):
            x,y=(i%6)*120,280+(i//6)*72
            u,v=(i%4)*120,438+(i//4)*72
            verify(np.array_equal(view[v:v+72,u:u+120],panel[y:y+72,x:x+120]),'page 2 tile')
        verify(int.from_bytes(dev.m.mem_read(SLOT,4),'little')!=ORIGINAL,'video keys')
    panel=menu(5,280,0xff888888)
    check(panel,(1,1,0))
    # Texture on both sides of dividers was mistaken for thumbnails.
    dense=panel.copy()
    for x in range(120,720,120):
        dense[302:343,x-16:x+16]=np.random.default_rng(x).integers(
            0xff000000,2**32,(41,32),dtype='<u4')
    check(dense,(1,1,1))
    # Thin glyphs deliberately fall between the first set of samples.
    sparse=menu(-1,280,0xff888888)
    for i in range(12):
        x,y=(i%6)*120,280+(i//6)*72
        sparse[y+2:y+72,x+2:x+120]=0
        sparse[y+10:y+64:6,x+18:x+93]=0xffeeeeee-i
    check(sparse,(1,1,0))
    print('PASS movie HUD to page 2, independent cursor, dense and thin glyphs, grip',d)


if __name__ == '__main__':
    for video in (0, 1):
        for d in (1, 2):
            test(video, d)
    for d in (1,2):video_root(d)
