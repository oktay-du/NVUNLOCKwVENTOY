function Get-RebarReport {
 $smi="$env:SystemRoot\System32\nvidia-smi.exe"
 if(!(Test-Path $smi)){return 'ReBAR unclear: nvidia-smi is missing.'}
 try{
  [xml]$doc=(& $smi -q -x 2>$null | Where-Object {$_ -notmatch '<!DOCTYPE'}) -join [Environment]::NewLine
  $cards=@($doc.nvidia_smi_log.gpu)
  if(!$cards.Count -or !$cards[0]){throw 'No measurements'}
  $vk="$env:SystemRoot\System32\vulkaninfo.exe"
  $parts=@()
  if(Test-Path $vk){
   try{$lines=& { $ErrorActionPreference="Continue"; & $vk --text 2>$null }; if($LASTEXITCODE){throw "Vulkan"}; $parts=($lines -join "`n") -split '(?m)^\s*deviceName\s*=\s*'}catch{$parts=@()}
  }
  foreach($g in $cards){
   $name=$g.product_name
   if($g.fb_memory_usage.total -notmatch '^(\d+) MiB$'){"$name ReBAR unclear: VRAM is missing.";continue}
   $ram=[long]$Matches[1]
   if($g.bar1_memory_usage.total -notmatch '^(\d+) MiB$'){"$name ReBAR unclear: BAR1 is missing.";continue}
   $bar=[long]$Matches[1]
   $status=if($ram -gt 256 -and $bar -ge $ram){'Full BAR1 window active (ReBAR indices)'}else{'No full BAR1 window detected'}
   $match=@($parts|Where-Object {($_ -split "`n",2)[0].Trim() -eq $name})
   if($match.Count -eq 1 -and $bar -ge $ram -and $ram -gt 256){
    $block=$match[0]
    foreach($heap in [regex]::Matches($block,'memoryHeaps\[(\d+)\]:\s+size\s*=\s*(\d+)')){
     $idx=$heap.Groups[1].Value
     $size=[long]$heap.Groups[2].Value/1MB
     if($size -lt 0.90*$ram -or $size -gt $bar){continue}
     foreach($t in ($block -split 'memoryTypes\[\d+\]:')){
      if($t -match "heapIndex\s*=\s*$idx\b" -and $t -match 'MEMORY_PROPERTY_DEVICE_LOCAL_BIT' -and $t -match 'MEMORY_PROPERTY_HOST_VISIBLE_BIT'){
       $status="ReBAR active (Functional) · Vulkan $size MiB local and CPU visible"
      }
     }
    }
   }
   "$name | $status | BAR1 $bar MiB / VRAM $ram MiB"
  }
 }catch{'ReBAR unclear: NVIDIA query failed.'}
}
