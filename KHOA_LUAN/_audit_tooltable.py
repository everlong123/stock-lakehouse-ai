from docx import Document
import sys
doc=Document(sys.argv[1])
for ti,t in enumerate(doc.tables):
 txt='\\n'.join(' | '.join(c.text.replace('\\n',' / ') for c in row.cells) for row in t.rows)
 if 'Tên công cụ' in txt or 'Công cụ' in txt or 'get_public_guide' in txt:
  print(f'### TABLE {ti} rows={len(t.rows)} cols={len(t.columns)}')
  print(txt)
