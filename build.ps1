# Dandelion FlipClock (cn.dandelion.flipclock) standalone build script.
# Uses a pure-ASCII temp work dir because Windows aapt2 fails on non-ASCII paths.
# Pure ASCII file so Windows PowerShell 5.1 reads it without BOM issues.
param(
    [string]$VersionCode = "1",
    [string]$VersionName = "1.0.0"
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

$JDK = $null
$candidates = @(
    $env:JAVA_HOME,
    'D:\AIwork\_tools\jdk17\jdk-17.0.20.1+1',
    'C:\Program Files\Android\Android Studio\jbr'
)
foreach ($c in $candidates) {
    if ($c -and (Test-Path (Join-Path $c 'bin\javac.exe'))) { $JDK = $c; break }
}
if (-not $JDK) { throw "JDK 17 not found (set JAVA_HOME)" }

$SDK = "$env:LOCALAPPDATA\Android\Sdk"
$BT = "$SDK\build-tools\36.1.0"
$PLAT = Join-Path $Root 'platform\android-35\android.jar'

$Build = Join-Path $env:TEMP "flipclock_apk_build"
if (Test-Path $Build) { Remove-Item -LiteralPath $Build -Recurse -Force }
New-Item -ItemType Directory -Path "$Build\app", "$Build\classes", "$Build\gen", "$Build\dex", "$Build\platform" -Force | Out-Null

Copy-Item -LiteralPath $PLAT -Destination "$Build\platform\android.jar" -Force
$PLAT_B = "$Build\platform\android.jar"

foreach ($p in @($BT, "$Root\keystore\keystore.properties", "$Root\keystore\flipclock-release.keystore")) {
    if (-not (Test-Path $p)) { throw "Missing dependency: $p" }
}

$env:JAVA_HOME = $JDK
$env:Path = "$JDK\bin;$env:Path"
$env:JAVA_TOOL_OPTIONS = "-Duser.language=en -Dfile.encoding=UTF-8"
$UTF8 = New-Object System.Text.UTF8Encoding($false)

$props = @{}
Get-Content "$Root\keystore\keystore.properties" -Encoding UTF8 | ForEach-Object {
    $line = $_.Trim()
    if ($line -and -not $line.StartsWith('#') -and $line.Contains('=')) {
        $kv = $line.Split('=', 2)
        $props[$kv[0].Trim()] = $kv[1]
    }
}
$KS = Join-Path $Root $props['storeFile']
Copy-Item -LiteralPath $KS -Destination "$Build\release.keystore" -Force
$KS_B = "$Build\release.keystore"

Copy-Item -Path "$Root\app\res" -Destination "$Build\app\res" -Recurse -Force
Copy-Item -Path "$Root\app\assets" -Destination "$Build\app\assets" -Recurse -Force
Copy-Item -Path "$Root\app\src" -Destination "$Build\app\src" -Recurse -Force
$mfText = [IO.File]::ReadAllText("$Root\app\AndroidManifest.xml", $UTF8)
$mfText = [regex]::Replace($mfText, 'android:versionCode="\d+"', "android:versionCode=`"$VersionCode`"")
$mfText = [regex]::Replace($mfText, 'android:versionName="[^"]+"', "android:versionName=`"$VersionName`"")
[IO.File]::WriteAllText("$Build\app\AndroidManifest.xml", $mfText, $UTF8)

Write-Host "=== [1/6] aapt2 compile & link (minSdk 19, targetSdk 35) ===" -ForegroundColor Cyan
& "$BT\aapt2.exe" compile --dir "$Build\app\res" -o "$Build\res.zip"
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed" }

& "$BT\aapt2.exe" link -o "$Build\unsigned.apk" -I "$PLAT_B" `
    --manifest "$Build\app\AndroidManifest.xml" `
    "$Build\res.zip" `
    --java "$Build\gen" `
    -A "$Build\app\assets" `
    --min-sdk-version 19 --target-sdk-version 35 `
    --version-code $VersionCode --version-name $VersionName
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }

Write-Host "=== [2/6] javac ===" -ForegroundColor Cyan
$srcs = @()
$srcs += @(Get-ChildItem -Recurse -Path "$Build\gen" -Filter *.java | ForEach-Object { $_.FullName })
$srcs += @(Get-ChildItem -Recurse -Path "$Build\app\src" -Filter *.java | ForEach-Object { $_.FullName })
$srcListFile = "$Build\sources.txt"
[IO.File]::WriteAllLines($srcListFile, $srcs, $UTF8)
& "$JDK\bin\javac.exe" -encoding UTF-8 -source 8 -target 8 -nowarn -Xlint:-options `
    -bootclasspath "$PLAT_B" -classpath "$PLAT_B" -d "$Build\classes" "@$srcListFile"
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

Write-Host "=== [3/6] d8 (min-api 19) ===" -ForegroundColor Cyan
$cls = @(Get-ChildItem -Recurse -Path "$Build\classes" -Filter *.class | ForEach-Object { $_.FullName })
& "$BT\d8.bat" --release --min-api 19 --lib "$PLAT_B" --output "$Build\dex" @cls
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }
if (-not (Test-Path "$Build\dex\classes.dex")) { throw "classes.dex missing" }

Write-Host "=== [4/6] Normalize zip entries & add classes.dex ===" -ForegroundColor Cyan
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { throw "python not found" }
& $py "$Root\tools\postprocess_apk.py" "$Build\unsigned.apk" "$Build\dex\classes.dex"
if ($LASTEXITCODE -ne 0) { throw "postprocess_apk failed" }

Write-Host "=== [5/6] zipalign & apksigner (v1 + v2) ===" -ForegroundColor Cyan
& "$BT\zipalign.exe" -f -p 4 "$Build\unsigned.apk" "$Build\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }
$Aligned = "$Build\aligned.apk"

$OutDir = Join-Path $Root 'outputs'
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
$OutApk = Join-Path $OutDir ("DandelionFlipClock-v{0}-android4.4plus.apk" -f $VersionName)
if (Test-Path $OutApk) { Remove-Item -LiteralPath $OutApk -Force }

& "$BT\apksigner.bat" sign --ks "$KS_B" `
    --ks-pass "pass:$($props['storePassword'])" --key-pass "pass:$($props['keyPassword'])" `
    --v1-signing-enabled true --v2-signing-enabled true `
    --out "$Build\release-signed.apk" "$Aligned"
if ($LASTEXITCODE -ne 0) { throw "apksigner sign failed" }
Copy-Item -LiteralPath "$Build\release-signed.apk" -Destination $OutApk -Force

Write-Host "=== [6/6] Verify signature & SHA-256 ===" -ForegroundColor Cyan
& "$BT\apksigner.bat" verify --print-certs "$Build\release-signed.apk"
if ($LASTEXITCODE -ne 0) { throw "apksigner verify failed" }

$sha = (Get-FileHash -Algorithm SHA256 $OutApk).Hash.ToLowerInvariant()
$line = "$sha  " + (Split-Path -Leaf $OutApk)
Set-Content -Path "$OutDir\SHA256SUMS.txt" -Value $line -Encoding ASCII

Write-Host ""
Write-Host "BUILD OK: $OutApk" -ForegroundColor Green
Write-Host "SHA-256: $sha" -ForegroundColor Green
