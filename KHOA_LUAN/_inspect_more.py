from docx import Document
p='KHOA_LUAN/KLTN_03.docx'; d=Document(p)
for ti in [4,12,13,26,29,30]:
 t=d.tables[ti]; print('TABLE',ti)
 for ri,row in enumerate(t.rows): print(ri,[c.text for c in row.cells])
