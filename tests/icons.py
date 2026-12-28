"""UI regressions from the supplied LCD clips. Synthetic marks use unique ink."""
import sys
from auto_af import r, movie, replay, np, verify, corners, screen
from disp import sample

BIAS, BT, PROMPT = 0xffefefee, 0xffe2e2e0, 0xfff8faf9

def device():
    dev=r.Device(replay.BASE)
    verify(dev.call(r.api[3])==1,'boot')
    return dev

def badge(p):
    p[400:433,645:671]=BT
    p[405:427,656:659]=0xff444444
    p[422:427,650:663]=BT

def exposure(p):
    p[442:468,404:430]=BIAS
    p[447:462,409:412]=0xff555555

def intact(q,p,color):
    def crop(a):
        v,u=np.where(a==color)
        verify(len(v)>0,'missing mark '+hex(color))
        return a[v.min():v.max()+1,u.min():u.max()+1]
    verify(np.array_equal(crop(q),crop(p)),('torn or duplicate',hex(color)))

def before(path):
    keep=r.body,r.api
    try:
        r.body,r.api=r.packet(r.Path(path).read_bytes())
        p=r.fixture()[0]
        exposure(p)
        dev=device()
        a=screen(dev,1,p)
        badge(p)
        b=screen(dev,1,p)
        verify((a[:56]!=b[:56]).any() and (a[:600]==BIAS).any(),'expected old seam')
        print('Reproduced v0.3.17 split bias and header displacement when BT crosses row 424')
    finally:
        r.body,r.api=keep

def suite():
    dev=device()
    for d in (1,2):
        for mode,p in [('photo',r.fixture()[0]),('compact',sample(False,0)),('film',movie.fixture()[0]),
                       ('hist',sample(False,1)),('film_hist',sample(True,1))]:
            if not mode.startswith('film'):exposure(p)
            a=screen(dev,d,p)
            q=p.copy()
            badge(q)
            b=screen(dev,d,q)
            intact(b,q,BT)
            if not mode.startswith('film'):
                intact(b,q,BIAS)
                verify(not (b[:654]==BIAS).any(),'bias escaped')
            verify(np.array_equal(a[:60],b[:60]),('header moved',mode,d))
            verify(np.array_equal(a,screen(dev,d,p)),'stale BT')
            print('PASS intact icons, steady header through BT off/on/off',mode,d)
        for vid in (False,True):
            p=movie.fixture(True)[0] if vid else r.fixture()[0]
            if not vid:exposure(p)
            else:p[354:371,126:132]=0xff1515ff
            badge(p)
            p[376:425,309:412]=PROMPT
            p[381:420,315:407]=0
            p[395:410,325:376]=PROMPT
            corners(p,35,38,0xff1515ff)
            out=screen(dev,d,p)
            intact(out,p,PROMPT)
            intact(out,p,BT)
            if vid:
                verify(np.array_equal(out[492:522,8:90],p[7:37,88:170]),'REC')
                verify(np.array_equal(out[602:639,340:472],p[354:391,4:136]),'levels')
            else:intact(out,p,BIAS)
            print('PASS auto-area + OK + BT with', 'REC and stereo' if vid else 'bias',d)

if __name__=='__main__':
    if len(sys.argv)>1:before(sys.argv[1])
    suite()
