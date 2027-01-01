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

# Exercise the console state machine without sound, disk access or firmware.
$script:events=@()
$script:testAudio=$true
function Initialize-RescueSound {return $script:testAudio}
function Read-RescueKey {return $script:testKey}
function Play-RescuePrompt([string]$Id,[switch]$Async) {
    if (!$script:Prompts.Contains($Id)) {throw "Bad prompt: $Id"}
    if ($Id -eq 'question' -and !$Async) {throw 'Question must be interruptible'}
    $script:events+=$Id
}
function Stop-RescuePrompt {$script:events+='stopped'}
function Read-Host([string]$Prompt) {return $script:answers.Dequeue()}
foreach ($key in @('q','8',[char]13,[char]0,[char]27,'9')) {
    $script:testKey=[char]$key
    $script:events=@()
    Start-RescueSpeech 6>$null
    if ($script:RescueSpeech -ne ($key -eq '9') -or
        ($script:events -join ',') -ne 'question,stopped') {throw 'Single-key prompt error'}
}
$script:testAudio=$false
Start-RescueSpeech 6>$null 3>$null
if ($script:RescueSpeech) {throw 'Speech must fail closed when output is unavailable'}
$script:RescueSpeech=$true
foreach ($answer in @('','9','99','START','RESTORE 4321','restore 1234','RESTORE 1234')) {
    $script:events=@()
    $script:answers=[Collections.Queue]::new()
    $script:answers.Enqueue('R')
    $script:answers.Enqueue($answer)
    $ok=Confirm-RescueBoard '10DE-1234-01ABCDEF' 6>$null
    if ($ok -ne ($answer -ceq 'RESTORE 1234')) {throw 'Confirmation failed'}
    if (($script:events -join ',') -notlike '*nvidia,device,id1,id2,id3,id4,board,id0,id1,idA,idB,idC,idD,idE,idF,verified,caution,confirm*') {throw 'Incomplete ID readback'}
    if (@($script:events|Where-Object {$_ -eq 'confirm'}).Count -ne 2){throw 'Replay failed'}
}
$script:events=@()
Show-RescueIdentity '1002-4321-76543210' 6>$null
if ($script:events[0] -ne 'amd') {throw 'Wrong vendor narration'}
foreach ($message in 'Incomplete PCI ID','Recovery checksum mismatch','One recovery stick required','No unique original for this board.','unexpected') {
    if (!$script:Prompts.Contains((Get-RescueFailure $message))) {throw 'Missing spoken error'}
}
Write-Output 'Rescue speech tests passed. No hardware, vendor tool or audio output used.'

foreach ($vendor in 'NVFlash','AMDVBFlash') {
    $start=@('old',$vendor,'')
    $prompt=@('old',$vendor,'Continue (y/n)?')
    if ((Get-RescueChanges $start $prompt) -cne 'Continue (y/n)?') {throw 'Partial prompt lost'}
    if (@(Get-RescueChanges $prompt $prompt).Count) {throw 'Duplicate prompt'}
    $end=@($vendor,'Continue (y/n)? Error 73','')
    if ((Get-RescueChanges $prompt $end) -cne 'Error 73') {throw 'Scroll or stderr lost'}
    $clips=@(Get-ConsoleClips "$vendor Continue (y/n)? 0xAB 90%")
    if (($clips -join ',') -notlike 'word*,wordcontinue,idY,slash,idN,questionMark,id0,idX,idA,idB,id9,id0,percent') {throw "Incomplete speech: $clips"}
    foreach ($id in $clips) {if (!$script:Prompts.Contains($id)) {throw 'Missing clip'}}
}
Write-Output 'Console narration fixtures passed.'
