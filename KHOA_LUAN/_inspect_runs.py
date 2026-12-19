from docx import Document
p='KHOA_LUAN/KLTN_03_hoan_thien.docx'; d=Document(p)
for i in [306,321,331,332]:
 x=d.paragraphs[i]; print('P',i,'text=',repr(x.text)); print('runs=',[(r.text,r.style.name if r.style else None) for r in x.runs]); print('xml=',x._p.xml[:1200])
