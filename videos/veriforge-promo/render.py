import sys, subprocess, pathlib, os
from playwright.sync_api import sync_playwright
here=pathlib.Path(__file__).parent.resolve()
s=int(sys.argv[1]); FPS=30
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1920,'height':1080})
    pg.goto(f'file://{here}/index.html?scene={s}'); pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(400)
    dur=pg.evaluate('DUR'); n=int(round(dur*FPS))
    tmp=here/f'scenes/s{s:02d}.tmp.mp4'; tmp.parent.mkdir(exist_ok=True)
    ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','image2pipe','-framerate',str(FPS),'-c:v','mjpeg','-i','-','-c:v','libx264','-preset','veryfast','-crf','17','-pix_fmt','yuv420p','-r',str(FPS),str(tmp)],stdin=subprocess.PIPE)
    for i in range(n):
        pg.evaluate(f'render({i/FPS})')
        ff.stdin.write(pg.screenshot(type='jpeg',quality=92))
    ff.stdin.close(); rc=ff.wait(); b.close()
    if rc==0: os.replace(tmp, here/f'scenes/s{s:02d}.mp4'); print('done',s,n)
    else: print('FAIL',s)
