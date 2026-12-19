from docx import Document
p='KHOA_LUAN/KLTN_03_hoan_thien.docx'; d=Document(p)
for i in [98,101,103,346,533,583,584,768,769,771,791,792,793,794,795,797,799,859]:
 if i < len(d.paragraphs): print('P',i,repr(d.paragraphs[i].text))
for ti in [21,22,4,13,26,29,30]:
 t=d.tables[ti]; print('TABLE',ti)
 for row in t.rows: print([c.text for c in row.cells])
