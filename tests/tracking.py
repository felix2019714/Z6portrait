"""Run the card module on the transition into and out of tracking.
The two outline boxes are estimated from the upright photo using the four
known bracket corners. Input does not contain any camera or user media."""
import sys
from icons import device, corners, screen, r, movie, verify, np, sample

LINE, LABEL, CURSOR = 0xffe5f2ee, 0xffd0faff, 0xfff6f6f6

def base(video, kind):
    if kind < 0:
        p = (movie.fixture(kind == -2) if video else r.fixture())[0]
    else:
        p = sample(video,kind)
    p[186:294,306:414] = 0
    p[205:275,325:395] = CURSOR
    p[208:272,328:392] = 0
    p[197:202,354:366] = CURSOR
    p[278:283,354:366] = CURSOR
    corners(p,53,68,0xff1818ec)
    return p

def hints(p,left,top,width,height,pair=True):
    q=p.copy()
    block=q[top:top+height,left:left+width]
    for j,box in enumerate((block[:,:width//2-6],block[:,width//2+6:]) if pair else (block,)):
        box[:]=LINE
        box[2:-2,2:-2]=0
        box[6:-6,7:55]=LABEL
        box[11:-11,15:47]=0
        box[10:-7,65::10+j]=LABEL
        box[17:21,63:-6]=LABEL
    return q,block

def old_version(path):
    saved=r.body,r.api
    try:
        r.body,r.api=r.packet(r.Path(path).read_bytes())
        p,_=hints(base(False,-1),208,370,300,48)
        v=screen(device(),1,p)
        verify((v[300:380,:150]==LINE).any() and (v[210:521,365:426]==LINE).any()
               and (v[654:,:155]==LINE).any(),'expected split on 0.3.18')
        print('Reproduced 0.3.18 fragments on both sides and above shutter')
    finally:
        r.body,r.api=saved

def suite():
    dev=device()
    for d in (1,2):
        for video in (False,True):
            for kind in ([-2] if video else [])+[-1,0,1,2]:
                p=base(video,kind)
                plain=screen(dev,d,p)
                one,single=hints(p,307,370,106,48,False)
                before=screen(dev,d,one)
                verify(np.array_equal(before[316:364,8:114],single),'single prompt moved')
                for left,top,width,height in [(208,370,300,48),(203,376,314,49)]:
                    if kind==1 and top<374: continue
                    both,block=hints(p,left,top,width,height)
                    v=screen(dev,d,both)
                    x=240-width//2
                    y=176 if kind in (-2,1) else 528-height
                    if y==176:x=max(x,92)
                    expected=plain.copy()
                    expected[y:y+height,x:x+width]=block
                    verify(np.array_equal(v,expected),('pair mismatch or residue',video,kind,d,top,np.count_nonzero(v!=expected)))
                    verify((v==CURSOR).sum()==(p==CURSOR).sum(),'target changed')
                verify(np.array_equal(before,screen(dev,d,one)),'stale pair after exit')
                verify(np.array_equal(plain,screen(dev,d,p)),'stale prompt')
            # The target can move into the lower row after pressing OK.
            p=base(video,-1)
            x=214 if d==1 else 500
            p[225:245,x:x+2]=CURSOR
            baseline=screen(dev,d,p)
            both,pair=hints(p,208,370,300,48)
            expected=baseline.copy()
            expected[176:224,92:392]=pair
            verify(np.array_equal(screen(dev,d,both),expected),'moving target collision')
            dev.frame(0,False,pixels=both.tobytes())
            print('PASS tracking OK / Exit, single, no residue, target, header, shutter, DISP, landscape, video',video,'grip',d)

if __name__=='__main__':
    if len(sys.argv)>1:old_version(sys.argv[1])
    suite()
