import json,re,unicodedata as u
from pathlib import Path
from playwright.sync_api import sync_playwright
audit=json.loads(Path('reader/pdf-recovery/vertical-order-audit.json').read_text())
def norm(s):
 return re.sub(r'\s','',u.normalize('NFKC',s))
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 c=b.new_context(viewport={'width':1200,'height':1160},permissions=['clipboard-read','clipboard-write'])
 p=c.new_page()
 results={}
 for v,info in audit.items():
  if not info['pages']:continue
  n=info['pages'][len(info['pages'])//2][0]
  try:
   p.goto(f'http://127.0.0.1:8765/pdfjs/web/viewer.html?file=%2Fpdf%2F{v}#page={n}&zoom=85',wait_until='domcontentloaded')
   layer=p.locator(f'.page[data-page-number="{n}"] .textLayer')
   layer.locator('span[role=presentation]').first.wait_for(state='attached',timeout=16000)
   p.wait_for_timeout(160)
   rs=layer.evaluate("""el=>{
     const rows=[...el.querySelectorAll('span[role=presentation]')].filter(s=>!s.childElementCount&&s.textContent.trim()).map(s=>{
      let r=s.getBoundingClientRect();return {t:s.textContent,x:r.x+r.width/2,y:r.y+r.height/2,f:Math.round(parseFloat(getComputedStyle(s).fontSize))}
     });
     const counts=new Map(); for(const r of rows) counts.set(r.f,(counts.get(r.f)||0)+1);
     const size=[...counts].sort((a,b)=>b[1]-a[1])[0][0], cols=[];
     for(const r of rows.filter(r=>r.f===size)){
      let col=cols.find(c=>Math.abs(c[0].x-r.x)<size*.35);
      if(col) col.push(r); else cols.push([r]);
     }
     cols.sort((a,b)=>b[0].x-a[0].x);
     for(let i=1;i<cols.length;i++){
      const a=cols[i-1].sort((a,b)=>a.y-b.y), b=cols[i].sort((a,b)=>a.y-b.y)
      if(a.length<15||b.length<15||a[0].x-b[0].x>size*2.5)continue;
      if([...a.slice(-5),...b.slice(0,5)].some(r=>r.y<80||r.y>innerHeight-85||r.x<25||r.x>innerWidth-25||[...r.t.trim()].length!==1))continue;
      return [...a.slice(-5),...b.slice(0,5)];
     }
   }""")
   if not rs: raise ValueError('no suitable pair of visible adjacent columns')
   a,b=rs[0],rs[-1]
   expected=''.join(r['t'] for r in rs)
   copies=[]
   for start,end in [(a,b),(b,a)]:
    p.evaluate("navigator.clipboard.writeText('')")
    p.mouse.move(start['x'],start['y'])
    p.mouse.down()
    p.mouse.move(end['x'],end['y'],steps=18)
    p.mouse.up()
    p.keyboard.press('Control+c')
    copies.append(p.evaluate('navigator.clipboard.readText()'))
   results[v]=dict(page=n,expected=expected,copies=copies,passed=all(norm(s)==norm(expected) for s in copies))
  except Exception as e:results[v]=dict(page=n,error=str(e).splitlines()[0])
  print(v,results[v],flush=True)
  Path('reader/pdf-recovery/vertical-clipboard-audit.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
