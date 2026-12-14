import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 for width in (1100,390):
  c=b.new_context(viewport={'width':width,'height':850},permissions=['clipboard-read','clipboard-write'])
  c.add_init_script("localStorage.setItem('pdf-reader:assistant', location.origin + '/assistant-test')") 
  c.route("**/assistant-test",lambda route:route.fulfill(body="Local test destination"))
  for v,n in [('monogatari-09',50),('bookworm-01',11)]:
   p=c.new_page()
   p.goto(f'http://127.0.0.1:8765/pdfjs/web/viewer.html?file=%2Fpdf%2F{v}#page={n}&zoom=45',wait_until='domcontentloaded')
   a=p.locator(f'.page[data-page-number="{n}"] .textLayer span[role=presentation]')
   a.first.wait_for(state='attached',timeout=15000)
   p.evaluate("""n=>{let a=document.querySelector('.page[data-page-number="'+n+'"]'),c=document.querySelector('#viewerContainer');c.scrollTop+=a.getBoundingClientRect().bottom-520}""",n)
   z=p.locator(f'.page[data-page-number="{n+1}"] .textLayer span[role=presentation]')
   z.first.wait_for(state='attached',timeout=12000)
   p.wait_for_timeout(300)
   print(width,v,flush=True)
   def point(loc,fraction):
    r=loc.bounding_box()
    return r['x']+r['width']*fraction,r['y']+r['height']/2
   start=point(a.nth(-7) if n==50 else a.last,.1)
   end=point(z.nth(8) if n==50 else z.first,.55 if n==50 else .99)
   for x,y in ((start,end),(end,start)):
    p.evaluate("getSelection().removeAllRanges(); navigator.clipboard.writeText('')")
    p.wait_for_timeout(120)
    p.mouse.move(15, 100)
    p.mouse.move(*x)
    p.mouse.down()
    scroller=p.locator("#viewerContainer")
    before=scroller.evaluate("el=>el.scrollTop")
    delta=0
    if "--scroll" in sys.argv:
     p.mouse.move((x[0]+y[0])/2,(x[1]+y[1])/2,steps=12)
     p.mouse.wheel(0,32)
     p.wait_for_timeout(150)
     delta=scroller.evaluate("el=>el.scrollTop")-before
     assert delta>0
    p.mouse.move(y[0],y[1]-delta,steps=35)
    p.mouse.up()
    if delta:
     scroller.evaluate("(el,offset)=>el.scrollTop=offset",before)
     p.wait_for_timeout(100)
    p.keyboard.press('Control+c')
    actual=p.evaluate('navigator.clipboard.readText()')
    expected='立ち上がって、\n「幽霊になって、幸' if n==50 else 'る。\n何より、麗乃は'
    print(width,v,repr(actual[:80]),len(actual),flush=True)
    assert actual==expected,(actual[:80],expected)
   p.get_by_role("button",name="Add note",exact=True).click()
   dialog=p.get_by_role("dialog")
   assert dialog.locator("blockquote").text_content()==expected
   dialog.get_by_role("button",name="Close",exact=True).click()
   p.evaluate("navigator.clipboard.writeText('')")
   with c.expect_page() as opened:
    p.get_by_role("link",name="Copy & open AI").click()
   p.wait_for_timeout(200)
   actual=p.evaluate("navigator.clipboard.readText()")
   assert actual.replace("\r\n","\n")==expected,(repr(actual),repr(expected))
   print("Note and assistant clipboard passed",flush=True)
   opened.value.close()
   p.close()
  c.close()







