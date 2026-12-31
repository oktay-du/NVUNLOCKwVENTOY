if(!('LaptopCpu' -as [type])){
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.ComponentModel;
public class LaptopCpu {
 [DllImport("kernel32", SetLastError=true)] static extern bool GetSystemCpuSetInformation(byte[] p,uint len,out uint n,IntPtr process,uint flags);
 [DllImport("kernel32", SetLastError=true)] static extern bool GetProcessDefaultCpuSets(IntPtr p,[Out] uint[] ids,uint n,out uint count);
 [DllImport("kernel32", SetLastError=true)] static extern bool SetProcessDefaultCpuSets(IntPtr p,uint[] ids,uint n);
 [DllImport("kernel32")] static extern bool GetSystemPowerStatus([Out] byte[] data);
 public static bool AC(){byte[] a=new byte[12];return GetSystemPowerStatus(a)&&a[0]==1;}
 public static uint[] Current(IntPtr h) {
    uint n;uint[] a=new uint[4096];
    if(!GetProcessDefaultCpuSets(h,a,(uint)a.Length,out n))throw new Win32Exception();
    Array.Resize(ref a,(int)n);return a;
 }
 public static void Assign(IntPtr h,uint[] a){
    if(!SetProcessDefaultCpuSets(h,a.Length==0?null:a,(uint)a.Length))throw new Win32Exception();
 }
 public static byte[] Info(){
   uint n;byte[] a=new byte[262144];
   if(!GetSystemCpuSetInformation(a,(uint)a.Length,out n,IntPtr.Zero,0))throw new Win32Exception();
   Array.Resize(ref a,(int)n);return a;
 }
}
"@
}
function Get-Layout {
 $a=[LaptopCpu]::Info()
 $rows=@(for($i=0;$i -lt $a.Length;$i+=$len){
   $len=[BitConverter]::ToInt32($a,$i)
   if($len -lt 20 -or $i+$len -gt $a.Length){throw 'CPU topology not recognized'}
   if([BitConverter]::ToInt32($a,$i+4) -eq 0 -and !($a[$i+19] -band 2)){
     [pscustomobject]@{Id=[BitConverter]::ToUInt32($a,$i+8);Core=256*[BitConverter]::ToUInt16($a,$i+12)+$a[$i+15];Class=$a[$i+18]}
   }
 })
 if(!$rows.Count){throw 'No CPU data'}
 $top=($rows.Class|Measure-Object -Maximum).Maximum
 $fast=@($rows|Where-Object {$_.Class -eq $top})
 $slow=@($rows|Where-Object {$_.Class -ne $top})
 [pscustomobject]@{Logical=$rows.Count;Physical=@($rows.Core|Sort-Object -Unique).Count;FastCores=@($fast.Core|Sort-Object -Unique).Count;Fast=[uint32[]]@($fast|ForEach-Object Id);Slow=[uint32[]]@($slow|ForEach-Object Id)}
}
function Invoke-Session([string]$Role,[int]$TargetId,[bool]$Affinity=$true,[int]$Seconds=0){
 if(![LaptopCpu]::AC()){throw 'Session profiles on the power supply only.'}
 $target=Get-Process -Id $TargetId -ErrorAction Stop
 if($TargetId -eq $PID -or $target.SessionId -ne (Get-Process -Id $PID).SessionId -or !$target.Path -or $target.Path.StartsWith("$env:SystemRoot\",[StringComparison]::OrdinalIgnoreCase)){throw 'No regular user program.'}
 $layout=Get-Layout
 $saved=@();$exitAt=[DateTime]::MaxValue
 if($Seconds -gt 0){$exitAt=(Get-Date).AddSeconds($Seconds)}
 $miners=@('xmrig','SRBMiner-MULTI','SRBMiner-NEB','lolMiner','onezerominer','lpminer','neb-miner-cpu','neb-miner-gpu')
 $others=@()
 if($Role -in 'Gaming','AI'){
   $others=@(Get-Process -Name $miners -ErrorAction SilentlyContinue |Where-Object {$_.Id -ne $TargetId -and $_.SessionId -eq $target.SessionId -and $_.Path -and $_.Path.StartsWith("$env:APPDATA\unmineable-miner-mfi\unminer-files\",[StringComparison]::OrdinalIgnoreCase)})
 }
 try{
 foreach($proc in @($target)+$others){
   $h=$proc.Handle
   $old=$proc.PriorityClass.ToString()
   $want=$old
   if($proc.Id -ne $TargetId -or $Role -eq 'Background'){
    if($old -eq 'Normal'){$want='BelowNormal'}
   }elseif($Role -eq 'Mining'){
    if($old -eq 'BelowNormal'){$want='Normal'}
   }elseif($old -eq 'Normal'){$want='AboveNormal'}
   $entry=[pscustomobject]@{P=$proc;Before=$old;After=$want;Sets=$null};$saved+=$entry
   if($old -ne $want){$proc.PriorityClass=$want}
   if($Affinity -and $proc.Id -eq $TargetId -and $Role -in 'Gaming','Background' -and $layout.Slow.Length -and $layout.Logical -lt 64 -and $proc.ProcessorAffinity.ToInt64() -eq (([int64]1 -shl $layout.Logical)-1) -and [LaptopCpu]::Current($h).Length -eq 0){
    $ids=$layout.Fast
    if($Role -eq 'Background'){$ids=$layout.Slow}
    [LaptopCpu]::Assign($h,$ids);$entry.Sets=$ids
   }
   $proc.Refresh()
   Write-Host "$($proc.Name) $old -> $($proc.PriorityClass), CPU-Sets: $([LaptopCpu]::Current($h).Length)"
 }
 Write-Host 'Press Q to reset. Leave the window open.'
 while(!$target.HasExited -and [LaptopCpu]::AC() -and (Get-Date) -lt $exitAt){
   if(!$Seconds -and [Console]::KeyAvailable -and [Console]::ReadKey($true).Key -eq 'Q'){break}
   Start-Sleep -Milliseconds 500
 }
 }finally{
  foreach($e in $saved){
   if($e.P.HasExited){continue}
   try{if($null -ne $e.Sets -and (([LaptopCpu]::Current($e.P.Handle)|Sort-Object) -join ',') -eq (($e.Sets|Sort-Object) -join ',')){[LaptopCpu]::Assign($e.P.Handle,[uint32[]]@())}}catch{Write-Warning $_}
   try{$e.P.Refresh();if($e.P.PriorityClass.ToString() -eq $e.After -and $e.Before -ne $e.After){$e.P.PriorityClass=$e.Before}}catch{Write-Warning $_}
  }
 }
}
