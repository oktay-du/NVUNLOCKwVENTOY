# Synthetic PCI identifiers only. No WinPE session, hardware access or vendor tool.
$ErrorActionPreference='Stop'
. "$PSScriptRoot\Rescue-Menu.ps1" -LibraryOnly

$nv='PCI\VEN_10DE&DEV_1234&SUBSYS_01234567&REV_00\4&ABCD&0&0000'
$amd='PCI\VEN_1002&DEV_4321&SUBSYS_76543210&REV_01'
$igpu='PCI\VEN_8086&DEV_0001&SUBSYS_00000001'
$records=@(
    [pscustomobject]@{board='10DE-1234-01234567';hash='a'*64}
    [pscustomobject]@{board='1002-4321-76543210';hash='b'*64}
)
function Assert-NvDenied([string[]]$Ids, $Rows) {
    try { $null=Select-NvRecovery $Ids $Rows }
    catch {return}
    throw 'Ambiguous recovery target was accepted'
}
if ((Select-NvRecovery @($nv,$igpu) $records).board -cne $records[0].board) {throw 'NVIDIA detection'}
if ((Select-NvRecovery @($amd.ToLowerInvariant()) $records).board -cne $records[1].board) {throw 'AMD detection'}
Assert-NvDenied @($nv,$amd) $records
Assert-NvDenied @($nv,'PCI\VEN_10DE&DEV_2222') $records
Assert-NvDenied @($amd,'PCI\VEN_1002&DEV_3333&SUBSYS_BAD') $records
Assert-NvDenied @($amd,'PCI\VEN_10DE') $records
Assert-NvDenied @($amd,'') $records
Assert-NvDenied @('PCI\VEN_1002&DEV_4321&SUBSYS_765432100') $records
Assert-NvDenied @($nv) @($records[0],$records[0])
Assert-NvDenied @($amd) @($records[0])
Assert-NvDenied @($nv) @([pscustomobject]@{board=$records[0].board;hash='a'*63})
Assert-NvDenied @($igpu) $records
Write-Output 'Recovery selection passed for 2 matching and 10 rejected synthetic cases.'
