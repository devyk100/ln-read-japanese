import json,sys
from pathlib import Path
from collections import defaultdict
from playwright.sync_api import sync_playwright
r=Path('reader/pdf-recovery')
jobs=defaultdict(dict)
for v,n,t in json.loads((r/'titles-proofed.json').read_text(encoding='utf8')):
 jobs[v][n]=t
with sync_playwright() as tool:
 browser=tool.chromium.launch(channel='msedge')
 ctx=browser.new_context(viewport={'width':1100,'height':950},permissions=['clipboard-read','clipboard-write'])
 for v,pages in jobs.items():
  p=ctx.new_page()
  if '--live' not in sys.argv:
   p.route('**/pdf/'+v,lambda route:route.fulfill(path=r/(v+'-reviewed-titles.pdf'),content_type='application/pdf'))
  p.goto(f'http://127.0.0.1:8765/pdfjs/web/viewer.html?file=%2Fpdf%2F{v}#page={next(iter(pages))}&zoom=90',wait_until='domcontentloaded')
  for n,t in pages.items():
   p.evaluate('async n=>{await PDFViewerApplication.initializedPromise; PDFViewerApplication.page=n}',n)
   spans=p.locator(f'.page[data-page-number="{n}"] .textLayer span[role=presentation]')
   spans.first.wait_for(state='visible',timeout=12000)
   spans.first.evaluate("el=>{const c=document.querySelector('#viewerContainer'); c.scrollTop += el.getBoundingClientRect().top-innerHeight*.45}")
   p.wait_for_timeout(240)
   a,b=spans.first.bounding_box(),spans.last.bounding_box()
   start=(a['x']+1,a['y']+a['height']/2)
   end=(b['x']+b['width']-1,b['y']+b['height']/2)
   p.evaluate("navigator.clipboard.writeText('')")
   p.mouse.move(*start);p.mouse.down();p.mouse.move(*end,steps=15);p.mouse.up()
   p.keyboard.press('Control+c')
   txt=p.evaluate('navigator.clipboard.readText()')
   assert ''.join(txt.split())==t,(v,n,txt,t)
   print(v,n,'passed',flush=True)
  p.close()


