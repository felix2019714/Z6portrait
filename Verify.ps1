param([string]$LoaderFile)
$ErrorActionPreference='Stop'
foreach ($file in @('modules/Grid.BIN','modules/BATDISP.BIN','optional/BATDISP.BIN','i-only/BATDISP.BIN')){
    $path=Join-Path $PSScriptRoot "$file"
    $sha=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    $expect=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'SHA256.txt')
    if ($expect -cnotcontains "$sha  $file") { throw "File mismatch: $file" }
    Write-Output "$file SHA256 OK"
}
if (!$LoaderFile) {Write-Output 'No loader file supplied. Compatibility unknown.'; return}
$item=Get-Item -LiteralPath $LoaderFile
if ($item.PSIsContainer -or $item.Name -ine 'EG162080.BIN') {throw 'Expected an existing EG162080.BIN file.'}
$hash=(Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
switch ($hash) {
    'e05ef59c3a46a369b708a9308fb666122f8240baa9eb58c0e3dce32114e76da8' {Write-Output 'Matches WL Z6 C3.80 2026-12-14 CN file'}
    '1e4e572e76be83f8e264b47d26efacb8adf69d0f1a4fb1bf243281d65eceb659' {throw 'This navigation test targets the matching CN build only.'}
    default {throw 'Unrecognized loader. Do not use these modules with it.'}
}
Write-Output 'File identity only. Camera status and runtime safety NOT verified.'
