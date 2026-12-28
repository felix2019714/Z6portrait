"""Exercise real card module with synthetic auto-area marks across HUD seams."""
import run as r
import movie, replay
from run import np,verify

def corners(f,x,y,color):
    for v in (f,f[::-1],f[:,::-1],f[::-1,::-1]):
        v[y:y+3,x:x+77]=color
        v[y:y+51,x:x+3]=color

def screen(dev,d,f):
    out=dev.frame(d,pixels=f.tobytes())
    verify(dev.m.mem_read(r.SOURCE,r.N)==f.tobytes(),'input modified')
    return np.rot90(np.frombuffer(out,'<u4').reshape(480,720),1 if d==1 else -1)

def suite():
    dev=r.Device(replay.BASE)
    verify(dev.call(r.api[3])==1,'boot')
    target=np.zeros((720,480),bool)
    for m in (target,target[:,::-1]):
        for row,step in [(122,1),(579,-1)]:
            m[row:row+step*3:step,108:157]=True
            m[row:row+step*49:step,108:111]=True
    for video in (False,True):
        for d in (1,2):
            p=(movie.fixture() if video else r.fixture())[0]
            color=0xffed2013 if d==1 else 0xff1320ed
            p[205:232,355:358]=color
            single=screen(dev,d,p)
            for x,y in ((47,38),(53,68)):
                a=p.copy()
                corners(a,x,y,color)
                view=screen(dev,d,a)
                verify(np.all(view[target]==color),('broken AF',video,d,x,y))
                verify(np.array_equal(view[280:420,165:300],single[280:420,165:300]),'subject moved')
                verify(np.array_equal((view==color)&~target,single==color),('AF fragments',video,d,x,y))
                verify(np.array_equal(screen(dev,d,p),single),'stale corners')
            a=p.copy()
            corners(a,47,38,color)
            a[:150,:160]=p[:150,:160]
            verify(not (screen(dev,d,a)[target]==color).all(),'invented fourth corner')
            dev.frame(0,False,pixels=a.tobytes())
            print('PASS four AF corners, no debris, subject retained, exit and partial input, movie',video,'pose',d)

    p=r.fixture()[0]
    p[:106]=0
    p[p!=0]=0xffeeeeee
    corners(p,50,51,0xff2020e4)
    for d in (1,2):
        got=screen(dev,d,p)
        verify(np.array_equal(got==0xff2020e4,target),'compact AF')
    print('PASS compact photo AF / both grips')

if __name__=='__main__':suite()
