$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$target='dist-0.7-preview'
if(!(Test-Path "$target/runtime/python.exe")){
    if(Test-Path $target){throw 'Incomplete target'}
    Copy-Item dist-0.6.3 $target -Recurse
}
Copy-Item ../AssemblyPilot-R03/p0/eda.py "$target/engine"
Copy-Item engine/*.py "$target/engine"
Copy-Item ui/index.html "$target/ui"
$film='../../examples/WhaleStrum-R2/AssemblyPilot-WhaleStrum.mp4'
$tour='false'
if(Test-Path $film){
    Copy-Item -LiteralPath $film -Destination "$target/ui/whale.mp4"
    $tour='true'
}
Copy-Item Contour.md "$target/Contour.md"
& node_modules/.bin/tsc.cmd --noEmit --target ES2022 --jsx react --moduleResolution bundler --module ESNext --skipLibCheck ui/main.tsx
if($LASTEXITCODE){throw 'UI type check'}
& node_modules/.bin/esbuild.cmd ui/main.tsx --bundle --minify --legal-comments=external --target=chrome120 "--define:WHALE_TOUR=$tour" "--outfile=$target/ui/app.js"
if($LASTEXITCODE){throw 'UI bundle'}
& "$env:WINDIR/Microsoft.NET/Framework64/v4.0.30319/csc.exe" /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 /win32icon:pilot.ico "/out:$target/AssemblyPilot.exe" "/r:$target/Microsoft.Web.WebView2.Core.dll" "/r:$target/Microsoft.Web.WebView2.WinForms.dll" /r:System.Web.Extensions.dll Host.cs
if($LASTEXITCODE){throw 'Host build'}
