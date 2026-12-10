from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":390,"height":844},color_scheme="dark")
    errs=[];pg.on("pageerror",lambda e:errs.append(str(e)));pg.on("console",lambda m:errs.append(m.text) if m.type=="error" else None)
    pg.goto("file:///home/claude/whitewalker/WordShapes/pnlc_beat_lab.html");time.sleep(1.5)
    print(pg.inner_text("#board")[:200].replace("\n"," | "))
    def rr(K,sn,wd,st,at,T=120,seed=3):
        return pg.evaluate("([K,sn,wd,st,at,T,seed])=>__beat.runRows(T,K,sn,wd,st,at,1000,seed)",[K,sn,wd,st,at,T,seed])
    print("clean",rr(8,0,0,0,0))
    print("static only 1.5 rad",rr(8,0,0,1.5,0))
    print("amp only 0.5",rr(8,0,0,0,0.5))
    for K in (1,2,4,8,16,32,64):
        print("K",K,"noise3 wander0.1 static.3 amp.2",{k:round(v,1) for k,v in rr(K,3,0.1,0.3,0.2,80).items()})
    for wd in (0,0.02,0.04,0.08,0.12):
        print("wd",wd,"K16",{k:round(v,1) for k,v in rr(16,1,wd,0.3,0.2,80).items()})
    pg.click("#bSw");time.sleep(12);print(pg.inner_text("#board")[-200:].replace("\n"," | "))
    pg.screenshot(path="/tmp/beat_full.png",full_page=True)
    print("errors:",errs)
    b.close()
