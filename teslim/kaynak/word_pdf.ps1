# Raporu Word ile açar: içindekiler ve alanları günceller, {SAYFA} yerine toplam sayfa
# sayısını yazar, .docx olarak kaydeder ve PDF'e dönüştürür.
#   pwsh teslim/kaynak/word_pdf.ps1 teslim/BMU_Proje_Raporu.docx
param([Parameter(Mandatory)] [string] $Docx)

$path = (Resolve-Path $Docx).Path
$pdf = [IO.Path]::ChangeExtension($path, ".pdf")
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($path)
    $doc.Fields.Update() | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $pages = $doc.ComputeStatistics(2)  # wdStatisticPages
    $find = $doc.Content.Find
    $find.Execute("{SAYFA}", $false, $false, $false, $false, $false, $true, 1, $false, "$pages", 2) | Out-Null
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    $doc.Save()
    $doc.ExportAsFixedFormat($pdf, 17)  # wdExportFormatPDF
    $doc.Close($false)
    "Sayfa: $pages"
    "PDF: $pdf"
}
finally {
    $word.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
