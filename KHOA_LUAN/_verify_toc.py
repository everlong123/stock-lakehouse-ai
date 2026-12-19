from docx import Document
p='KHOA_LUAN/KLTN_03_hoan_thien.docx'; d=Document(p)
for i in [306,321]: print(i,repr(d.paragraphs[i].text),[(r.text) for r in d.paragraphs[i].runs])
