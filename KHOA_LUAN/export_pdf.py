# -*- coding: utf-8 -*-
"""Xuat KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx sang PDF qua Word COM.

Day la duong xuat PDF da duoc DO BENCH va xac nhan hoat dong (24/11/2026):
106 trang, ~2,2 MB, khoang 40-60 giay.

Cac nguyen gon quan trong (xem ghi chu trong file export_pdf.ps1):
  - ExportAsFixedFormat voi DocStructureTags=$false va BitmapMissingFonts=$false.
    Bat tagged PDF lam thoi gian xuat vuot qua 5 phut va khong ghi ra file.
  - Cap nhat truong DUNG MOT LAN roi Repaginate. Cap nhat hai lan rat toi.
  - Dung Copy + mo ban sao trong thu muc tam de khong de doi file .docx goc.

Chay:  python export_pdf.py
"""
# Điều phối xuất PDF bằng Word COM từ dòng lệnh và theo dõi việc hoàn tất.
import os
import shutil
import subprocess
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")
DST = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf")

PS = r"""
$ErrorActionPreference = "Stop"
$src = $args[0]
$out = $args[1]

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$word.AutomationSecurity = 3
$word.Options.SaveNormalPrompt = $false
$word.Options.Pagination = $false
$doc = $word.Documents.Open($src, $false, $false, $false, "", "", $false, "", "", 0, 0, $false, $true)

foreach ($story in $doc.StoryRanges) {
    $rng = $story
    while ($null -ne $rng) {
        try { $null = $rng.Fields.Update() } catch {}
        try { $rng = $rng.NextStoryRange } catch { $rng = $null }
    }
}
foreach ($toc in $doc.TablesOfContents) { try { $toc.Update() } catch {} }

# Ep lai font Times New Roman cho style muc luc: Word sinh lai cac dong
# muc luc khi Update() va gan font mac dinh (Cambria) cho phan "dot leader".
foreach ($sn in @("TOC 1", "TOC 2", "TOC 3", "TOC 4", "TOC Heading")) {
    try {
        $s = $doc.Styles.Item($sn)
        $s.Font.Name = "Times New Roman"
        $s.Font.NameAscii = "Times New Roman"
        $s.Font.NameOther = "Times New Roman"
        $s.Font.Size = 13
    } catch {}
}
# Ep font cho cac run thuoc truong TOC (ke ca phan cham de cham "....")
foreach ($toc in $doc.TablesOfContents) {
    try { $toc.Range.Font.Name = "Times New Roman" } catch {}
    try { $toc.Range.Font.Size = 13 } catch {}
}

$word.Options.Pagination = $true
$doc.Repaginate()
$pages = $doc.ComputeStatistics(2)
$words = $doc.ComputeStatistics(0)
Write-Output ("PAGES={0}" -f $pages)
Write-Output ("WORDS={0}" -f $words)

# ExportAsFixedFormat: FileName, Format(17=PDF), OpenAfterExport, OptimizeFor,
# Range, From, To, Item, IncludeDocProps, KeepIRM, CreateBookmarks(0=None),
# DocStructureTags(False), BitmapMissingFonts(False), UseISO19005_1(False)
$doc.ExportAsFixedFormat($out, 17, $false, 0, 0, 0, 0, 0, $false, $true, 0, $false, $false, $false)

$doc.Close(0)
$word.Quit()
"""


# Trong thân hàm có lời gọi subprocess.run trong khối xử lý.
def kill_word():
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command",
         "Get-Process WINWORD -ErrorAction SilentlyContinue | Stop-Process -Force"],
        capture_output=True)


# Vòng for lấy lần lượt từng phần tử trong (p.stdout or '').splitlines() và gán vào line để xử lý.
def main():
    if not os.path.exists(SRC):
        print(f"[LOI] Khong tim thay: {SRC}")
        return 1

    tmp = tempfile.mkdtemp(prefix="khoaluan_pdf_")
    src = os.path.join(tmp, "thesis.docx")
    out = os.path.join(tmp, "thesis.pdf")
    ps_path = os.path.join(tmp, "export.ps1")
    shutil.copy2(SRC, src)
    # with quản lý tài nguyên vừa mở và đóng lại khi rời khối, kể cả khi có lỗi.
    with open(ps_path, "w", encoding="utf-8") as f:
        f.write(PS)

    print(f"[..] Ban sao tam: {src}")
    t0 = time.time()
    try:
        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", ps_path, src, out],
            capture_output=True, text=True, timeout=1800)
    finally:
        kill_word()

    dt = time.time() - t0
    for line in (p.stdout or "").splitlines():
        if line.strip():
            print("   ", line.strip())
    if p.returncode != 0:
        print("[LOI] Word COM that bai:")
        print((p.stderr or "")[:1500])
        return 1

    if not os.path.exists(out) or os.path.getsize(out) == 0:
        print("[LOI] Khong tao duoc file PDF")
        print((p.stderr or "")[:1500])
        return 1

    shutil.copy2(out, DST)
    mb = os.path.getsize(DST) / 1024 / 1024
    print(f"[OK] Da xuat PDF: {DST} ({mb:.2f} MB) trong {dt:.1f}s")
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    sys.exit(main())
