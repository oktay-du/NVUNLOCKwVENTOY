$ErrorActionPreference='Stop'
. "$PSScriptRoot\Performance.ps1" -Action Status | Out-Null
$testKey='HKCU:\Software\LaptopPerfOptionsTest-'+[guid]::NewGuid().ToString('N')
try{
 $items=@(Get-Settings|Where-Object {$general.Contains($_.Flag)})
 if($items.Count -ne $general.Count){throw 'Missing option'}
 foreach($s in $items){
  $s.Key="$testKey\Values"
  $s.Backup="$testKey\Backup\$($s.Flag)"
  $s.System=$false;$s.Old=$null
  Save-Setting $s $false|Out-Null
  $s.Old=Get-Value $s.Key $s.Name
  if($s.Old -ne $s.Goal){throw $s.Flag}
  Save-Setting $s $false|Out-Null
  Save-Setting $s $true|Out-Null
  if($null -ne (Get-Value $s.Key $s.Name)){throw $s.Name}
 }
 "Successful: $($items.Count) Isolated options"
}finally{
 if($testKey -match '^HKCU:\\Software\\LaptopPerfOptionsTest-[0-9a-f]{32}$' -and (Test-Path $testKey)){Remove-Item -LiteralPath $testKey -Recurse -Force}
}
