"""Compare reader pixels after H94 and early H50. Use with the original
v0.3.11 Grid or the local build. No live camera or input injection."""
import sys, hashlib
from pathlib import Path
import run as r
import imenu as i
import replay

def test(legacy):
    panel=i.movie()[0]
    panel[:44][panel[:44]!=0]=0xffeeeeee
    p=panel.tobytes()
    for mode in (False,True):
        for success in (False,True):
            d=r.Device(replay.BASE)
            expect=replay.reader(d,menu_only=mode)
            d.m.mem_map(i.STACK,4096,r.uc.UC_PROT_READ)
            r.verify(d.call(r.api[3])==1,'boot')
            r.put32(d,0xc1f90df8,0x80000000)
            d.frame(1,pixels=p)
            expect(200 if mode else 194)
            r.put32(d,0xc201d7a0,1)
            d.frame(1,False,pixels=p)
            expect((200 if legacy else 251) if mode else 150)
            d.set_live()
            r.put32(d,0xc1f90df8,0)
            i.enter(d)
            if success:
                if not legacy:r.root_menu(d,True)
                d.frame(1,pixels=i.menu(4,280,0xff999999).tobytes())
            else:
                d.frame(1,False,pixels=bytes(r.N))
            code=(291 if legacy else 295) if success else (261 if mode else 150)
            expect(code)
            d.set_live()
            d.frame(1,pixels=p)
            expect(code)
            r.put32(d,0xc1f90df8,0x80000000)
            d.frame(1,pixels=p)
            expect(code if mode or success else 194)
            print('PASS', 'menu-only' if mode else 'general', 'menu submitted' if success else 'page only', 'H94, H50, return, H94')

if __name__=='__main__':
    legacy=len(sys.argv)>1
    if legacy:
        raw=Path(sys.argv[1]).read_bytes()
        r.verify(hashlib.sha256(raw).hexdigest()=='492fd206b02afddc42ac3e80887a1747b0cfc7d713a1150b17e2393a5bcc5419','v0.3.11')
        r.body,r.api=r.packet(raw)
    test(legacy)
