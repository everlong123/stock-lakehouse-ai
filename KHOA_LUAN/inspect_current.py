from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn
import os,re,sys

path=sys.argv[1]
d=Document(path)
print('PARAS',len(d.paragraphs),'TABLES',len(d.tables),'IMAGES',len(d.inline_shapes))
print('SECTIONS',len(d.sections))
for i,s in enumerate(d.sections):
    print('SECTION',i,'page',s.page_width.cm,s.page_height.cm,'margins',s.top_margin.cm,s.bottom_margin.cm,s.left_margin.cm,s.right_margin.cm)
print('STYLES')
for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','Caption']:
    if name in d.styles:
        st=d.styles[name]
        print(name,'font',st.font.name,'size',st.font.size.pt if st.font.size else None,'bold',st.font.bold,'align',st.paragraph_format.alignment,'space',st.paragraph_format.space_before,st.paragraph_format.space_after,'line',st.paragraph_format.line_spacing)
print('--- HEADINGS / non-empty paras ---')
for i,p in enumerate(d.paragraphs):
    t=' '.join(p.text.split())
    if not t: continue
    st=p.style.name if p.style else ''
    fs=next((r.font.size.pt for r in p.runs if r.text and r.font.size),None)
    bold=any(r.bold for r in p.runs if r.text)
    if st.startswith('Heading') or fs in (13,14,15,16,18,20,22,24) or bold or re.match(r'^(CHƯƠNG|PHẦN|[0-9]+(\.[0-9]+)*\s)',t,re.I):
        print(i,'STYLE',st,'SIZE',fs,'BOLD',bold,repr(t[:240]))
print('--- TABLES ---')
for ti,t in enumerate(d.tables):
    print('TABLE',ti,'rows',len(t.rows),'cols',len(t.columns),'first', [c.text.strip().replace('\n',' / ')[:120] for c in t.rows[0].cells] if t.rows else [])
print('--- CAPTIONS ---')
for i,p in enumerate(d.paragraphs):
    t=' '.join(p.text.split())
    if re.match(r'^(Hình|Bảng)\s+\d+',t): print(i,t[:300])
