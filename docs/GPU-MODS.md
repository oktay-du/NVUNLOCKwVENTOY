# GPU app mods · source preview

Studio can prepare a graphics profile for a different machine without changing the boot drive or the creator PC. **Mods → GPU app mods** starts with the selected card. Manufacturer, generation and OS in this window are independent of the USB installer. Changing one clears the current choices. The default is empty.

Double-click a row or press Space to select it. The number is the priority. The arrow buttons move the highlighted mod up or down. When two mods set the same option, the earlier one wins. Other settings survive. The preview explains skipped options. The two DXVK overlays combine, and vkBasalt runs FXAA before sharpening. Only one FPS limiter and one PRIME selector can win.

**Export ZIP** creates a new file with the settings, a selection record and a README. An existing ZIP is never replaced. The ZIP can travel on a USB drive. No program is installed, no firmware is modified and no configuration takes effect until imported into the relevant application. The settings are candidates. Driver versions, game support and real-world performance still need checking.

## Where profiles apply

| Application | Targets | What the export does |
| --- | --- | --- |
| [DXVK](https://github.com/doitsujin/dxvk/blob/master/dxvk.conf) | Windows, Linux, SteamOS | Produces dxvk.conf for games already using DXVK. Frame caps, buffering, VSync, anisotropy, compilation threads and overlays. Check [driver requirements](https://github.com/doitsujin/dxvk/wiki/Driver-support). |
| [Gamescope](https://github.com/ValveSoftware/gamescope) | Linux, SteamOS | Combines Gamescope FSR or NIS scaling and an optional frame limit in Steam launch options. |
| [MangoHud](https://github.com/flightlessmango/MangoHud) and [vkBasalt](https://github.com/DadSchoorse/vkBasalt) | Linux, SteamOS | HUD metrics, CAS sharpening and FXAA for compatible Vulkan apps. Some games prohibit layers or overlays. |
| [Mesa](https://docs.mesa3d.org/envvars.html) | Linux, SteamOS, FreeBSD | Per-process PRIME selection, cache options and Vulkan presentation. |
| [NVIDIA GL](https://download.nvidia.com/XFree86/Linux-x86_64/570.124.04/README/openglenvvariables.html) | Linux, SteamOS | OpenGL filtering, synchronization, threading and [PRIME offload](https://download.nvidia.com/XFree86/Linux-x86_64/570.124.04/README/primerenderoffload.html). |
| [mpv](https://mpv.io/manual/stable/) | Windows, Linux, SteamOS, macOS, Android, FreeBSD | Decoder selection, scaling and interpolation in mpv.conf. Codec and hardware support vary. |
| [RetroArch](https://docs.libretro.com/guides/overrides/) | Targets with a compatible RetroArch port | Game or core overrides for scaling, filtering, frame pacing, shaders and capture. On restricted platforms such as iOS, iPadOS, tvOS or ChromeOS the values may need to be entered in the app. |

These targets describe **application settings**, not operating systems supported by the NVUNLOCK bootloader. An architecture label does not establish compatibility with a specific board. Unknown hardware has no NVIDIA-specific preset. Device-specific tools still require a supported device. No program, driver or vendor binary is included in a profile.

## CLI, PowerShell and Jarvis

The same options work with `python cli.py`, `nvunlock.ps1` and the Linux launcher. Without `--mods` the CLI returns IDs, generation labels, requirements and reasons for blocked choices. Without `--export` it only prints a preview.

~~~text
python cli.py gpu-mods --vendor NVIDIA --generation Ada --system Windows
python cli.py gpu-mods --vendor AMD --generation RDNA2 --system SteamOS --mods scale-deck,scope-40,hud-time --export handheld.zip
python cli.py gpu-mods --vendor Intel --generation Xe2 --system Linux --mods decode-intel,video-detail
python cli.py gpu-mods --vendor Apple --generation M2 --system macOS --mods decode-mac,video-smooth
python cli.py gpu-mods --vendor Qualcomm --generation Adreno-7xx --system Android --mods retro-pixel,retro-sync
~~~

Jarvis can call the read-only MCP tool `gpu_mods` with the selection object below. It returns the same file contents as the CLI. It cannot write a file or start a program.

~~~json
{"vendor":"NVIDIA","generation":"Ada","system":"Linux","mods":"nv-offload,hud-gpu,dxvk-60"}
~~~

A profile affects only its application. To undo it, restore the original app settings and remove the added launch options. Back up files before merging. No performance gain is guaranteed.
