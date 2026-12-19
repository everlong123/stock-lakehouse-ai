$ErrorActionPreference='Stop'
$base=Split-Path -Parent $MyInvocation.MyCommand.Path
$docx=Join-Path $base 'KLTN_03_hoan_thien.docx'
$pdf=Join-Path $base 'KLTN_03_hoan_thien_fast.pdf'
$tmp=Join-Path $env:TEMP ('thesis_fast_'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp -Force | Out-Null
$tmpDocx=Join-Path $tmp 'thesis.docx'; $tmpPdf=Join-Path $tmp 'thesis.pdf'; Copy-Item $docx $tmpDocx -Force
$word=$null; $doc=$null
try {
 $word=New-Object -ComObject Word.Application; $word.Visible=$false; $word.DisplayAlerts=0
 $word.AutomationSecurity=3; $word.Options.SaveNormalPrompt=$false; $word.Options.UpdateLinksAtOpen=$false; $word.Options.Pagination=$false
 $doc=$word.Documents.Open($tmpDocx,$false,$false,$false,'','',$false,'','',0,0,$false,$true)
 Write-Output ('PAGES_BEFORE='+$doc.ComputeStatistics(2))
 $doc.ExportAsFixedFormat($tmpPdf,17,$false,0,0,0,0,0,$false,$true,0,$false,$false,$false)
 Write-Output 'EXPORT_DONE'
 $doc.Close(0);$doc=$null
} finally { if($null -ne $doc){try{$doc.Close(0)}catch{}}; if($null -ne $word){try{$word.Quit()}catch{}} }
if(Test-Path $tmpPdf){Copy-Item $tmpPdf $pdf -Force; Write-Output ('PDF='+$pdf)}
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
