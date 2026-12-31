param([switch]$Runtime, [switch]$Installer, [switch]$SideBySide, [string]$GeometryEnv=$env:ASSEMBLYPILOT_GEOMETRY)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location -LiteralPath $PSScriptRoot
function Get-VerifiedArchive($Url,$Name,$Hash) {
    if (!(Test-Path $Name)) { Invoke-WebRequest $Url -OutFile $Name }
    if ((Get-FileHash $Name).Hash -ne $Hash) { throw "Unexpected archive: $Name" }
}
$version = (Get-Content package.json -Raw | ConvertFrom-Json).version
$target = if ($SideBySide) { "dist-$version" } else { 'dist' }
New-Item -ItemType Directory -Force vendor,$target,"$target/ui","$target/engine" | Out-Null
if (!(Test-Path vendor/webview/lib)) {
    Get-VerifiedArchive 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4402.50/microsoft.web.webview2.1.0.4402.50.nupkg' vendor/webview.zip 'CE932A5FC2E49A050839434EEC3D31F8FF0B7CB8E2FFCC79CB541B256F4B1F2B'
    Expand-Archive vendor/webview.zip vendor/webview
}
if (!(Test-Path node_modules/esbuild)) { npm ci --no-audit --no-fund; if ($LASTEXITCODE) {throw 'npm ci'} }
$geometry = if ($GeometryEnv) { $GeometryEnv } else { '.venv' }
if (!(Test-Path -LiteralPath "$geometry/Scripts/python.exe")) { throw 'Set -GeometryEnv to the trusted .wrench directory' }
if ($SideBySide -and !$Runtime -and !(Test-Path "$target/runtime") -and (Test-Path dist-0.6/runtime/python314._pth)) {
    Copy-Item -LiteralPath dist-0.6/runtime -Destination "$target/runtime" -Recurse
}
if ($Runtime -or !(Test-Path "$target/runtime/python314._pth")) {
    uv pip install --target vendor/excel --link-mode copy openpyxl==3.1.5
    if ($LASTEXITCODE) {throw 'Excel dependencies'}
    & "$geometry/Scripts/python.exe" runtime.py $target
    if ($LASTEXITCODE) {throw 'Runtime'}
}
foreach ($file in 'eda','sweep','intake') {Copy-Item "../AssemblyPilot-R03/p0/$file.py" "$target/engine"}
foreach ($rev in '02','03') {
    foreach ($file in 'planner','acceptance') {Copy-Item "../AssemblyPilot-R$rev/p0/$file.py" "$target/engine/$file$rev.py"}
}
Copy-Item engine/*.py "$target/engine"
if (Test-Path skills) {
    Copy-Item skills -Destination $target -Recurse -Force
    Copy-Item THIRD_PARTY_NOTICES.md $target
}
if (Test-Path AI工作台.md) { Copy-Item AI工作台.md $target }
Copy-Item '0.5-验收记录.md','复杂板实测.md' $target
Copy-Item '批量试装.md','混合装配.md' $target
Copy-Item PCB变更说明.md $target
Copy-Item vendor/webview/lib/net462/Microsoft.Web.WebView2.Core.dll,vendor/webview/lib/net462/Microsoft.Web.WebView2.WinForms.dll,vendor/webview/runtimes/win-x64/native/WebView2Loader.dll $target
Copy-Item vendor/webview/LICENSE.txt "$target/WebView2-LICENSE.txt"
Copy-Item vendor/webview/NOTICE.txt "$target/WebView2-NOTICE.txt"
& "$geometry/Scripts/python.exe" icon.py
if ($LASTEXITCODE) {throw 'Icon'}
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 /win32icon:pilot.ico "/out:$target/AssemblyPilot.exe" "/r:$target/Microsoft.Web.WebView2.Core.dll" "/r:$target/Microsoft.Web.WebView2.WinForms.dll" /r:System.Web.Extensions.dll Host.cs
if ($LASTEXITCODE) {throw 'Host'}
Copy-Item ui/index.html "$target/ui"
$tutorial = "samples/AssemblyPilot-$version-中文演示.mp4"
if (!(Test-Path -LiteralPath $tutorial)) { throw "Missing matching tutorial: $tutorial" }
Copy-Item -LiteralPath $tutorial -Destination "$target/ui/tutorial.mp4"
& node_modules/.bin/tsc --noEmit --target ES2022 --jsx react --moduleResolution bundler --module ESNext --skipLibCheck ui/main.tsx
if ($LASTEXITCODE) {throw 'TypeScript'}
& node_modules/.bin/esbuild ui/main.tsx --bundle --minify --legal-comments=external --target=chrome120 "--outfile=$target/ui/app.js"
if ($LASTEXITCODE) {throw 'UI'}
foreach ($pkg in 'react','react-dom','three','lucide-react','scheduler') {
    Copy-Item "node_modules/$pkg/LICENSE" "$target/$pkg-license.txt"
}
if (Test-Path README.md) {Copy-Item README.md $target}
if ($Installer) {
    & "$target/runtime/python.exe" -B -X utf8 check-package.py $target
    if ($LASTEXITCODE) {throw 'Distribution audit'}
    if ((Test-Path "$target/PilotTest.exe") -or (Test-Path "$target/PilotTour.exe")) {throw 'Close the UI check before packaging'}
    if (!(Test-Path vendor/nsis/makensis.exe)) {
        Get-VerifiedArchive 'https://github.com/electron-userland/electron-builder-binaries/releases/download/nsis-3.0.4.1/nsis-3.0.4.1.7z' vendor/nsis.7z '9877DF902530F96357D13A7A31AE2B9DF67F48B11FFC9A1700A7C961574EC5FA'
        & 'C:/Program Files/7-Zip/7z.exe' x vendor/nsis.7z -ovendor/nsis -bso0
    }
    $base = (Resolve-Path $target).Path
    Get-ChildItem -LiteralPath $base -Recurse -Force | Sort-Object FullName -Descending | ForEach-Object {
        $command = if ($_.PSIsContainer) { 'RMDir' } else { 'Delete' }
        $command+' "$INSTDIR'+$_.FullName.Substring($base.Length).Replace('$','$$')+'"'
    } | Set-Content -Encoding utf8BOM vendor/remove-files.nsh
    & vendor/nsis/makensis.exe /V2 /INPUTCHARSET UTF8 "/DVERSION=$version" "/DTARGET=$target" setup.nsi
    if ($LASTEXITCODE) {throw 'NSIS'}
}
