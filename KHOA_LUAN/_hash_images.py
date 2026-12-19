import zipfile,hashlib,os
from pathlib import Path
p=Path('KHOA_LUAN/KLTN_03_hoan_thien.docx'); target=Path('KHOA_LUAN/figures/fig07_duong_gia_tri_danh_muc.png').read_bytes(); print('target',len(target),hashlib.md5(target).hexdigest())
with zipfile.ZipFile(p) as z:
 for n in z.namelist():
  if n.startswith('word/media/'):
   b=z.read(n); print(n,len(b),hashlib.md5(b).hexdigest(), 'MATCH' if b==target else '')
