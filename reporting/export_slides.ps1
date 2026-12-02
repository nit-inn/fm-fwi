# Export every slide of a .pptx to PNG via PowerPoint COM (for visual QA).
param([string]$Deck = "outputs\FM_FWI_BTP.pptx", [string]$OutDir = "outputs\deck_qa")
$deckPath = (Resolve-Path $Deck).Path
$out = Join-Path (Get-Location) $OutDir
New-Item -ItemType Directory -Force $out | Out-Null
Get-ChildItem $out -Filter *.png | Remove-Item -Force
$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Open($deckPath, $true, $false, $false)
$i = 1
foreach ($s in $pres.Slides) { $s.Export((Join-Path $out ("slide{0:D2}.png" -f $i)), "PNG", 1600, 900); $i++ }
$pres.Close(); $app.Quit()
Get-ChildItem $out -Filter *.png | Select-Object -ExpandProperty FullName
