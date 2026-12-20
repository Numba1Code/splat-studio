# Splat Studio : installation complète (Windows 10/11 + GPU NVIDIA)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # accélère fortement Invoke-WebRequest
$APP = $PSScriptRoot
function Say($m) { Write-Host "`n> $m" -ForegroundColor Magenta }
function Has($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function Refresh-Path { $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") }

if (-not (Has nvidia-smi)) { Write-Host "Pilote NVIDIA absent : installe-le depuis nvidia.com puis relance ce script."; exit 1 }
$CC = (nvidia-smi --query-gpu=compute_cap --format=csv,noheader | Select-Object -First 1).Trim()
$GPU = (nvidia-smi --query-gpu=name,memory.total --format=csv,noheader | Select-Object -First 1).Trim()
Write-Host "GPU : $GPU (compute $CC)"
if ([double]::Parse($CC, [Globalization.CultureInfo]::InvariantCulture) -ge 12.0) { Write-Host "Attention : GPU série RTX 50, CUDA 11.8 ne le supporte pas, il faudra cu128 (dis-le moi)." -ForegroundColor Yellow }

Say "Outils système (ffmpeg, Python 3.10)"
if (-not (Has ffmpeg) -or -not (Has ffprobe)) {
  if (Has winget) { winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements; Refresh-Path }
  else { Write-Host "Installe ffmpeg (winget install Gyan.FFmpeg) puis relance."; exit 1 }
}
$PY = $null
try { $v = & py -3.10 -c "import sys;print(sys.executable)" 2>$null; if ($LASTEXITCODE -eq 0) { $PY = $v.Trim() } } catch {}
if (-not $PY) {
  winget install -e --id Python.Python.3.10 --accept-source-agreements --accept-package-agreements
  Refresh-Path
  $PY = (& py -3.10 -c "import sys;print(sys.executable)").Trim()
}
Write-Host "Python : $PY"

# Vérifie qu'un fichier téléchargé est exactement la version officielle (empreinte SHA-256)
function Check-Hash($file, $sha) {
  if ((Get-FileHash $file -Algorithm SHA256).Hash -ne $sha.ToUpper()) {
    Remove-Item $file -Force
    Write-Host "Fichier téléchargé corrompu ou modifié : $file. Relance install.bat." -ForegroundColor Red; exit 1
  }
}

Say "COLMAP 3.11.1 (version CUDA, extraction et appariement sur GPU)"
$CM = Join-Path $APP "tools\colmap"
if (-not (Get-ChildItem $CM -Recurse -Filter colmap.exe -ErrorAction SilentlyContinue)) {
  New-Item -ItemType Directory -Force $CM | Out-Null
  $zip = Join-Path $env:TEMP "colmap-cuda.zip"
  Invoke-WebRequest "https://github.com/colmap/colmap/releases/download/3.11.1/colmap-x64-windows-cuda.zip" -OutFile $zip
  Check-Hash $zip "0a7789bb6d586d23649eecbcbdb650473eae3d19bf7359234911bc1722be3de1"
  Expand-Archive $zip -DestinationPath $CM -Force
  Remove-Item $zip
}

$VT = Join-Path $APP "tools\vocab_tree.bin"   # détection de boucles pour les longues vidéos
if (-not (Test-Path $VT)) {
  Invoke-WebRequest "https://github.com/colmap/colmap/releases/download/3.11.1/vocab_tree_flickr100K_words32K.bin" -OutFile "$VT.part"
  Check-Hash "$VT.part" "d37d8f19ee0a49705c4c0b06967a08cedfed5cf86519eada3271497256732bc2"
  Move-Item "$VT.part" $VT
}

Say "Environnement Python (.venv)"
$env:PIP_NO_CACHE_DIR = "1"   # pas de cache pip (économise plusieurs Go sur le disque C:)
$VENV = Join-Path $APP ".venv"
if (-not (Test-Path "$VENV\Scripts\python.exe")) { & $PY -m venv $VENV }
$P = "$VENV\Scripts\python.exe"
# Antivirus (Avast, Kaspersky…) qui inspectent le HTTPS : pip ne connaît pas leur certificat.
# On lui donne les certificats racines de Windows (la vérification SSL reste active).
$pem = Join-Path $APP "tools\winroots.pem"
New-Item -ItemType Directory -Force (Split-Path $pem) | Out-Null
$sb = New-Object Text.StringBuilder
Get-ChildItem Cert:\LocalMachine\Root, Cert:\CurrentUser\Root, Cert:\LocalMachine\CA | ForEach-Object {
  [void]$sb.AppendLine("-----BEGIN CERTIFICATE-----"); [void]$sb.AppendLine([Convert]::ToBase64String($_.RawData, 'InsertLineBreaks')); [void]$sb.AppendLine("-----END CERTIFICATE-----") }
[IO.File]::WriteAllText($pem, $sb.ToString())
$env:PIP_CERT = $pem; $env:SSL_CERT_FILE = $pem
& $P -m pip install --upgrade pip "setuptools<70" wheel
if ($LASTEXITCODE) { exit 1 }

Say "PyTorch 2.1.2 + CUDA 11.8"
& $P -m pip install torch==2.1.2 torchvision==0.16.2 --index-url https://download.pytorch.org/whl/cu118
if ($LASTEXITCODE) { exit 1 }

Say "Nerfstudio + serveur de l'appli"
& $P -m pip install -r (Join-Path $APP "requirements.txt")
if ($LASTEXITCODE) { exit 1 }

Say "gsplat 1.4.0 précompilé pour Windows (pas besoin de Visual Studio)"
& $P -m pip install --no-deps --force-reinstall gsplat==1.4.0 --index-url https://docs.gsplat.studio/whl/pt21cu118
if ($LASTEXITCODE) { exit 1 }
& $P -c "import torch, gsplat; from gsplat.cuda._backend import _C; assert torch.cuda.is_available(), 'CUDA indisponible'; assert _C is not None, 'gsplat non compile'; print('torch', torch.__version__, '| gsplat', gsplat.__version__, '| GPU OK')"
if ($LASTEXITCODE) { Write-Host "Vérification GPU échouée : copie le message ci-dessus dans une issue GitHub du projet." -ForegroundColor Red; exit 1 }

Say "Raccourcis (Bureau + menu Démarrer)"
$sh = New-Object -ComObject WScript.Shell
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
foreach ($dir in @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs"))) {
  $lnk = $sh.CreateShortcut((Join-Path $dir "Splat Studio.lnk"))
  $lnk.TargetPath = Join-Path $APP "run.bat"
  $lnk.WorkingDirectory = $APP
  $lnk.WindowStyle = 7            # console réduite
  $lnk.Description = "Vidéo vers Gaussian Splat"
  $ico = Join-Path $APP "tools\splat.ico"
  if (Test-Path $ico) { $lnk.IconLocation = "$ico,0" } elseif (Test-Path $edge) { $lnk.IconLocation = "$edge,0" }
  $lnk.Save()
}
Say "Terminé. Lance : $APP\run.bat (ou l'icône « Splat Studio » du Bureau)"
