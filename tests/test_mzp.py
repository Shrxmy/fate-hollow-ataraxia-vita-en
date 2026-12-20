"""Round-trip self-check for mzp.py on real MZPs: python tests/test_mzp.py <hunex_tools> <dir of .mzp + extractor .png>."""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))  # the modules live in tools/
import sys
from pathlib import Path
from PIL import Image
import mzp

decomp = mzp.codec(sys.argv[1])
n = 0
for f in sorted(Path(sys.argv[2]).glob('*.mzp')):
    buf = f.read_bytes()
    img = mzp.decode(buf, decomp)
    ref = Image.open(f.with_suffix('.png')).convert('RGBA')  # PS-HuneX_Tools' own output
    assert img.tobytes() == ref.tobytes(), f'{f.name}: decode differs from reference extractor'
    again = mzp.decode(mzp.encode(buf, img), decomp)
    assert again.tobytes() == img.tobytes(), f'{f.name}: encode/decode round trip changed pixels'
    assert mzp.decode(mzp.repack(buf, decomp), decomp).tobytes() == img.tobytes(), f'{f.name}: repack changed pixels'
    n += 1
print('ok', n)
