param([ValidateSet('Build','BuildFast','AI','Mining','Gaming','Tools','Test')][string]$Mode='Tools',[switch]$Preview)
$ErrorActionPreference='Stop'
. "$PSScriptRoot\CPU.ps1"
function Get-Jobs([int]$cores,[int]$threads,[double]$free,[bool]$fast){
 $cpu=[math]::Max(1,$cores-1)
 if($fast){$cpu=[math]::Max(1,$threads-1)}
 $memory=[math]::Max(1,[int][math]::Floor(($free-3)/1.5))
 [math]::Min([int]$cpu,[int]$memory)
}
if($Mode -eq 'Test'){
 if((Get-Jobs 10 16 17 $false) -ne 9 -or (Get-Jobs 10 16 32 $true) -ne 15 -or (Get-Jobs 1 1 1 $true) -ne 1){throw 'Joblimit'}
 foreach($mem in 1..64){foreach($cores in 1..32){
  $n=Get-Jobs $cores ($cores*2) $mem $false
  if($n -lt 1 -or $n -gt $cores){throw 'Jobgrenze'}
 }}
 '2051 Checks for build limits OK';return
}
$layout=Get-Layout
$free=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB
$jobs=Get-Jobs $layout.Physical $layout.Logical $free ($Mode -eq 'BuildFast')
$p=[math]::Max(1,$layout.FastCores)
"CPU: $($layout.Physical) Cores / $($layout.Logical) Threads. Free: $([math]::Round($free,1)) GiB."
function Find-Tool($name){
 $cmd=Get-Command "$name.exe" -CommandType Application -ErrorAction SilentlyContinue|Select-Object -First 1
 if($cmd){return $cmd.Source}
}
if($Mode -eq 'Tools'){
 foreach($t in 'PresentMon','PresentMon.Console','nvidia-smi','xmrig','SRBMiner-MULTI','llama-cli','llama-bench','cmake','ninja','sccache','ccache','cargo','msbuild','dotnet','cl'){
  $path=Find-Tool $t
  if(!$path){$path='Not in the PATH'}
  "$t   $path"
 }
 return
}
if($Mode -eq 'Gaming'){
 'Comparison with and without gaming session. Choose the same scene and graphics options.'
 'PresentMon console optional. service alone is not a recording program.'
 $pm=Find-Tool 'PresentMon.Console'
 if(!$pm){$pm=Find-Tool 'PresentMon'}
 if($pm){"Console found: $pm. Check recording parameters of the installed version with --help."}
 'Compare FPS, 1% Lows and Frametimes. No overlays or services will be terminated.'
}
if($Mode -eq 'Mining'){
 $env:OMP_NUM_THREADS=[string][math]::Max(1,$layout.Physical-1)
 $env:OMP_WAIT_POLICY='PASSIVE'
 'XMRig, CPU, local benchmark only. Sample commands for comparison without pool:'
 $trials=@($p,([math]::Max(1,$layout.Physical-1)),$layout.Physical,([math]::Max(1,$layout.Logical-2)))|Sort-Object -Unique
 foreach($t in $trials){"xmrig.exe --bench=1M --threads=$t --randomx-wrmsr=-1 --no-huge-pages"}
 'No benchmark automatically. OpenMP only applies to programs with OpenMP support.'
 'For GPU mining use autoconfiguration as a base, then accepted shares/Hour and H/Compare s per watt.'
}
if($Mode -eq 'AI'){
 $env:OMP_NUM_THREADS="$p";$env:MKL_NUM_THREADS="$p";$env:OPENBLAS_NUM_THREADS="$p"
 $env:OMP_WAIT_POLICY='PASSIVE';$env:KMP_BLOCKTIME='0'
 $env:LLAMA_ARG_THREADS="$p";
 "KI: $p Threads for generation, $($layout.Physical) for prompts as a manual proposal with -tb at llama-cli."
 'Example of own local GGUF file:'
 "llama-bench.exe -m model.gguf -t $p,$($layout.Physical) -r 3"
}
if($Mode -like 'Build*'){
 if($free -lt 4.5){throw 'Less than 4.5 GiB free. Release memory first.'}
 if($Mode -eq 'BuildFast' -and ![LaptopCpu]::AC()){throw 'BuildFast only on the power supply.'}
 $env:CMAKE_BUILD_PARALLEL_LEVEL="$jobs";$env:CARGO_BUILD_JOBS="$jobs";$env:MAX_JOBS="$jobs"
 if(!$env:CMAKE_GENERATOR -and (Find-Tool ninja) -and ((Find-Tool cl) -or (Find-Tool clang) -or (Find-Tool gcc))){
  'Ninja available for new build directories with matching compiler only: cmake -S . -B build-ninja -G Ninja'
 }
 "Maximum $jobs parallel jobs for CMake, Cargo and supported extensions."
 "Examples: cmake --build build   |   ninja -j $jobs   |   dotnet build -m:$jobs"
 if(Find-Tool sccache){'Optional after examination in the project: set RUSTC_WRAPPER=sccache or configure CMake with -DCMAKE_CXX_COMPILER_LAUNCHER=Configure sccache.'}
}
if(!$Preview){
 'New session. with cd /d switch to the project folder. exit terminates this console.'
 & "$env:SystemRoot\System32\cmd.exe" /d /k
}
