# Building Final EXE: NVUNLOCKwVENTOY.exe (GUI, Admin) + nvunlock-cli.exe
# PyInstaller in an isolated virtual environment: Python packages/Versions
# are not changed (No pip install in your Python).
param([switch]$Nuitka,[switch]$NoPause,[string]$BuildVenv,[switch]$IncludeLocalImages)
# Prefer PowerShell 7: Restart at 5.1 in pwsh, if any.
# If pwsh is unavailable, warn and use Windows PowerShell 5.1.
# Continue to run instead of stopping (Scripts remain 5.1 compatible).
$script:PwshExe=(Get-Command pwsh -ErrorAction SilentlyContinue).Source
if(-not $script:PwshExe -and (Test-Path 'C:\Program Files\PowerShell\7\pwsh.exe')){$script:PwshExe='C:\Program Files\PowerShell\7\pwsh.exe'}
if(-not $script:PwshExe){$script:PwshExe=(Get-Process -Id $PID).Path}
if($PSVersionTable.PSVersion.Major -lt 7){
  if($script:PwshExe -like '*pwsh*'){
    $a=@('-NoProfile','-ExecutionPolicy','Bypass','-File',$PSCommandPath)
    foreach($k in $PSBoundParameters.Keys){$v=$PSBoundParameters[$k];if($v -is [switch]){if($v){$a+="-$k"}}elseif($v -is [array]){$a+="-$k";$a+=($v -join ',')}else{$a+="-$k";$a+=[string]$v}}
    $a+=$args; & $script:PwshExe @a; exit $LASTEXITCODE
  }
  Write-Host 'WARNING: PowerShell 7 (pwsh) not found, falling back to Windows PowerShell 5.1. See Fix-PowerShell7.ps1.' -ForegroundColor Yellow
}
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHON_JIT='1'; $env:PYTHONUTF8='1'
python -c "import pathlib; [compile(p.read_text(encoding='utf-8'),str(p),'exec') for p in sorted(pathlib.Path('src').glob('*.py'))]; print('Syntax OK')"
if($LASTEXITCODE -ne 0){throw 'Syntax error, build cancelled'}
$venv=if ($BuildVenv) { $BuildVenv } else { Join-Path $root 'build-venv' }
$vpy=Join-Path $venv 'Scripts\python.exe'
if(-not (Test-Path $vpy)){ python -m venv $venv }
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
python -c "import importlib.util,sys;sys.exit(int(importlib.util.find_spec('pytest') is None))"
$testPy='python'
if ($LASTEXITCODE -ne 0) {
  $testPy=$vpy
  & $vpy -m pip install pytest
  if ($LASTEXITCODE -ne 0) {throw 'pytest install failed'}
}
# Website asset checks run after packaging, once the installer digest is known.
& $testPy -m pytest -o addopts= -q --ignore=tests/test_website.py
if($LASTEXITCODE -ne 0){throw 'Tests red, build canceled'}
& $testPy Studio.py --smoke
if ($LASTEXITCODE -ne 0) {throw 'Studio smoke test failed'}
Set-Location $PSScriptRoot
if($Nuitka){
  & $vpy -m pip install nuitka
  if ($LASTEXITCODE -ne 0) {throw 'Nuitka installation failed'}
  & $vpy -m nuitka --onefile --output-dir=../dist --include-data-files=*.ps1=./ --include-data-files=../maintenance/maintain.py=maintenance/maintain.py --include-data-files=front_layout.py=front_layout.py --include-data-files=front_image.py=front_image.py --include-data-dir=locales=locales --include-data-dir=Matrix=Matrix --include-data-dir=LaptopPerformancePlus=LaptopPerformancePlus --enable-plugin=tk-inter --windows-uac-admin --output-filename=NVUNLOCKwVENTOY.exe --include-data-files=catalog.json=catalog.json --include-data-files=mod_library.json=mod_library.json --include-data-files=models.json=models.json --include-data-files=bundles.json=bundles.json --include-data-files=boards.json=boards.json Studio.py
  if ($LASTEXITCODE -ne 0) {throw "Nuitka failed"}
} else {
  & $vpy -m PyInstaller --version
  if ($LASTEXITCODE -ne 0) {
    & $vpy -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) {throw 'PyInstaller installation failed'}
  }
  $data=@('--add-data','../maintenance/maintain.py;maintenance','--add-data','front_layout.py;.','--add-data','front_image.py;.')
  foreach($f in 'catalog.json','mod_library.json','models.json','bundles.json','boards.json','Create-USB.ps1','Test-USB.ps1','UsbMedia.ps1','MediaMaintenance.ps1','LocalLayout.ps1','FrontImage.ps1','OnceVolume.ps1','Apply-RegistryMods.ps1','Fix-Check.ps1','Build-WinPE.ps1','Rescue-Menu.ps1','Fix-PowerShell7.ps1','Repair-USB.ps1','Start.ps1','Studio-Config.ps1'){ $data+="--add-data"; $data+="$f;." }
  $data+=@('--add-data','locales;locales','--add-data','../LICENSE;.','--add-data','../THIRD-PARTY.md;.','--add-data','Matrix;Matrix','--add-data','LaptopPerformancePlus;LaptopPerformancePlus')
  & $vpy -m PyInstaller --distpath ../dist --workpath ../build --noconfirm --clean --onefile --windowed --uac-admin --name NVUNLOCKwVENTOY --version-file version-info.txt @data Studio.py
  if($LASTEXITCODE -ne 0){throw 'PyInstaller GUI failed'}
  & $vpy -m PyInstaller --distpath ../dist --workpath ../build --noconfirm --clean --onefile --console --name nvunlock-cli --version-file version-info.txt @data cli.py
  if($LASTEXITCODE -ne 0){throw 'PyInstaller CLI failed'}
}
Set-Location $root
Copy-Item -LiteralPath "$PSScriptRoot\gpu_bench.py" -Destination "$root\dist\gpu_bench.py"
$cli=Join-Path $root 'dist\nvunlock-cli.exe'
if (!$Nuitka) {
  foreach ($device in '1E90','28A0') {
    & $cli gpu-config --dev $device
    if ($LASTEXITCODE -ne 0) { throw "CLI failed for $device" }
  }
}
Remove-Item (Join-Path $root 'dist\SHA256SUMS.txt') -ErrorAction SilentlyContinue
$pybase = & $vpy -c "import sys;print(sys.base_prefix)"
Copy-Item -LiteralPath (Join-Path $pybase 'LICENSE.txt') -Destination (Join-Path $root 'dist\PYTHON-LICENSE.txt')
Copy-Item -LiteralPath (Join-Path $root 'LICENSE') -Destination (Join-Path $root 'dist\LICENSE')
$outputs = @('NVUNLOCKwVENTOY.exe','gpu_bench.py','LICENSE','PYTHON-LICENSE.txt')
if (!$Nuitka) {
  Copy-Item -LiteralPath (Join-Path $root 'nvunlock.ps1') -Destination (Join-Path $root 'dist\nvunlock.ps1')
  $outputs += 'nvunlock.ps1'
}
if (!$Nuitka) { $outputs += 'nvunlock-cli.exe' }
if ($IncludeLocalImages -and (Test-Path -LiteralPath "$root\build\Maintenance.zip")) {
  Copy-Item -LiteralPath "$root\build\Maintenance.zip" -Destination "$root\dist\Maintenance.zip"
  $outputs+='Maintenance.zip'
}
if ($IncludeLocalImages -and (Test-Path -LiteralPath "$root\build\VirtualBoot.zip")) {
  Copy-Item -LiteralPath "$root\build\VirtualBoot.zip" -Destination "$root\dist\VirtualBoot.zip"
  $outputs+='VirtualBoot.zip'
}
foreach($name in $outputs){
  $exe = Get-Item -LiteralPath (Join-Path $root "dist\$name")
  $h=(Get-FileHash $exe.FullName -Algorithm SHA256).Hash.ToLower()
  Write-Host "File: $($exe.FullName) $($exe.Length) Bytes SHA256 $h"
  "$h  $($exe.Name)" | Add-Content (Join-Path $root 'dist\SHA256SUMS.txt')
}
Write-Host "Built in dist: $($outputs -join ', ')"
if (!$NoPause) { Read-Host 'Press Enter to close'|Out-Null }
