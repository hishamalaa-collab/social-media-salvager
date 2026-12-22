# Social Media Salvager: installer for Windows 11
# Shows every part and its size first, and downloads nothing until you say yes.
# No administrator rights needed. Everything goes into one folder: %LOCALAPPDATA%\SocialMediaSalvager
#
#   powershell -ExecutionPolicy Bypass -File install.ps1
#
# -Model <folder>  use a faster-whisper "small" model you already have
# -Fresh           do not reuse tools found on this computer; fetch SMS's own copies
# -Plan            show what would be downloaded and the space it takes, then stop; changes nothing
# -Yes             take every default without asking (for tests, or after a yes given to an AI assistant)
# -NoSetup         install only; the assistant asks the setup questions afterwards and starts SMS itself

param([string]$Model = "", [switch]$Fresh, [switch]$Yes, [switch]$Plan, [switch]$NoSetup)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$App   = if ($env:SMS_HOME) { $env:SMS_HOME } else { Join-Path $env:LOCALAPPDATA "SocialMediaSalvager" }
$Tools = Join-Path $App "tools"
$Temp  = Join-Path $App "downloads"
$Src   = $PSScriptRoot
$Repo  = "https://github.com/hishamalaa-collab/social-media-salvager"

function Stop-Install([string]$Message) {
    Write-Host ""
    Write-Host "The installation stopped: $Message" -ForegroundColor Red
    Write-Host "Nothing outside $App was changed. You can run the installer again; finished parts are kept."
    exit 1
}

if (-not [Environment]::Is64BitOperatingSystem -or $env:PROCESSOR_ARCHITECTURE -eq "ARM64") {
    Stop-Install "this version needs 64-bit Windows on an Intel or AMD processor."
}

# ---------------------------------------------------------------- what is already here

function Find-File([string[]]$Paths) {
    foreach ($p in $Paths) { if ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) { return $p } }
    return $null
}
function Find-Command([string]$Name) {
    $c = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    return $null
}
function Invoke-Quiet([string]$Exe, [string[]]$Arguments) {
    # Returns what the program printed, or $null when it failed
    $old = $ErrorActionPreference; $ErrorActionPreference = "SilentlyContinue"
    try { $out = & $Exe @Arguments 2>$null; if ($LASTEXITCODE -eq 0) { return ($out -join "`n") } } catch { } finally { $ErrorActionPreference = $old }
    return $null
}
function Find-Python {
    $candidates = @()
    $py = Find-Command "py.exe"
    if ($py) { $candidates += (Invoke-Quiet $py @("-3.12", "-c", "import sys; print(sys.executable)")) }
    $candidates += (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"), "C:\Program Files\Python312\python.exe"
    foreach ($c in $candidates) {
        if ($c -and (Test-Path -LiteralPath $c)) {
            $ok = Invoke-Quiet $c @("-c", "import sys, struct, venv; print(sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8)")
            if ($ok -eq "True") { return $c }
        }
    }
    return $null
}
function Test-Model([string]$Folder) {
    if (-not $Folder) { return $false }
    foreach ($f in "config.json", "model.bin", "tokenizer.json") {
        if (-not (Test-Path -LiteralPath (Join-Path $Folder $f) -PathType Leaf)) { return $false }
    }
    return $true
}
function Find-Model {
    if ($Model) {
        if (Test-Model $Model) { return (Resolve-Path -LiteralPath $Model).Path }
        Stop-Install "no speech model in $Model. The folder must hold model.bin, config.json and tokenizer.json."
    }
    if ($Fresh) { return $null }
    $hub = if ($env:HF_HUB_CACHE) { $env:HF_HUB_CACHE } elseif ($env:HF_HOME) { Join-Path $env:HF_HOME "hub" } else { Join-Path $env:USERPROFILE ".cache\huggingface\hub" }
    $snaps = Join-Path $hub "models--Systran--faster-whisper-small\snapshots"
    if (Test-Path -LiteralPath $snaps) {
        foreach ($d in Get-ChildItem -LiteralPath $snaps -Directory) { if (Test-Model $d.FullName) { return $d.FullName } }
    }
    return $null
}

Write-Host ""
Write-Host "Social Media Salvager" -ForegroundColor White
Write-Host "Capture a saved post, then decide what it is worth."
Write-Host ""
Write-Host "Looking at what this computer already has ..."

$found = @{}
if (-not $Fresh) {
    $found.python    = Find-Python
    $found.ffmpeg    = Find-Command "ffmpeg.exe"
    $found.tesseract = Find-File @((Find-Command "tesseract.exe"), "C:\Program Files\Tesseract-OCR\tesseract.exe", (Join-Path $env:LOCALAPPDATA "Programs\Tesseract-OCR\tesseract.exe"))
    $node            = Find-File @((Find-Command "node.exe"), "C:\Program Files\nodejs\node.exe")
    if ($node) {
        $v = Invoke-Quiet $node @("--version")
        if ($v -match "^v(\d+)\." -and [int]$Matches[1] -ge 22) { $found.node = $node }
    }
}
$found.model  = Find-Model
$found.chrome = Find-File @((Find-Command "chrome.exe"), "C:\Program Files\Google\Chrome\Application\chrome.exe",
    "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe"),
    "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "C:\Program Files\Microsoft\Edge\Application\msedge.exe")

# ---------------------------------------------------------------- the parts, in MB (millions of bytes), measured on a clean Windows 11

$UvUrl   = "https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-pc-windows-msvc.zip"
$UvHash  = "4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"
$NodeUrl = "https://nodejs.org/dist/v26.15.1/node-v26.15.1-win-x64.zip"
$NodeHash = "d2547f11d5f9b9d227c73ae32ce7c47ea9acfdf1fe77421268909c5e0c37de1e"
$TessUrl = "https://github.com/UB-Mannheim/tesseract/releases/download/v5.4.0.20240606/tesseract-ocr-w64-setup-5.4.0.20240606.exe"
$TessHash = "c885fff6998e0608ba4bb8ab51436e1c6775c2bafc2559a19b423e18678b60c9"
$ZipUrl  = "https://github.com/ip7z/7zip/releases/download/26.06/7z2606-x64.msi"
$ZipHash = "6dc822569e777d9a3ecd5ffcbc22b55600af87e6c5d9810a64e8566cf5a4af9f"
$DataUrl = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0"
$DataHash = @{ ara = "e3206d3dc87fd50c24a0fb9f01838615911d25168f4e64415244b67d2bb3e729"; eng = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2" }
$ModelUrl = "https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120"
$ModelHash = @{
    "model.bin"      = "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"
    "config.json"    = "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828"
    "tokenizer.json" = "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab"
    "vocabulary.txt" = "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913"
}

$parts = @(
    @{ key = "setup";     name = "Setup helper (uv)";                   down = 16;  disk = 33 }
    @{ key = "python";    name = "Python 3.12";                         down = 22;  disk = 65 }
    @{ key = "packages";  name = "Capture and speech packages";         down = 139; disk = 405 }
    @{ key = "ffmpeg";    name = "ffmpeg (joins picture and sound)";    down = 0;   disk = 0 }
    @{ key = "model";     name = "Speech model (Whisper small)";        down = 486; disk = 486 }
    @{ key = "tesseract"; name = "Tesseract (text on screen)";          down = 52;  disk = 171 }
    @{ key = "tessdata";  name = "Arabic and English text data";        down = 6;   disk = 6 }
    @{ key = "node";      name = "Node (runs the page reader)";         down = 42;  disk = 114 }
    @{ key = "defuddle";  name = "Defuddle (reads web pages)";          down = 3;   disk = 12 }
    @{ key = "chrome";    name = "Chrome or Edge (a few pages need it)"; down = 0;  disk = 0 }
)
$done = @{
    setup     = (Test-Path (Join-Path $Tools "uv.exe"))
    python    = (Test-Path (Join-Path $App "python"))
    packages  = (Test-Path (Join-Path $App "venv\Scripts\social-media-salvager.exe"))
    tesseract = (Test-Path (Join-Path $Tools "tesseract\tesseract.exe"))
    tessdata  = (Test-Path (Join-Path $Tools "tessdata\eng.traineddata"))
    node      = (Test-Path (Join-Path $Tools "node\node.exe"))
    defuddle  = (Test-Path (Join-Path $Tools "defuddle\node_modules\defuddle\dist\cli.js"))
    model     = (Test-Model (Join-Path $App "models\small"))
}

Write-Host ""
$row = "  {0,-38} {1,10} {2,10}   {3}"
Write-Host ($row -f "Part", "Download", "On disk", "")
Write-Host ("  " + ("-" * 78))
$down = 0; $disk = 0
foreach ($p in $parts) {
    $k = $p.key
    if ($found[$k]) { Write-Host ($row -f $p.name, "-", "-", "found, skipping") -ForegroundColor DarkGray; continue }
    if ($done[$k])  { Write-Host ($row -f $p.name, "-", "-", "already installed by SMS") -ForegroundColor DarkGray; continue }
    if ($k -eq "chrome") { Write-Host ($row -f $p.name, "-", "-", "not found; those pages will be marked failed"); continue }
    if ($k -eq "ffmpeg") { Write-Host ($row -f $p.name, "-", "-", "comes with the packages"); continue }
    $down += $p.down; $disk += $p.disk
    Write-Host ($row -f $p.name, "$($p.down) MB", "$($p.disk) MB", "")
}
Write-Host ("  " + ("-" * 78))
Write-Host ($row -f "Total", "$down MB", "$disk MB", "") -ForegroundColor White
Write-Host ""
Write-Host "  It all goes into $App"
Write-Host "  It also adds one folder to your user PATH, so the command works in a new terminal."
Write-Host "  To remove everything later: social-media-salvager --uninstall"

$drive = (Get-Item -LiteralPath $env:LOCALAPPDATA).PSDrive
$need = $disk + 600   # room for the downloads while they unpack
if ($drive.Free -and ($drive.Free / 1MB) -lt $need) {
    Stop-Install ("drive {0}: has {1:N0} MB free and this needs about {2:N0} MB while installing." -f $drive.Name, ($drive.Free / 1MB), $need)
}
Write-Host ""
if ($Plan) { Write-Host "That is the plan. Nothing was downloaded or changed."; exit 0 }
if (-not $found.model -and -not $done.model -and -not $Yes) {
    Write-Host "  Already have the faster-whisper small model somewhere else? Answer no, then run:"
    Write-Host "    powershell -ExecutionPolicy Bypass -File install.ps1 -Model <its folder>"
    Write-Host ""
}
if (-not $Yes) {
    $answer = Read-Host "Download and install? (yes / no)"
    if ($answer -notmatch "^\s*y(es)?\s*$") { Write-Host "Nothing was downloaded or changed."; exit 0 }
}

# ---------------------------------------------------------------- doing it

$clock = [Diagnostics.Stopwatch]::StartNew()

function Get-Part([string]$Url, [string]$Dest, [string]$Hash) {
    for ($try = 1; $try -le 3; $try++) {
        try {
            if (-not (Test-Path -LiteralPath $Dest)) {
                $part = "$Dest.part"
                $curl = Join-Path $env:SystemRoot "System32\curl.exe"
                if (Test-Path $curl) {
                    & $curl --fail --location --silent --show-error --proto "=https" --proto-redir "=https" --retry 3 --output $part $Url
                    if ($LASTEXITCODE) { throw "download error $LASTEXITCODE" }
                } else { Invoke-WebRequest -Uri $Url -OutFile $part -UseBasicParsing }
                Move-Item -LiteralPath $part -Destination $Dest -Force
            }
            $got = (Get-FileHash -LiteralPath $Dest -Algorithm SHA256).Hash.ToLower()
            if ($got -eq $Hash) { return }
            Remove-Item -LiteralPath $Dest -Force
            throw "the file is not the one expected (checksum)"
        } catch {
            if ($try -eq 3) { Stop-Install "could not download $Url ($($_.Exception.Message))" }
            Start-Sleep -Seconds 3
        }
    }
}
function Invoke-Step([string]$What, [string]$Exe, [string[]]$Arguments) {
    # Windows PowerShell turns a program's notes into errors when they are redirected; let them print instead
    & $Exe @Arguments | Out-Host
    if ($LASTEXITCODE) { Stop-Install "$What did not finish (code $LASTEXITCODE)" }
}

New-Item -ItemType Directory -Force $App, $Tools, $Temp | Out-Null
Set-Content -LiteralPath (Join-Path $App "installed-by-sms") -Value "The uninstaller removes this folder." -Encoding ascii

if (-not $Src -or -not (Test-Path (Join-Path $Src "pyproject.toml"))) {
    Write-Host "Getting Social Media Salvager ..."
    $zip = Join-Path $Temp "sms.zip"
    try { Invoke-WebRequest -Uri "$Repo/archive/refs/heads/main.zip" -OutFile $zip -UseBasicParsing } catch { Stop-Install "could not download $Repo" }
    Expand-Archive -LiteralPath $zip -DestinationPath $Temp -Force
    $Src = Join-Path $Temp "social-media-salvager-main"
}

# Stop a running copy, or its files cannot be replaced
$Cli = Join-Path $App "venv\Scripts\social-media-salvager.exe"
if (Test-Path -LiteralPath $Cli) { $null = Invoke-Quiet $Cli @("--stop") }

$uv = Join-Path $Tools "uv.exe"
if (-not $done.setup) {
    Write-Host "Setup helper ..."
    Get-Part $UvUrl (Join-Path $Temp "uv.zip") $UvHash
    Expand-Archive -LiteralPath (Join-Path $Temp "uv.zip") -DestinationPath (Join-Path $Temp "uv") -Force
    Copy-Item -LiteralPath (Join-Path $Temp "uv\uv.exe") -Destination $uv -Force
}
$env:UV_PYTHON_INSTALL_DIR = Join-Path $App "python"
$env:UV_CACHE_DIR = Join-Path $Temp "uv-cache"
$env:UV_NO_CONFIG = "1"
$env:UV_LINK_MODE = "copy"

$venv = Join-Path $App "venv"
$vpy = Join-Path $venv "Scripts\python.exe"
Write-Host "Python ..."
$pyArg = "3.12"
if ($found.python) { $pyArg = $found.python }
else { Invoke-Step "Python" $uv @("python", "install", "3.12", "--no-bin", "--no-registry", "--quiet") }
if (-not ((Test-Path -LiteralPath $vpy) -and (Invoke-Quiet $vpy @("-c", "print(1)")))) {
    $a = @("venv", "--clear", "--quiet", "--python", $pyArg, $venv)
    if (-not $found.python) { $a += "--managed-python" }
    Invoke-Step "Python" $uv $a
}

Write-Host "Packages ..."
Invoke-Step "The packages" $uv @("pip", "install", "--quiet", "--python", $vpy, "--require-hashes", "--only-binary", ":all:", "-r", (Join-Path $Src "requirements.lock"))
Invoke-Step "Social Media Salvager" $uv @("pip", "install", "--quiet", "--python", $vpy, "--no-deps", "--reinstall-package", "social-media-salvager", $Src)

if (-not $found.tesseract -and -not $done.tesseract) {
    Write-Host "Tesseract ..."
    $exe = Join-Path $Temp "tesseract-setup.exe"
    Get-Part $TessUrl $exe $TessHash
    # Unpacked, never run: its own setup ignores the folder it is given and registers itself with Windows.
    # 7-Zip opens the setup file, and is itself only unpacked, into the downloads folder that is removed at the end.
    $msi = Join-Path $Temp "7zip.msi"; $z = Join-Path $Temp "7zip"; $dir = Join-Path $Tools "tesseract"
    Get-Part $ZipUrl $msi $ZipHash
    $proc = Start-Process -FilePath "$env:SystemRoot\System32\msiexec.exe" -ArgumentList "/a `"$msi`" /qn TARGETDIR=`"$z`"" -Wait -PassThru
    $7z = Join-Path $z "Files\7-Zip\7z.exe"
    if (-not (Test-Path -LiteralPath $7z)) { Stop-Install "7-Zip did not unpack (code $($proc.ExitCode))" }
    $null = Invoke-Quiet $7z @("x", "-y", "-o$dir", $exe, "-x!`$PLUGINSDIR", "-x!tessdata\*.traineddata",
        "-x!*training.exe", "-x!lstmeval.exe", "-x!text2image.exe", "-x!set_unicharset*.exe", "-x!unicharset*.exe", "-x!shapeclustering.exe", "-x!classifier_tester.exe", "-x!combine_*.exe")
    if (-not (Invoke-Quiet (Join-Path $dir "tesseract.exe") @("--version"))) { Stop-Install "Tesseract did not unpack" }
}
if (-not $done.tessdata) {
    $td = Join-Path $Tools "tessdata"
    New-Item -ItemType Directory -Force $td | Out-Null
    foreach ($l in "ara", "eng") { Get-Part "$DataUrl/$l.traineddata" (Join-Path $td "$l.traineddata") $DataHash[$l] }
}

$nodeExe = $found.node
if (-not $nodeExe) {
    $nodeExe = Join-Path $Tools "node\node.exe"
    if (-not $done.node) {
        Write-Host "Node ..."
        Get-Part $NodeUrl (Join-Path $Temp "node.zip") $NodeHash
        Expand-Archive -LiteralPath (Join-Path $Temp "node.zip") -DestinationPath $Temp -Force
        $nd = Join-Path $Tools "node"
        if (Test-Path -LiteralPath $nd) { Remove-Item -LiteralPath $nd -Recurse -Force }
        Move-Item -LiteralPath (Join-Path $Temp "node-v26.15.1-win-x64") -Destination $nd
    }
}
if (-not $done.defuddle) {
    Write-Host "Page reader ..."
    $dd = Join-Path $Tools "defuddle"
    New-Item -ItemType Directory -Force $dd | Out-Null
    Copy-Item -LiteralPath (Join-Path $Src "page-reader\package.json"), (Join-Path $Src "page-reader\package-lock.json") -Destination $dd -Force
    $npm = Join-Path (Split-Path $nodeExe) "node_modules\npm\bin\npm-cli.js"
    if (-not (Test-Path -LiteralPath $npm)) { Stop-Install "npm was not found beside $nodeExe. Run the installer again with -Fresh." }
    Push-Location $dd
    try { Invoke-Step "The page reader" $nodeExe @($npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--no-update-notifier", "--loglevel=error", "--cache", (Join-Path $Temp "npm-cache")) } finally { Pop-Location }
}

if (-not $found.model -and -not $done.model) {
    Write-Host "Speech model (the big one; a few minutes on a normal connection) ..."
    $md = Join-Path $App "models\small"
    New-Item -ItemType Directory -Force $md | Out-Null
    foreach ($f in "config.json", "tokenizer.json", "vocabulary.txt", "model.bin") { Get-Part "$ModelUrl/$f" (Join-Path $md $f) $ModelHash[$f] }
}

# ---------------------------------------------------------------- the command

$bin = Join-Path $App "bin"
New-Item -ItemType Directory -Force $bin | Out-Null
Copy-Item -LiteralPath $Cli -Destination (Join-Path $bin "social-media-salvager.exe") -Force
$short = Get-Command "sms" -ErrorAction SilentlyContinue | Select-Object -First 1
$sms = "social-media-salvager"
if (-not $short -or $short.Source -like "$bin\*") { Copy-Item -LiteralPath $Cli -Destination (Join-Path $bin "sms.exe") -Force; $sms = "sms" }

$key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("Environment", $true)
$path = [string]$key.GetValue("Path", "", "DoNotExpandEnvironmentNames")
if (($path -split ";") -notcontains $bin) {
    $key.SetValue("Path", ($path.TrimEnd(";") + ";" + $bin).TrimStart(";"), "ExpandString")
    # tell Windows the PATH changed, so a new terminal sees it without signing out
    [Environment]::SetEnvironmentVariable("SMS_PATH_REFRESH", "1", "User")
    [Environment]::SetEnvironmentVariable("SMS_PATH_REFRESH", $null, "User")
}
$key.Close()
$env:Path = "$env:Path;$bin"

# Remember a model the person pointed to
if ($Model) { $null = Invoke-Quiet $vpy @("-c", "import sys; from salvager import config as c; x = c.load(); x.data['speech']['model_dir'] = sys.argv[1]; c.save(x)", $found.model) }

Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue
$size = (Get-ChildItem -LiteralPath $App -Recurse -File -Force | Measure-Object Length -Sum).Sum / 1e6
Write-Host ""
Write-Host ("Installed in {0:N0} min {1:N0} s. Space used: {2:N0} MB." -f [math]::Floor($clock.Elapsed.TotalMinutes), $clock.Elapsed.Seconds, $size)

$full = Join-Path $bin "social-media-salvager.exe"
if ($NoSetup) {
    Write-Host ""
    Write-Host "Installed. The setup questions come next. Until a new terminal is open, the command is:"
    Write-Host "  & `"$full`""
    exit 0
}
if ($Yes) { & $Cli --setup --defaults } else { & $Cli --setup }
if ($LASTEXITCODE) { Stop-Install "the setup questions did not finish. Run: social-media-salvager --setup" }

# Start SMS and open its page, so a post shared from the phone is picked up from now on
Write-Host ""
& $Cli
if ($LASTEXITCODE) { Write-Host "SMS did not start. Run: social-media-salvager --diagnose" -ForegroundColor Yellow }
Write-Host ""
Write-Host "In a new terminal, type: $sms"
Write-Host "In this one, until you open a new one: & `"$full`""
