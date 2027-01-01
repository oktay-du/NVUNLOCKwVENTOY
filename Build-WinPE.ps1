param([string]$OutputRoot=(Join-Path $PSScriptRoot "Private\R5"))
# WinPE Rescue.iso Loading/Build. ADK 10.1.26100.9457 (26H2) by Microsoft,
# Only DeploymentTools + WinPE addon, silent. window remains open until enter.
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
$admin=([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if(-not $admin){$p=Start-Process $script:PwshExe -Verb RunAs -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`"" -Wait -PassThru;exit $p.ExitCode}
try{
 $out=$OutputRoot;New-Item -ItemType Directory -Force $out|Out-Null
 $img=Join-Path $out 'Rescue.iso'
 if (!(Test-Path -LiteralPath (Join-Path $out 'Originals.json'))) {
   '[]' | Set-Content -LiteralPath (Join-Path $out 'Originals.json') -Encoding ascii
 }
 $kit=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Windows Kits\10\Assessment and Deployment Kit'
 $src="$kit\Windows Preinstallation Environment\amd64";$tools="$kit\Deployment Tools\amd64\Oscdimg";$dism="$kit\Deployment Tools\amd64\DISM\dism.exe"
 if(-not (Test-Path "$src\en-us\winpe.wim") -or -not (Test-Path $dism)){
   $dl='C:\AI\NVUNLOCKwVENTOY\ADK';New-Item -ItemType Directory -Force $dl|Out-Null
   # Microsoft official links (learn.microsoft.com ADK 10.1.26100.9457)
   foreach($pair in @(@('adksetup.exe','https://go.microsoft.com/fwlink/?linkid=2289980','/quiet /norestart /features OptionId.DeploymentTools'),@('adkwinpesetup.exe','https://go.microsoft.com/fwlink/?linkid=2289981','/quiet /norestart /features OptionId.WindowsPreinstallationEnvironment'))){
     $exe=Join-Path $dl $pair[0]
     if(-not (Test-Path $exe)){Write-Host "Loading $($pair[0]) by Microsoft...";Invoke-WebRequest $pair[1] -OutFile $exe}
     $sig=Get-AuthenticodeSignature $exe;if($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Microsoft'){throw "$($pair[0]) Signature ineffective"}
     Write-Host "Installers $($pair[0]) silent (only requirede features, can take minutes)..."
     $p=Start-Process $exe -ArgumentList $pair[2] -Wait -PassThru
     if($p.ExitCode -notin 0,3010){throw "$($pair[0]) Exit $($p.ExitCode)"}
   }
 }
 if(-not (Test-Path "$src\en-us\winpe.wim")){throw 'WinPE addon not found after ADK installation.'}
 if((Get-AuthenticodeSignature "$src\Media\EFI\Boot\bootx64.efi").Status -ne 'Valid'){throw 'WinPE boot signature not valid'}
 $stage=Join-Path $out ('PE-'+[guid]::NewGuid().ToString('N'));$mount=Join-Path $stage 'mount';$mounted=$false
 try{
  Copy-Item -LiteralPath "$src\Media" -Destination $stage -Recurse
  New-Item -ItemType Directory -Force "$stage\sources",$mount|Out-Null
  Copy-Item -LiteralPath "$src\en-us\winpe.wim" -Destination "$stage\sources\boot.wim"
  $wim="$stage\sources\boot.wim";(Get-Item $wim).IsReadOnly=$false
  & $dism /Mount-Image "/ImageFile:$wim" /Index:1 "/MountDir:$mount";if($LASTEXITCODE){throw "DISM mount $LASTEXITCODE"};$mounted=$true
  foreach($name in 'WMI','NetFx','Scripting','PowerShell','DismCmdlets'){foreach($part in "WinPE-$name.cab","en-us\WinPE-$($name)_en-us.cab"){
    & $dism "/Image:$mount" /Add-Package "/PackagePath:$src\WinPE_OCs\$part";if($LASTEXITCODE){throw "DISM $part $LASTEXITCODE"}}}
  $sys="$mount\Windows\System32"
  Copy-Item -LiteralPath (Join-Path $out 'Originals.json') -Destination "$sys\Originals.json"
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Rescue-Menu.ps1') -Destination "$sys\Rescue-Menu.ps1"
  . (Join-Path $PSScriptRoot 'Rescue-Menu.ps1') -LibraryOnly
  try {New-RescueVoicePack (Join-Path $sys 'RescueVoice')}
  catch {Write-Warning "Rescue speech unavailable. Visual menu only. $_"}
  @('wpeinit','powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File X:\Windows\System32\Rescue-Menu.ps1')|Set-Content "$sys\startnet.cmd" -Encoding ascii
  & $dism /Unmount-Image "/MountDir:$mount" /Commit;if($LASTEXITCODE){throw "DISM unmount $LASTEXITCODE"};$mounted=$false
  Remove-Item -LiteralPath $mount -Recurse -Force
  $tmp="$img.tmp";Remove-Item $tmp -Force -ErrorAction SilentlyContinue
  & "$tools\oscdimg.exe" -m -o -u2 -udfver102 -lRESCUE "-bootdata:2#p0,e,b$tools\etfsboot.com#pEF,e,b$tools\efisys_noprompt.bin" $stage $tmp
  if($LASTEXITCODE -or -not (Test-Path $tmp)){throw 'WinPE ISO build failed'}
  Move-Item $tmp $img -Force
  (Get-FileHash $img).Hash.ToLower()|Set-Content -Encoding ascii "$img.sha256"
  Write-Host "WinPE built: $img ($([math]::Round((Get-Item $img).Length/1MB)) MiB)"
 }finally{
  if($mounted){& $dism /Unmount-Image "/MountDir:$mount" /Discard}
  if(Test-Path $stage){Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue}
 }
}catch{Write-Host "ERROR: $_" -ForegroundColor Red;exit 1}
exit 0
