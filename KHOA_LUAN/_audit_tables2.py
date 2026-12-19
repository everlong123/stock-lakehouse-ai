from docx import Document
import sys
doc=Document(sys.argv[1])
for ti in range(18,24):
 t=doc.tables[ti]
 print(f'### TABLE {ti} rows={len(t.rows)} cols={len(t.columns)}')
 for row in t.rows:
  print(' | '.join(c.text.replace('\\n',' / ') for c in row.cells))
