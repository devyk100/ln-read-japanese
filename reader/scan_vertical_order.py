import sys,json,collections,statistics
from pathlib import Path
import pymupdf as f
sys.path.insert(0,str(Path.cwd()/'reader'))
import serve
r=Path('reader/pdf-recovery')
results={}
for v,row in serve.inventory().items():
 if not v.startswith('monogatari'):continue
 live=r/(v+'.pdf')
 pages=[]; flags=[]
 with f.open(live if live.exists() else serve.ROOT/row['file']) as d:
  for p in d:
   spans=[s for b in p.get_text('dict',flags=0)['blocks'] for l in b.get('lines',[]) for s in l['spans'] if len(s['text'].strip())==1 and s['size']>=8]
   ns=collections.Counter(round(s['size'],1) for s in spans)
   if not ns:continue
   sz,count=ns.most_common(1)[0]
   if count<65:continue
   cols=[]
   sequence=[]
   for s in spans:
    if abs(s['size']-sz)>.11:continue
    x,y=s['origin']
    hits=[i for i,(cx,_) in enumerate(cols) if abs(cx-x)<sz*.27]
    if hits:i=hits[0]
    else:i=len(cols);cols.append((x,[]))
    cols[i][1].append(y)
    sequence.append((i,y))
   dense={i for i,(_,ys) in enumerate(cols) if len(ys)>=8 and max(ys)-min(ys)>=sz*6}
   if len(dense)<3:continue
   sequence=[(i,y) for i,y in sequence if i in dense]
   columns=list(dict.fromkeys(i for i,y in sequence))
   jumps=sum((i==j and b<a-sz*.35) or (i!=j and cols[j][0]>cols[i][0]+sz*.35) for (i,a),(j,b) in zip(sequence,sequence[1:]))
   entry=[p.number+1,len(dense),jumps]
   pages.append(entry)
   if jumps:flags.append(entry)
 results[v]={'pages':pages,'flags':flags}
 print(v,len(pages),len(flags),flags[:3],flush=True)
(r/'vertical-order-audit.json').write_text(json.dumps(results))
