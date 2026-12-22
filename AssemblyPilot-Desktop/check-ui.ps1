param([switch]$SideBySide)
$ErrorActionPreference='Stop'
$target = if ($SideBySide) { 'dist-0.4' } else { 'dist' }
Set-Location -LiteralPath $PSScriptRoot
$profileDir = Join-Path $PSScriptRoot ('.checks/ui-'+[DateTime]::Now.ToString('HHmmss'))
New-Item -ItemType Directory -Path $profileDir | Out-Null
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:winexe /platform:x64 /define:UI_CHECK /codepage:65001 "/out:$target/PilotTest.exe" "/r:$target/Microsoft.Web.WebView2.Core.dll" "/r:$target/Microsoft.Web.WebView2.WinForms.dll" /r:System.Web.Extensions.dll Host.cs CheckUI.cs
if ($LASTEXITCODE) {throw 'Compile test'}
$app = Start-Process -FilePath "$PSScriptRoot/$target/PilotTest.exe" -WindowStyle Hidden -Environment @{LOCALAPPDATA=$profileDir;WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--disable-webgl --disable-gpu'} -PassThru
Write-Output $profileDir
$app.WaitForExit()
Remove-Item -LiteralPath "$PSScriptRoot/$target/PilotTest.exe"
if ($app.ExitCode) {Get-Content -LiteralPath "$profileDir/AssemblyPilot-AI-0.4/failure.txt"; throw "WebView2 smoke test"}
Get-Content -LiteralPath "$profileDir/AssemblyPilot-AI-0.4/ok.txt"
