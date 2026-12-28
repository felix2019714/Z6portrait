"""Test the offline 4x3 decision function on the host, not camera input."""
from pathlib import Path
import tempfile,subprocess,os,ziglang
zig=Path(ziglang.__file__).parent/('zig.exe' if os.name=='nt' else 'zig')
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/('nav.exe' if os.name=='nt' else 'nav')
    subprocess.run([zig,'cc','-Wall','-Werror',Path(__file__).with_name('nav_model.c'),'-o',exe],check=True)
    subprocess.run([exe],check=True)
print('PASS offline 4x3 target model, 96 pose/slot/key pairs, reverse movement and invalid states.')
