"""Check restored 4x3 menu without badge, optional comparison with v0.3.13."""
from imenu import r,verify,enter,menu,np,STACK,movie,replay
import hashlib
OLD='db589f05963e770ca5070457292d1a7ad70f6461afd2818437a8d9f03405e046'
def device(d):
    dev=r.Device(replay.BASE)
    dev.m.mem_map(STACK,4096,r.uc.UC_PROT_READ)
    verify(dev.call(r.api[3])==1,'boot')
    dev.frame(d,pixels=movie()[0].tobytes())
    enter(dev)
    r.root_menu(dev,True)
    r.put32(dev,0xc201e680,0)
    return dev
def frame(dev,d,p,key):
    raw=0x80000000|(key<<4)
    r.put32(dev,0xc1f90df8,raw)
    out=dev.frame(d,pixels=p.tobytes())
    verify(int.from_bytes(dev.m.mem_read(0xc1f90df8,4),'little')==raw,'input changed')
    return np.rot90(np.frombuffer(out,'<u4').reshape(480,720),1 if d==1 else -1)
def test(old=None):
    new=r.body,r.api
    if old:
        data=old.read_bytes()
        verify(hashlib.sha256(data).hexdigest()==OLD,'comparison baseline')
    for d in (1,2):
        dev=device(d)
        if old:
            r.body,r.api=r.packet(data)
            before=device(d)
            r.body,r.api=new
        for key in range(16):
            cell=key%12
            p=menu(cell,280,0xff888888)
            if key%2:p[p==0xff11cefe]=0xffffffff
            v=frame(dev,d,p,key)
            verify(not v[326:355,174:306].any(),'badge still present')
            if old:
                orig=frame(before,d,p,key)
                verify(np.array_equal(v,orig),'layout changed')
        print('PASS 4x3, all slots and key masks, no K/S patch, input unchanged, pose',d)
    if old:print('PASS complete i menu pixel match against v0.3.13')
if __name__=='__main__':
    import sys
    from pathlib import Path
    test(Path(sys.argv[1]) if len(sys.argv)>1 else None)
