from docx import Document
import sys, os
path=sys.argv[1]; out=sys.argv[2]
d=Document(path)
with open(out,'w',encoding='utf-8') as f:
  f.write(f'PARAGRAPHS {len(d.paragraphs)} TABLES {len(d.tables)} IMAGES {len(d.inline_shapes)}\n')
  for i,p in enumerate(d.paragraphs):
    t=p.text.replace('\r','').replace('\n','\\n')
    if t.strip(): f.write(f'P{i}\t[{p.style.name}]\t{t}\n')
  for ti,t in enumerate(d.tables):
    f.write(f'\nTABLE {ti} rows={len(t.rows)} cols={len(t.columns)}\n')
    for ri,r in enumerate(t.rows):
      f.write(f'R{ri}\t'+'\t'.join(c.text.replace('\n',' / ').replace('\r','') for c in r.cells)+'\n')
