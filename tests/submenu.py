"""Compiled Grid: continuous portrait i submenus, fallback and key release."""
from imenu import r,verify,enter,menu,movie as movie_fixture,np,STACK,replay
import sys,hashlib

SLOT=0xc182dfac
ORIGINAL=0x1046cd75
def device(movie):
    dev=r.Device(replay.BASE)
    verify(dev.call(r.api[3])==1,'boot')
    dev.m.mem_map(STACK,4096,r.uc.UC_PROT_READ)
    dev.m.mem_map(0xc1829000,4096,r.uc.UC_PROT_READ)
    r.root_menu(dev,movie)
    enter(dev)
    return dev

def chooser(selected,count=5):
    # Five continuous previews straddle all five apparent i separators.
    p=np.full((480,720),0x18000000,dtype='<u4')
    p[236:269,332:388]=0xffeeeeee
    p[280:283]=0xff808080
    p[399:401]=0xff808080
    for i in range(count):
        x=i*120+60
        p[289:355,x+4:x+116]=np.random.default_rng(i).integers(
            0xff000000,2**32,(66,112),dtype='<u4')
        p[355:397,x+4:x+116]=0xff11cefe if i==selected else 0xff121212
        p[364:389,x+44:x+76]=0xff222222 if i==selected else 0xffeeeeee
        p[284:399,x:x+2]=0xff909090
    p[330:344,24:38]=p[330:344,682:696]=0xffaaaaaa
    p[406:414,300:420:18]=0xffaaaaaa
    for x in (310,420,530):p[432:474,x:x+98]=0xffefefef
    return p

def options():
    # A vertical list rather than a strip of photos. Mark all four corners
    # independently so even one lost source edge or a mirrored axis fails.
    p=np.full((480,720),0x22000000,dtype='<u4')
    p[15:42,215:505]=0xffeeeeee
    for i in range(6):
        y=175+40*i
        p[y:y+36,90:630]=0xff11cefe if i==3 else 0xff222222
        p[y+5:y+31,120:348+i*33]=0xffccdd00+i
    p[430:472,15:64]=0xffaabbcc
    p[430:472,489:703]=0xffccddee
    p[0,0],p[0,-1],p[-1,0],p[-1,-1]=range(0xff000001,0xff000005)
    return p

def read(dev,d,p,args=(1,1,0)):
    data=dev.frame(d,args=args,pixels=p.tobytes())
    verify(dev.m.mem_read(r.SOURCE,r.N)==p.tobytes(),'stock source changed')
    return np.rot90(np.frombuffer(data,'<u4').reshape(480,720),1 if d==1 else -1)

def baseline(path):
    data=r.Path(path).read_bytes()
    verify(hashlib.sha256(data).hexdigest()=='a19fa1a01ace3e648ec5294437bfa5146baffbea14d0af88af62e591a8190ac5','v0.3.19 required')
    old=r.body,r.api
    try:
        r.body,r.api=r.packet(data)
        dev=device(0)
        panel=chooser(0)
        out=read(dev,1,panel)
        verify(np.array_equal(out[438:510,:480],panel[280:352,:480]),'first four pieces')
        verify(np.array_equal(out[510:582,:240],panel[280:352,480:]),'wrapped right pieces')
        print('Reproduced 6x2 slicing of a single thumbnail strip on v0.3.19, synthetic stale 12-item state.')
    finally:r.body,r.api=old


def test(video,d):
    dev=device(video)
    ctrl=dev.m
    grid=menu(5,280,0xff888888)
    def callback():return int.from_bytes(ctrl.mem_read(SLOT,4),'little')
    def state(page,count,total):
        r.put32(dev,0xc2023884,(count<<16)|page)
        r.put32(dev,0xc20235f4,total)
    def leave_alone(panel,args=(1,1,0)):
        raw=panel.tobytes()
        dev.frame(d,False,pixels=raw,args=args)
        verify(ctrl.mem_read(r.SOURCE,r.N)==raw and r.CLEAN not in dev.calls,'subpage was drawn')
        verify(callback()==ORIGINAL,'subpage navigation still active')
    def portrait(panel,args=(1,1,0)):
        view=read(dev,d,panel,args)
        # Independent 3:2 reference. Drop the centre of every triple,
        # retaining both endpoints including source x=719 and y=479.
        expected=panel[np.arange(480)%3!=1][:,np.arange(720)%3!=1]
        verify(np.array_equal(view[200:520],expected),('portrait page',video,d,args))
        verify(np.all(view[:200]==panel[10,10]) and np.all(view[520:]==panel[10,10]),
               'stale pixels in portrait margins')
        verify(callback()==ORIGINAL,'grid callback active in portrait submenu')
    # Matching counters alone do not establish that the user came from i.
    state(3,5,5)
    leave_alone(chooser(1))
    r.root_menu(dev,video)
    root=read(dev,d,grid)
    bound=callback()
    verify(bound!=ORIGINAL,'grid did not bind')
    def reopen():
        r.root_menu(dev,video)
        verify(np.array_equal(root,read(dev,d,grid)) and callback()==bound,'root not restored')
    # Stock can repaint before the page counters catch up.
    for n in (2,3,5):
        for args in ((1,1,0),(1,1,1)):
            leave_alone(chooser(1,n),args)
            state(3,5,5)
            portrait(chooser(1),args)
            reopen()
    # A 12-item child still belongs to the camera, even with identical
    # pixels. A filmstrip, another highlight and a list must stay continuous
    # across repeated redraws without ever re-entering the root grid.
    for args in ((1,1,0),(0,1,0),(1,1,1)):
        state(2,12,12)
        portrait(grid,args)
        state(7+video,5,5)
        for selected in (0,2,4):
            portrait(chooser(selected),args)
        state(4,6,6)
        portrait(options(),args)
        reopen()
    # Unknown or half-updated state, and a blank redraw.
    state(3,5,5)
    leave_alone(np.zeros_like(grid))
    portrait(chooser(1))
    reopen()
    for page,count,total in [(68,5,5),(255,5,5),(7,51,51),(7,12,5),(1-video,12,5),
                              (1-video,5,12),(0,0,0),(1-video,0,12)]:
        for args in ((1,1,0),(0,1,0)):
            state(page,count,total)
            leave_alone(grid,args)
            leave_alone(chooser(0),args)
            reopen()
    # Only a valid nonempty page stack is positive evidence for a child.
    # The first three invalid pointers must never be dereferenced.
    for stack,depth in ((STACK+1,1),(0xbffffffc,1),(0xcffffff8,1),(0,1),(STACK,0)):
        state(7+video,5,5)
        r.put32(dev,0xc181f930,stack)
        r.put32(dev,STACK+8,depth)
        leave_alone(chooser(1))
        enter(dev)
        reopen()
    # A late change between two equally sized children must cancel the
    # scratch frame just like leaving the root during cache maintenance.
    for panel,nextpage,count in ((grid,2,12),(chooser(3),4,5)):
        if nextpage==4:state(3,5,5)
        def change(m,pc,size,_):state(nextpage,count,count)
        hook=ctrl.hook_add(r.uc.UC_HOOK_CODE,change,begin=r.CLEAN,end=r.CLEAN)
        try:
            dev.frame(d,False,pixels=panel.tobytes())
            verify(r.CLEAN in dev.calls,'transition test did not reach cache clean')
            verify(callback()==ORIGINAL,'late transition kept keys')
        finally:ctrl.hook_del(hook)
        reopen()
    state(3,5,5)
    portrait(chooser(2))
    dev.frame(0,False,pixels=chooser(2).tobytes())
    verify(callback()==ORIGINAL,'landscape')
    portrait(chooser(2))
    reopen()
    dev.frame(0,False,pixels=grid.tobytes())
    verify(callback()==ORIGINAL,'landscape grid')
    # Leaving i for the live view ends the session. An unrelated page with
    # the same counters must not be rendered as a child of the previous i.
    reopen()
    dev.set_live()
    r.clear_menu(dev)
    read(dev,d,movie_fixture()[0] if video else r.fixture()[0])
    enter(dev)
    state(3,5,5)
    leave_alone(chooser(1))
    print('PASS 480x320 portrait filmstrip/list/grid, native keys, stale/empty frames, auxiliary, late page change, return, landscape, video',video,'grip',d)

if __name__=='__main__':
    if len(sys.argv)>1:baseline(sys.argv[1])
    for movie in (0,1):
        for direction in (1,2):test(movie,direction)
