$ErrorActionPreference='Stop'
$refs=@('Devices','Storage','Foundation')|ForEach-Object {"$env:SystemRoot\System32\WinMetadata\Windows.$_.winmd"}
$refs+="$env:SystemRoot\Microsoft.NET\Framework64\v4.0.30319\System.Runtime.WindowsRuntime.dll"
$code= @"
using System;
using Windows.Devices.Bluetooth.Advertisement;
using Windows.Storage.Streams;
public static class BeaconTest {
 public static string Run() {
 var p=new BluetoothLEAdvertisementPublisher();
 using(var w=new DataWriter()){
 w.WriteByte(1);
 p.Advertisement.ManufacturerData.Add(new BluetoothLEManufacturerData(65535,w.DetachBuffer()));
 string reason="";
 p.StatusChanged+=(sender,e)=>{reason=e.Error.ToString();};

 try {p.Start();System.Threading.Thread.Sleep(1100);return p.Status.ToString()+" "+reason;}
 finally{p.Stop();}
 }
 }
}
"@
$cp=New-Object System.CodeDom.Compiler.CompilerParameters
$cp.GenerateInMemory=$true
$cp.ReferencedAssemblies.AddRange([string[]]($refs+@("System.dll","System.Core.dll",[Reflection.Assembly]::Load('System.Runtime.InteropServices.WindowsRuntime, version=4.0.0.0, Culture=neutral, PublicKeyToken=b03f5f7f11d50a3a').Location,[Reflection.Assembly]::Load('System.Runtime, version=4.0.0.0, Culture=neutral, PublicKeyToken=b03f5f7f11d50a3a').Location)))
$r=(New-Object Microsoft.CSharp.CSharpCodeProvider).CompileAssemblyFromSource($cp,$code)
if($r.Errors.HasErrors){throw ($r.Errors|Out-String)}
$r.CompiledAssembly.GetType('BeaconTest').GetMethod('Run').Invoke($null,$null)
