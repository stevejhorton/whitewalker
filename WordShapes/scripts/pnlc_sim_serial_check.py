from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",args=["--no-sandbox"])
    pg=b.new_page(viewport={"width":390,"height":900},color_scheme="dark")
    errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)));pg.on("console",lambda m:errs.append(m.text) if m.type=="error" else None)
    pg.goto("file:///home/claude/whitewalker/WordShapes/pnlc_clock_sim.html")
    # equivalence checks
    for mode in ["tree","serial"]:
        pg.select_option("#selM",mode); pg.select_option("#selN","16")
        pg.fill("#sig","0"); pg.dispatch_event("#sig","input")
        ok=pg.evaluate("(()=>{let g=0;for(let i=0;i<300;i++){const r=__pnlc.trial(16,0);g+=r[0]}return g})()")
        print(mode,"noise-free exact of 300:",ok)
    res={}
    for mode in ["tree","serial"]:
        pg.select_option("#selM",mode); pg.select_option("#selN","16")
        pg.fill("#sig","0.12"); pg.dispatch_event("#sig","input")
        r=pg.evaluate("(()=>{let g=0,T=6000;for(let i=0;i<T;i++){g+=__pnlc.trial(16,0.12)[0]}return g/T})()")
        print(mode,"MC exact @0.12:",r)
    pg.select_option("#selM","serial"); pg.select_option("#selN","16")
    pg.fill("#sig","0"); pg.dispatch_event("#sig","input")
    print("serial run y vs win:",pg.evaluate("[__pnlc.M.y,__pnlc.M.win.v,__pnlc.M.L,__pnlc.M.snapErr]"))
    print("chips:",pg.evaluate("document.querySelectorAll('.chip').length"))
    pg.click("#bInj"); 
    print("after inject:",pg.evaluate("[__pnlc.M.y,__pnlc.M.win.v,__pnlc.M.snapErr,__pnlc.M.wrong]"))
    pg.click("#bAll")
    pg.screenshot(path="/tmp/serial_full.png",full_page=True)
    pg.select_option("#selN","4"); pg.click("#bAll"); pg.evaluate("window.scrollTo(0,0)")
    pg.screenshot(path="/tmp/serial4.png",full_page=True)
    print("errors:",errs)
    b.close()
