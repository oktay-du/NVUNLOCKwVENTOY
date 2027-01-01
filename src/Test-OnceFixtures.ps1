# No storage cmdlets. Only the interval calculation runs on synthetic partition maps.
$ErrorActionPreference='Stop'
. "$PSScriptRoot\OnceVolume.ps1"
$os=@{Offset=64MB;Size=64GB}
$end=$os.Offset+$os.Size
$before=@(@{Offset=1MB;Size=15MB},$os)
$map=$before+@(@{Offset=$end+512MB;Size=1GB})
if ((Get-NvOnceSpace $map ($end+2GB) $end) -ne $end) {throw 'Exact gap missed'}
$map[-1].Offset=$end+512MB-512
if ((Get-NvOnceSpace $map ($end+2GB) $end) -ne 0) {throw 'Overlapping recovery or GPT'}
if ((Get-NvOnceSpace $map ($end+3GB) $end) -ne ($end+1536MB)) {throw 'Tail alignment'}
if ((Get-NvOnceSpace $before ($end+512MB) $end) -ne 0) {throw 'Must protect backup GPT'}
if ((Get-NvOnceSpace $before ($end+513MB) $end) -ne $end) {throw 'Valid tail rejected'}
Write-Output 'One-time volume interval checks OK'
