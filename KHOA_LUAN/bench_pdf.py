# -*- coding: utf-8 -*-
# Chạy nhiều chế độ xuất PDF và so thời gian, số trang cùng dung lượng để khoanh nguyên nhân chậm.
# Do bench: xuat PDF Word COM tren cac bien theo de tim nguyen gon lam chay.
# Tieu chi: thoi gian tao PDF + so trang + dung luong.
import os
import shutil
import subprocess
import sys
import tempfile
import time

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx")

PS = r'''
$ErrorActionPreference = "Stop"
$src = $args[0]
$out = $args[1]
$mode = $args[2]

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$word.AutomationSecurity = 3
$word.Options.SaveNormalPrompt = $false
$word.Options.Pagination = $false
$doc = $word.Documents.Open($src, $false, $false, $false, "", "", $false, "", "", 0, 0, $false, $true)

if ($mode -ne "noFields") {
    foreach ($story in $doc.StoryRanges) {
        $rng = $story
        while ($null -ne $rng) {
            try { $null = $rng.Fields.Update() } catch {}
            try { $rng = $rng.NextStoryRange } catch { $rng = $null }
        }
    }
    foreach ($toc in $doc.TablesOfContents) { try { $toc.Update() } catch {}
    }
}
$word.Options.Pagination = $true
$doc.Repaginate()
$pages = $doc.ComputeStatistics(2)
Write-Output ("PAGES={0}" -f $pages)

if ($mode -eq "exportPlain") {
    $doc.ExportAsFixedFormat($out, 17, $false, 0, 0, 0, 0, 0, $false, $true, 0, $false, $false, $false)
} elseif ($mode -eq "exportBookmarks") {
    $doc.ExportAsFixedFormat($out, 17, $false, 0, 0, 0, 0, 0, $false, $true, 1, $false, $false, $false)
} elseif ($mode -eq "printToFile") {
    $doc.PrintOut($false, $false, 0, "Microsoft Print to PDF", "", "", 0, "", $false, 0, 0, $false)
}

$doc.Close(0)
$word.Quit()
'''


# Trả về 2 giá trị theo thứ tự dt, size.
def run(mode, label):
    tmp = tempfile.mkdtemp(prefix="bench_")
    src = os.path.join(tmp, "t.docx")
    out = os.path.join(tmp, "t.pdf")
    shutil.copy2(SRC, src)
    ps_path = os.path.join(tmp, "b.ps1")
    # with quản lý tài nguyên vừa mở và đóng lại khi rời khối, kể cả khi có lỗi.
    with open(ps_path, "w", encoding="utf-8") as f:
        f.write(PS)
    t0 = time.time()
    p = subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path, src, out, mode],
        capture_output=True, text=True, timeout=900)
    dt = time.time() - t0
    # Python xét os.path.exists(out) rồi chỉ tính nhánh được chọn để gán cho size.
    size = os.path.getsize(out) if os.path.exists(out) else 0
    print(f"=== {label} ({mode}) ===")
    print(f"  time   : {dt:.1f}s")
    print(f"  pdf    : {size/1024/1024:.2f} MB")
    for line in (p.stdout or "").splitlines():
        if line.strip():
            print("  out    :", line.strip())
    err = (p.stderr or "").strip()
    if err:
        print("  err    :", err.splitlines()[0][:200])
    subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                    "Get-Process WINWORD -ErrorAction SilentlyContinue | Stop-Process -Force"],
                   capture_output=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return dt, size


# Python chạy khối này khi mở tệp như chương trình chính. Khi tệp được import, phần khởi chạy được bỏ qua.
if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "exportPlain"
    label = sys.argv[2] if len(sys.argv) > 2 else mode
    run(mode, label)
