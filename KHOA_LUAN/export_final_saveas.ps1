$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
$docx = Join-Path $base 'KLTN_03_hoan_thien.docx'
$pdf = Join-Path $base 'KLTN_03_hoan_thien_saveas.pdf'
$tmp = Join-Path $env:TEMP ('thesis_saveas_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$tmpDocx = Join-Path $tmp 'thesis.docx'
Copy-Item $docx $tmpDocx -Force
$word = $null; $doc = $null
try {
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $word.AutomationSecurity = 3
  $word.Options.SaveNormalPrompt = $false
  $word.Options.UpdateLinksAtOpen = $false
  $word.Options.Pagination = $false
  $doc = $word.Documents.Open($tmpDocx, $false, $false, $false, '', '', $false, '', '', 0, 0, $false, $true)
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
  Write-Output ("PAGES=" + $doc.ComputeStatistics(2))
  $doc.SaveAs2($pdf, 17)
  Write-Output "SAVEAS_DONE"
  $doc.Close(0); $doc = $null
} finally {
  if ($null -ne $doc) { try { $doc.Close(0) } catch {} }
  if ($null -ne $word) { try { $word.Quit() } catch {} }
}
if(Test-Path $pdf){ Write-Output "PDF=$pdf" }
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
