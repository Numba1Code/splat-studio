@echo off
rem Splat Studio : lancement (Windows)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Installation absente : lance d'abord install.bat
  pause & exit /b 1
)
call ".venv\Scripts\activate.bat"
rem Compilateur MSVC (seulement utile si gsplat doit se compiler a la volee)
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -property installationPath 2^>nul`) do (
  if exist "%%i\VC\Auxiliary\Build\vcvars64.bat" call "%%i\VC\Auxiliary\Build\vcvars64.bat" >nul
)
set MAX_JOBS=4
set NVCC_APPEND_FLAGS=-allow-unsupported-compiler
for /f "usebackq delims=" %%c in (`nvidia-smi --query-gpu=compute_cap --format=csv^,noheader`) do if not defined TORCH_CUDA_ARCH_LIST set "TORCH_CUDA_ARCH_LIST=%%c"
set PYTHONUTF8=1
set SPLAT_OPEN=1
python server.py
