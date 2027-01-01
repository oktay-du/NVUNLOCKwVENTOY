$ErrorActionPreference='Stop'
. "$PSScriptRoot\Extras.ps1" -Action Test
$root='HKCU:\Software\LaptopPerformanceTest-'+[guid]::NewGuid().ToString('N')
$base="$root\Extras";$policy="$root\Policy";$list="$policy\DenyDeviceIDs";$plugin="$root\Plugin";$ids=$known
try{
 Add-Block|Out-Null
 Add-Block|Out-Null
 if(@(Get-IDs $list).Count -ne $known.Count){throw 'Duplicate ID'}
 Undo-Block|Out-Null
 if(@(Get-IDs $list).Count -or $null -ne (Read-Reg $policy DenyDeviceIDs)){throw 'Undo'}
 Write-Reg $list '1' 'FOREIGN' String
 Write-Reg $list '3' $known[0] String
 Write-Reg $policy DenyDeviceIDs 1
 Write-Reg $policy DenyDeviceIDsRetroactive 1
 Add-Block|Out-Null
 Undo-Block|Out-Null
 if(@(Get-IDs $list).Count -ne 2 -or (Read-Reg $list '1') -ne 'FOREIGN' -or (Read-Reg $list '3') -ne $known[0] -or (Read-Reg $policy DenyDeviceIDsRetroactive) -ne 1){throw 'Fremdregel'}
 function Get-Service {param($Name) 'Test'}
 Change-Nvidia $false|Out-Null
 Change-Nvidia $false|Out-Null
 if((Read-Reg $plugin DisableLoad) -ne 1){throw 'Plugin'}
 Change-Nvidia $true|Out-Null
 if($null -ne (Read-Reg $plugin DisableLoad)){throw 'Plugin returns'}
 Write-Reg $plugin DisableLoad 0
 Change-Nvidia $false|Out-Null
 Change-Nvidia $true|Out-Null
 if((Read-Reg $plugin DisableLoad) -ne 0){throw 'Plugin output value'}
 'Passed tests with isolated test keys'
}finally{
 if($root -match '^HKCU:\\Software\\LaptopPerformanceTest-[a-f0-9]{32}$' -and (Test-Path $root)){Remove-Item -LiteralPath $root -Recurse -Force}
}
