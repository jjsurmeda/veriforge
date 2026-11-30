import sys, pathlib
from playwright.sync_api import sync_playwright
from PIL import Image
here = pathlib.Path(__file__).parent.resolve()
shots = [tuple(map(float, a.split(':'))) for a in sys.argv[1:]]
out = here / 'preview'; out.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1920, 'height': 1080})
    cur = None; files = []
    for s, t in shots:
        s = int(s)
        if s != cur:
            pg.goto(f'file://{here}/index.html?scene={s}'); pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(300); cur = s
        pg.evaluate(f'render({t})')
        f = out / f's{s}_{t:.2f}.jpg'; pg.screenshot(path=str(f), type='jpeg', quality=85); files.append(f)
    b.close()
# contact sheet 2 cols
ims = [Image.open(f).resize((960, 540)) for f in files]
cols = 2; rows = (len(ims) + 1) // 2
sheet = Image.new('RGB', (960 * cols, 540 * rows))
for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * 960, (i // cols) * 540))
sheet.save(out / 'sheet.jpg', quality=85)
print('ok', len(files))
