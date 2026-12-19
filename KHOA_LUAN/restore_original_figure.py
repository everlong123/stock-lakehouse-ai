from pathlib import Path
import shutil
import zipfile

base = Path(__file__).resolve().parent
source = base / "KLTN_03.docx"
target = base / "KLTN_03_hoan_thien.docx"
tmp = target.with_suffix('.tmp.docx')
with zipfile.ZipFile(source, 'r') as zsrc, zipfile.ZipFile(target, 'r') as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
    original = zsrc.read('word/media/image17.png')
    for item in zin.infolist():
        data = original if item.filename == 'word/media/image17.png' else zin.read(item.filename)
        zout.writestr(item, data)
shutil.move(tmp, target)
print('Restored the original embedded Figure 6.2 image for reliable Word rendering.')
