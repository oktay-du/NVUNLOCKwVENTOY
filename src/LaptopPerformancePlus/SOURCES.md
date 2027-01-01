# Projects and implementation

Stand-alone PowerShell implementation. No foreign scripts, binaries or drivers.

- [nvidiag](https://github.com/site-care/nvidiag/tree/91ca1bb271b2702b8e60d19dd0674d1cd3e38e51) – Check the _nvtopps value and logs. Services are not restarted automatically.
- [Remove-Nahimic](https://github.com/Leproide/Remove-Nahimic/tree/c94809c9fefcd498c2c48e2392780da625da5926) – Component identifier and delineation of the audio base driver.
- [Nahimic-Uninstaller](https://github.com/JustAmply/Nahimic-Uninstaller/tree/e3e8fd7857f307829b7b1f7b7601d835b579973a) – Blocking list principle and withdrawal. No blanket retroactive block.
- [Windows device installation](https://learn.microsoft.com/windows/client-management/manage-device-installation-with-group-policy) and [PnPUtil](https://learn.microsoft.com/windows-hardware/drivers/devtest/pnputil-command-syntax).
- [PresentMon](https://github.com/GameTechDev/PresentMon) – Optional measurement. [Sparkle](https://github.com/supersharp/Sparkle) and [RyTuneX](https://github.com/rayenghanmi/RyTuneX) – Gaming options from the previous package.
- [XMRig](https://github.com/xmrig/xmrig) – Benchmark options. [XMRig CUDA](https://github.com/xmrig/xmrig-cuda) is an optional plugin, not a general GPU accelerator.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) – Thread Profile and Benchmarks. [Olive](https://github.com/microsoft/Olive) and [ONNX Runtime](https://github.com/microsoft/onnxruntime) are model-specific alternatives and not activated.
- [CMake](https://github.com/Kitware/CMake), [Ninja](https://github.com/ninja-build/ninja), [Cargo](https://github.com/rust-lang/cargo) – Parallel jobs and hints. [sccache](https://github.com/mozilla/sccache) and [ccache](https://github.com/ccache/ccache) – Identification, optional project-related use.

## Tests
PowerShell 7 (pwsh) In the unpacked folder

    .\Test-Extras.ps1
    .\Workloads.ps1 -Mode Test
    .\Workloads.ps1 -Mode Build -Preview
    .\Extras.ps1 -Action Status

Test-Extras creates temporary HKCU keys. Tests leave installed devices in place.

## Windows and drives
- [SSD Fresh](https://www.abelssoft.de/en/windows/system-utilities/ssd-fresh) as a function comparison. No third-party software in the package.
- [Windows path lengths](https://learn.microsoft.com/windows/win32/fileio/maximum-file-path-limitation)
- [Windows TRIM](https://learn.microsoft.com/windows-server/administration/windows-commands/fsutil-behavior)
- [Optimize-Volume](https://learn.microsoft.com/powershell/module/storage/optimize-volume)
- Test-Windows.ps1 checks 14 settings in a temporary HKCU branch.
