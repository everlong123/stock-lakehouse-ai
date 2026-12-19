from docx import Document
import sys
p=sys.argv[1]
doc=Document(p)
for ti,t in enumerate(doc.tables):
    rows=[]
    for row in t.rows:
        rows.append(' | '.join(c.text.replace('\\n',' / ') for c in row.cells))
    txt='\\n'.join(rows)
    if any(x in txt for x in ['Bảng 6.1','Bảng 6.2','Tổng lợi nhuận','Số trường hợp','Chiến lược']):
        print(f'### TABLE {ti} rows={len(t.rows)} cols={len(t.columns)}')
        print(txt)
