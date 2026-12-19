import zipfile,io
from PIL import Image
p='KHOA_LUAN/KLTN_03_hoan_thien.docx'
with zipfile.ZipFile(p) as z:
 for n in sorted([x for x in z.namelist() if x.startswith('word/media/')]):
  im=Image.open(io.BytesIO(z.read(n))); print(n,im.size)
