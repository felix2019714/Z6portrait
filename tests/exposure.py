"""Unchanged real top row when the original EV minus spans scanline 416."""
import sys
import run as r
from run import np, verify
import movie, replay
from hashlib import sha256

def view(dev,d,p):
    buf=dev.frame(d,pixels=p.tobytes())
    return np.rot90(np.frombuffer(buf,'<u4').reshape(480,720),1 if d==1 else -1)

def pair(video,shaded,end):
    off=movie.fixture()[0] if video else r.fixture()[0]
    off[198:424,642:]=0
    if shaded:off[416:,589:]=np.where(off[416:,589:]==0,0x30000000,off[416:,589:])
    on=off.copy()
    on[238:244,682:703]=0xffffffff
    on[230:252,690:695]=0xffffffff
    for y in range(257,410,8):
        on[y:y+3,688:697]=0xffdddddd
        if y>320:on[y:y+3,670:687]=0xffdddddd
    on[413:end,682:703]=0xffebebeb
    return off,on

def check(old):
    dev=r.Device(replay.BASE)
    verify(dev.call(r.api[3])==1,'boot')
    for video in (False,True):
        for d in (1,2):
            for shaded in (False,True):
                for end in (419,424):
                    off,on=pair(video,shaded,end)
                    a=view(dev,d,off)
                    b=view(dev,d,on)
                    diff=(a!=b)
                    if old:
                        verify(diff[:55].any(),'expected split before fix')
                        print('Reproduced 0.3.14: EV toggle changed',diff[:55].sum(),'header pixels')
                        return
                    verify(not diff[:344].any() and not diff[570:].any() and not diff[:,:390].any(),'unrelated pixels changed')
                    verify((b==0xffebebeb).sum()==(end-413)*21,'loss or duplicate EV minus')
                    verify((b[527:538,451:472]==0xffebebeb).sum()==(end-413)*21,'minus moved')
                    verify(np.array_equal(a,view(dev,d,off)),'stale after off')
                    verify(dev.m.mem_read(r.SOURCE,r.N)==off.tobytes(),'source changed')
            print('PASS header stable, EV minus intact, off/on/off, shaded and clear, movie',video,'pose',d)

if __name__=='__main__':
    if len(sys.argv)>1:
        raw=r.Path(sys.argv[1]).read_bytes()
        verify(sha256(raw).hexdigest()=='df6ed47111916597a5ef47cbb97602b0d890155bba603ade0d8ded9b9f510a10','0.3.14')
        saved=r.body,r.api
        r.body,r.api=r.packet(raw)
        check(True)
        r.body,r.api=saved
    check(False)
