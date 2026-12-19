from docx import Document
import os,sys,re,glob
root=sys.argv[1]
for path in glob.glob(os.path.join(root,'**','*.docx'),recursive=True):
    print('\n###',os.path.basename(path))
    try:
      d=Document(path)
      print('paras',len(d.paragraphs),'tables',len(d.tables),'images',len(d.inline_shapes),'sections',len(d.sections))
      for i,s in enumerate(d.sections): print('sec',i,'page',round(s.page_width.cm,1),round(s.page_height.cm,1),'margins',round(s.top_margin.cm,1),round(s.bottom_margin.cm,1),round(s.left_margin.cm,1),round(s.right_margin.cm,1))
      for i,p in enumerate(d.paragraphs):
        t=' '.join(p.text.split())
        if t and (i<80 or re.match(r'^(MỤC|DANH|TÓM|PHẦN|CHƯƠNG|TÀI|PHỤ|Bảng|Hình|[0-9]+\.)',t,re.I)):
          print(i,p.style.name,repr(t[:180]))
      for ti,t in enumerate(d.tables[:10]): print('table',ti,len(t.rows),len(t.columns),[c.text.strip().replace('\n',' / ')[:80] for c in t.rows[0].cells])
    except Exception as e: print('ERR',e)
