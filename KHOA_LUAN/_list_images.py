from docx import Document
from docx.oxml.ns import qn
p='KHOA_LUAN/KLTN_03_hoan_thien.docx'; d=Document(p)
for i,sh in enumerate(d.inline_shapes,1):
 blip=sh._inline.findall('.//'+qn('a:blip')); rid=blip[0].get(qn('r:embed')) if blip else None
 part=d.part.related_parts.get(rid); print(i,rid,part.partname if part else None,round(sh.width.cm,1),round(sh.height.cm,1))
