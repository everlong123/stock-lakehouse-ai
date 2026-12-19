from docx import Document
import sys
p=sys.argv[1]
d=Document(p)
terms=['71 API','24 công cụ','1.782','316,95','0,732','29,50','68,42','5,742','41.695','1.117,86','800,91','SMA 30/80','30 và 80','30/80']
for i,p in enumerate(d.paragraphs):
 if any(t in p.text for t in terms):
  print('PARA',i,repr(p.text))
  for j,r in enumerate(p.runs): print('  RUN',j,repr(r.text))
for ti,t in enumerate(d.tables):
 for ri,row in enumerate(t.rows):
  for ci,c in enumerate(row.cells):
   if any(x in c.text for x in terms):
    print(f'CELL {ti},{ri},{ci}',repr(c.text))
    for pi,p in enumerate(c.paragraphs):
     print('  P',pi,repr(p.text))
     for j,r in enumerate(p.runs): print('   RUN',j,repr(r.text))
