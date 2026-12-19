from docx import Document
p='KHOA_LUAN/KLTN_03.docx'
d=Document(p)
for ti in [3,11,21,22,25,28,29,30]:
 if ti>=len(d.tables): continue
 t=d.tables[ti]
 print('TABLE',ti,'rows',len(t.rows),'cols',len(t.columns))
 for ri,row in enumerate(t.rows): print('R',ri,[c.text.replace('\\n',' / ') for c in row.cells])
 print()
