from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width":390,"height":844}, device_scale_factor=2)
    errs=[]; pg.on("console", lambda m: errs.append(m.text) if m.type=="error" else None); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("file:///home/claude/emb/xling_page2.html"); pg.wait_for_timeout(500)
    pg.screenshot(path="x0.png")
    pg.click("#modes .chip[data-m=g]"); pg.wait_for_timeout(300)
    print("groups chips:", pg.inner_text("#chips")[:120].replace("\n"," "))
    print("detail:", pg.inner_text("#detail").replace("\n"," | ")[:420])
    pg.screenshot(path="x1.png")
    pg.click("#modes .chip[data-m=w]"); pg.click("#chips .chip[data-w=large]"); pg.wait_for_timeout(200)
    print("large:", pg.inner_text("#detail").replace("\n"," | ")[:300]); print("errors:", errs); b.close()
