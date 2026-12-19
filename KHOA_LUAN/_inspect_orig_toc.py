from docx import Document
p='KHOA_LUAN/KLTN_03.docx'; d=Document(p)
for i in [306,321]:
 x=d.paragraphs[i]; print('P',i,'text=',repr(x.text)); print('runs=',[(r.text) for r in x.runs]); print(x._p.xml)
