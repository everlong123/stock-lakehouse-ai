# -*- coding: utf-8 -*-
# Điều khiển Word qua PowerShell để cập nhật các trường tài liệu và xuất PDF.
# Xuat .docx sang .pdf bang Word COM qua PowerShell, cap nhat truong.
#
# Cac nguyen gon da xac nhan bang bench (bench_pdf.py, do ngay 24/11/2026):
#   1. $doc.Save() mo hop thoai backstage "Save this file" -> script treo vo han.
#      => dung SaveAs2 voi duong dan tuyet doi (neu can luu .docx).
#   2. ExportAsFixedFormat voi DocStructureTags=$true (tagged PDF) rat cham:
#      >5 phut va khong ghi ra file tren may nay.
#      => tat tagged PDF (tham so thu 13). Do duoc: 41,6 giay cho 106 trang.
#   3. Cap nhat truong 2 lan lap + Repaginate rat toi. => cap nhat 1 lan.
#   4. PrintOut vao may in ao "Microsoft Print to PDF" that bai loi
#      "document window is not active" khi Word chay an (Visible=$false).
#      => dung ExportAsFixedFormat.
$ErrorActionPreference = "Stop"

# Ghi thông báo rồi đẩy ngay nội dung ra đầu ra để theo dõi tiến độ xuất tài liệu.
function Log($m) { Write-Output $m; [Console]::Out.Flush() }

$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$docx = Join-Path $base "KHOA_LUAN_TOT_NGHIEP_HCMUTE.docx"
$pdf  = Join-Path $base "KHOA_LUAN_TOT_NGHIEP_HCMUTE.pdf"

if (-not (Test-Path $docx)) { Log "[LOI] Khong tim thay: $docx"; exit 1 }

$tmp = Join-Path $env:TEMP ("khoaluan_pdf_" + [guid]::NewGuid().ToString("N").Substring(0,8))
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$tmpDocx = Join-Path $tmp "thesis.docx"
$tmpPdf  = Join-Path $tmp "thesis.pdf"
Copy-Item $docx $tmpDocx -Force
Log "[..] Ban sao tam: $tmpDocx"

$word = $null
$doc  = $null
try {
    Log "[..] Khoi dong Microsoft Word..."
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    $word.AutomationSecurity = 3
    $word.Options.SaveNormalPrompt = $false
    $word.Options.UpdateLinksAtOpen = $false
    $word.Options.Pagination = $false          # tat tu dong phan trang khi mo
    Log "[..] Word da khoi dong"

    Log "[..] Mo tai lieu..."
    # Open(FileName, ConfirmConversions, ReadOnly, AddToRecentFiles, PasswordDocument,
    #      PasswordTemplate, Revert, WritePasswordDocument, WritePasswordTemplate,
    #      Format, Encoding, Visible, OpenAndRepair, DocumentDirection, NoEncodingDialog)
    $doc = $word.Documents.Open($tmpDocx, $false, $false, $false, "", "", $false, "", "", 0, 0, $false, $true)
    Log "[..] Da mo tai lieu"

    # --- Cap nhat truong: 1 lan duy nhat + repaginate
    Log "[..] Cap nhat truong (TOC, PAGEREF, so trang)..."
    $t0 = Get-Date
    foreach ($story in $doc.StoryRanges) {
        $rng = $story
        while ($null -ne $rng) {
            try { $null = $rng.Fields.Update() } catch {}
            try { $rng = $rng.NextStoryRange } catch { $rng = $null }
        }
    }
    foreach ($toc in $doc.TablesOfContents) { try { $toc.Update() } catch {} }
    $word.Options.Pagination = $true
    $doc.Repaginate()
    Log ("[..] Cap nhat truong xong sau {0:N1}s" -f ((Get-Date) - $t0).TotalSeconds)

    $pages = $doc.ComputeStatistics(2)
    $words = $doc.ComputeStatistics(0)
    $chars = $doc.ComputeStatistics(3)
    Log ("[OK] So trang: {0} | Tu: {1} | Ky tu: {2}" -f $pages, $words, $chars)

    # --- Xuat PDF (KHONG tagged PDF -> nhanh hon 8 lan)
    Log "[..] Xuat PDF..."
    if (Test-Path $tmpPdf) { Remove-Item $tmpPdf -Force }
    $t1 = Get-Date
    # ExportAsFixedFormat: OutputFileName, ExportFormat(17=PDF), OpenAfterExport,
    # OptimizeFor(0=Print), Range(0=AllDocument), From, To, Item(0=Content),
    # IncludeDocProps, KeepIRM, CreateBookmarks(0=NoBookmarks),
    # DocStructureTags, BitmapMissingFonts, UseISO19005_1
    # => tat tagged PDF va bitmap font: nhanh gap ~8 lan (do bang 24/11/2026).
    $doc.ExportAsFixedFormat($tmpPdf, 17, $false, 0, 0, 0, 0, 0, $false, $true, 0, $false, $false, $false)
    Log ("[..] Xuat PDF xong sau {0:N1}s" -f ((Get-Date) - $t1).TotalSeconds)

    $doc.Close(0)
    $doc = $null
} finally {
    if ($null -ne $doc) { try { $doc.Close(0) } catch {} }
    if ($null -ne $word) {
        try { $word.Quit() } catch {}
        try { [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null } catch {}
    }
    Start-Sleep -Seconds 1
    Get-Process WINWORD -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
}

if (Test-Path $tmpPdf) {
    Copy-Item $tmpPdf $pdf -Force
    $mb = [math]::Round((Get-Item $pdf).Length / 1MB, 2)
    Log ("[OK] Da xuat PDF: {0} ({1} MB)" -f $pdf, $mb)
} else {
    Log "[LOI] Khong tao duoc PDF tam"
    exit 1
}
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
