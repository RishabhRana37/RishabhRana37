"""Turns rendered frames into the images the README uses.   python pack.py FRAMES_DIR

FRAMES_DIR holds one folder per loop (hero, cardiolens, ...) and still/still.png. For each loop this writes NAME.webp and NAME-still.webp.
"""
import pathlib, sys
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
OUT = pathlib.Path(__file__).parent.parent / "assets"
#            frame time in ms, quality
LOOPS = dict(hero=(45, 76), chakravyuh=(60, 72), cardiolens=(45, 78), goldenhour=(50, 74), offside=(45, 76), pukar=(65, 76), skills=(60, 78))

def pack(job):
    name, root = job; ms, q = LOOPS[name]; ims = [Image.open(p).convert("RGB") for p in sorted((root/name).glob("[0-9][0-9][0-9].png"))]
    keys = dict(kmax=1, kmin=0) if name == "hero" else dict(kmax=400, kmin=399)   # the hero's changing light smears unless every frame is stored whole
    ims[0].save(OUT/f"{name}.webp", save_all=True, append_images=ims[1:], duration=ms, loop=0, quality=q, method=4, minimize_size=False, **keys)
    still = root/"still"/"still.png" if name == "hero" else root/name/"000.png"
    if name == "pukar": still = root/name/"059.png"            # all three phones have the message
    Image.open(still).convert("RGB").save(OUT/f"{name}-still.webp", quality=88, method=6)
    return f"{name}: {len(ims)} frames, {(OUT/f'{name}.webp').stat().st_size//1024} KB"

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True); root = pathlib.Path(sys.argv[1]).resolve()
    with ProcessPoolExecutor(3) as ex:
        for line in ex.map(pack, [(n, root) for n in LOOPS if (root/n).exists()]): print(line)
