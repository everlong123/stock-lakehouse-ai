from pathlib import Path
import shutil
import tempfile
import zipfile


docx = Path(__file__).resolve().parent / "KLTN_03_hoan_thien.docx"
figure = Path(__file__).resolve().parent / "figures" / "fig07_duong_gia_tri_danh_muc.png"
tmp = docx.with_suffix(".tmp.docx")

with zipfile.ZipFile(docx, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename == "word/media/image17.png":
            data = figure.read_bytes()
        zout.writestr(item, data)

shutil.move(tmp, docx)
print(f"Replaced embedded Figure 6.2 in {docx}")
