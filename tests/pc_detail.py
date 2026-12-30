"""Picture Control detail after a directional key, with stale root counters.
The slider surface is synthetic. No directional event is sent to a camera.
"""
from submenu import device, menu, chooser, read, SLOT, ORIGINAL, verify, np, r


def details(position):
    # A long horizontal scale near the stock middle rule fooled i_row().
    # Neither the labels nor the scale may be cut at a 120-pixel pitch.
    p = np.full((480, 720), 0x18000000, dtype='<u4')
    fg, accent = 0xffeeeeee, 0xff11cefe
    p[232:263, 280:458] = fg
    p[276:420, 12:708] = 0xc0202020
    p[276:278, 12:708] = p[418:420, 12:708] = fg
    p[276:420, 12:14] = p[276:420, 706:708] = fg
    for x in (52, 483):
        for j in range(6):
            p[293:318, x+30*j:x+30*j+21] = fg-j
    p[352:355, 46:674] = fg
    for x in range(48, 674, 52):
        p[352:365, x:x+3] = fg
    x = 48+52*position
    for k in range(12):
        p[366+k, x-k:x+k+1] = accent
    for i in range(7):
        x = 31+94*i
        p[383:412, x:x+74] = accent if i == position % 7 else fg
        p[385:410, x+2:x+72] = 0xff202025+i
        p[388:407, x+18:x+51] = fg-i
    p[433:471, 294:387] = p[433:471, 414:545] = fg
    return p


def test(video, d, retained, reproduce=False):
    dev = device(bool(video))
    m = dev.m
    layer = (1, 1, int(bool(video)))
    def put(addr, value):
        r.put32(dev, addr, value)
    def nav():
        return int.from_bytes(m.mem_read(SLOT, 4), 'little')
    def mirror(active):
        put(0xc2022a8c, 0xc2022870 if active else 0)
        put(0xc2022aa4, 0xc0420000 if active else 0)
        put(0xc2022aa8, (0xc187ec34 if video else 0xc187ec1c) if active else 0)
    def whole(panel):
        view = read(dev, d, panel, layer)
        ref = panel[np.arange(480) % 3 != 1][:, np.arange(720) % 3 != 1]
        verify(np.array_equal(view[200:520], ref), ('broken continuous panel', video, d, retained))
        verify(nav() == ORIGINAL, 'detail still owns grid navigation')
    m.mem_map(0xc0420000, 4096, r.uc.UC_PROT_READ)
    put(0xc201e680, 0)
    # Use a non-default slot and the same twelve counters throughout.
    put(0xc182e324, 7)
    m.mem_write(0xc2023af8, r.struct.pack('<12H', 1,2,3,4,5,6,7,9,8,10,11,12))
    if video==2:
        put(0xc2023884,(12<<16)|2)
        put(0xc182e098,0xc186e920)
        put(0xc182e0a4,0xc20204f0)
        put(0xc182e324,0xff)
        put(0xc182e328,7)
        m.mem_write(0xc2023af8, r.struct.pack('<12H', 1,2,3,4,9,6,7,5,8,10,11,12))
    first = menu(7, 280, 0xff888888)
    before = read(dev, d, first, layer)
    bound = nav()
    verify(bound != ORIGINAL, 'missing grid navigation')
    mirror(True)
    whole(chooser(1))
    mirror(retained)
    if reproduce:
        panel = details(3)
        view = read(dev, d, panel, layer)
        for i in range(12):
            u, v = i%4*120, 438+i//4*72
            x, y = i%6*120, 280+i//6*72
            verify(np.array_equal(view[v:v+72,u:u+120], panel[y:y+72,x:x+120]), 'baseline slicing')
        verify(nav() == bound, 'baseline navigation')
        print('Reproduced 12 sliced slider tiles', video, d, retained)
        return
    for position in (3, 8):
        whole(details(position))
    # Force an apparent six-by-two grid inside the editor. Native editor
    # state and seven layout records must outrank even strong grid lines.
    dense=details(4)
    for x in range(120,720,120):dense[280:425,x:x+2]=0xffbbbbbb
    put(0xc182d78c,2<<8)
    whole(dense)
    put(0xc182d78c,0)
    mirror(True)
    for style in range(7):
        put(0xc2022aa8,0xc187f4e0+24*style)
        whole(dense)
    # The old layout address can outlive the chooser pool.
    put(0xc2022aa4,0)
    verify(np.array_equal(read(dev,d,first,layer),before),'released editor captured grid')
    mirror(True)
    whole(chooser(2))
    verify(np.array_equal(read(dev, d, first, layer), before), 'grid not restored')
    verify(nav() == bound, 'grid keys not restored')
    dev.frame(0, False, args=layer, pixels=first.tobytes())
    verify(nav() == ORIGINAL, 'landscape kept direction callback')
    print('PASS continuous slider, native state, seven editor layouts, chooser, grid, landscape, page', (1,0,2)[video],'grip',d,'mirror',retained)


if __name__ == '__main__':
    for movie in (0, 1, 2):
        for direction in (1, 2):
            for retained in (False, True):
                test(movie, direction, retained)
