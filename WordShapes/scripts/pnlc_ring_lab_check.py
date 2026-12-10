from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":390,"height":844},color_scheme="dark")
    errs=[];pg.on("pageerror",lambda e:errs.append(str(e)));pg.on("console",lambda m:errs.append(m.text) if m.type=="error" else None)
    pg.goto("file:///home/claude/whitewalker/WordShapes/pnlc_ring_lab.html");time.sleep(1)
    print(pg.inner_text("#board")[:200].replace("\n"," | "))
    for (sg,ep,sn) in [(0,0,0),(0.03,0.002,0),(0.05,0.002,0),(0.05,0.002,4),(0.1,0.002,1),(0.03,0.02,0),(0.03,0.02,4)]:
        r=pg.evaluate("([a,b,c])=>__ring.runMC(65,a,b,c,1000,400,3)",[sg,ep,sn]);print("sig",sg,"eps",ep,"snap",sn,"->",round(r,1))
    pg.click("#bSw");time.sleep(8);print(pg.inner_text("#board")[-260:].replace("\n"," | "))
    pg.screenshot(path="/tmp/ring_full.png",full_page=True)
    print("errors:",errs)
    b.close()
