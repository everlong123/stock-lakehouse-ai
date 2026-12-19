import zipfile
from pathlib import Path
p=Path('KHOA_LUAN/KLTN_03_hoan_thien.docx'); out=Path('KHOA_LUAN/_embedded17.png')
with zipfile.ZipFile(p) as z: out.write_bytes(z.read('word/media/image17.png'))
print(out)
