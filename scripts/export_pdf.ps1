# Requires Microsoft Word installed. Converts the DOCX report to PDF.
param([string]$ReportName = 'poyasnitelnaya_zapiska')
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $root = Split-Path -Parent $PSScriptRoot
    $docx = [string](Join-Path $root "docs\$ReportName.docx")
    $pdf = [string](Join-Path $root "docs\$ReportName.pdf")
    $doc = $word.Documents.Open((Resolve-Path $docx).Path)
    $doc.SaveAs([ref] $pdf, [ref] 17)
    $doc.Close([ref] $false)
    Write-Output "PDF_OK $pdf"
} finally {
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}
