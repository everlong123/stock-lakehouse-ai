from docx import Document
p='KHOA_LUAN/KLTN_03_hoan_thien.docx'; d=Document(p)
for i in [306,321]:
 x=d.paragraphs[i]; print('P',i); print(x._p.xml)
