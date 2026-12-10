from playwright.sync_api import sync_playwright
import time
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":390,"height":844},color_scheme="dark")
    errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto("file:///home/claude/whitewalker/WordShapes/pnlc_delay_lab.html");time.sleep(1)
    out={}
    for name,args in {"current":[0.05,0.1,0.3,3],"noloss":[0.05,0.1,0.3,0],"nodisp":[0.05,0.1,0,3],"neither":[0.05,0.1,0,0]}.items():
        out[name]=[round(pg.evaluate("([N,a])=>__dl.runMC(N,a[0],a[1],a[2],a[3],1000,200,5)",[N,args])) for N in (10,25,50,100,150,200,300,400)]
        print(name,out[name])
    print("errors:",errs)
    b.close()
