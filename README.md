# NVUNLOCKwVENTOY

[![Latest release](https://img.shields.io/github/v/release/oktay-du/NVUNLOCKwVENTOY)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/latest) [![Downloads](https://img.shields.io/github/downloads/oktay-du/NVUNLOCKwVENTOY/total)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases) [![Quality](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml) [![Security](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml)

[Download Windows ZIP](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.79.0/NVUNLOCKwVENTOY-0.79.0-Windows-x64.zip) · [All downloads](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/tag/v0.79.0) · [Project page](https://oktay-du.github.io/NVUNLOCKwVENTOY/) · [Deutsch](README.de.md)

**Set up a USB drive, install on a second internal SSD, or run NVUNLOCK once before Windows without a USB stick.** Open **Device & USB → Choose installation** in Studio to preview the options.

| Goal | Choose in Studio | What happens |
| --- | --- | --- |
| **Create a USB drive** | **1 · New installation** | Start Windows with or without NVUNLOCK or choose an ISO from Ventoy. A new installation erases all partitions on the stick. |
| **Install internally** | **1 · New installation → Internal SSD** | Select an empty secondary SSD. Studio excludes the Windows system drive from this installation. |
| **Boot once without USB** | **5 · Temporary Start** | Run NVUNLOCK before Windows on the next boot. The normal UEFI boot order resumes afterward. You can cancel a pending start. |

[Temporary Start](docs/STUDIO-0783.md) requires a compatible NVONCE partition or 512 MiB of contiguous unallocated space after Windows on the system SSD. Studio can create a partition there after confirmation.

**Already set up?** Use **2 · Update** to refresh compatible USB drives and SSDs without reformatting. [Compare all six methods](docs/STUDIO-0784.md) · [Persistent boot export](docs/STUDIO-0786.md)

**0.79.0 is experimental.** Back up your data before changing a drive. Physical boot is unverified. [Ventoy](https://github.com/ventoy/Ventoy) and [nv-uefi-unlocker](https://github.com/physicsdolphin/nv-uefi-unlocker) are separate downloads.

[![NVUNLOCKwVENTOY · NVIDIA UEFI Unlocker and Ventoy USB installer](docs/images/cover.png)](https://oktay-du.github.io/NVUNLOCKwVENTOY/)

## Downloads

[Project page](https://oktay-du.github.io/NVUNLOCKwVENTOY/) · [Release files and checksums](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/tag/v0.79.0) · [Third-party notices](THIRD-PARTY.md)

![Studio with a simulated GPU](docs/images/studio-0.png)

| Platform | Start here |
| --- | --- |
| Windows x64 | Extract the Windows ZIP. Run NVUNLOCKwVENTOY.exe for Studio or nvunlock-cli.exe capabilities for a read-only check. The standalone EXE includes Studio and the Python runtime. |
| PowerShell | Run pwsh -NoProfile -File ./nvunlock.ps1 capabilities beside the CLI executable or from the PowerShell source ZIP with Python 3.11+. |
| Debian and Ubuntu | Install the DEB with the system package manager. Run nvunlock capabilities or nvunlock mcp. |
| Other Linux systems | Extract the tar.gz archive and run ./nvunlock capabilities with Python 3.11+. The Linux release provides CLI and MCP. |

Studio uses English names for new files and volumes, including DATA on P4 and Target-PC.txt. The CLI partition plan uses partitions, number and contents. Existing drives are not renamed on launch. Tools → Matrix effect toggles the background animation.

**Public package limits**. Maintenance.zip and VirtualBoot.zip are local development artifacts. The public downloads omit these and their third-party binaries. Offline partition moves, the bundled VM test and the NTFS image export require the matching local artifacts. See [installation methods](docs/STUDIO-0784.md) and [the virtual lab](virtual_boot/README.md). Keep an external backup. Physical boot and firmware recovery remain unverified.

## Inspect without installing

Use Windows, PowerShell 7 and Python 3.11 or later with Tk. Open a terminal in the extracted project directory. The commands below do not format disks, apply registry changes or contact a remote computer.

~~~powershell
python cli.py gpu-config --dev 28A0
python cli.py partition-plan 64 --ntfs --ntfs-gib 3
pwsh -NoProfile -File .\Test-USB.ps1
~~~

The last command lists complete sticks by physical disk number. It checks both current and legacy layouts. On updated media it checks the P3 loader, Windows target and menu handoff. A warning from loader.log describes the saved boot, which can predate the current configuration. File checks alone cannot confirm firmware behavior.

Run Studio from source with the following command. Windows requests administrator privileges. Review the selected device and every confirmation.

~~~powershell
pwsh -NoProfile -File .\Start.ps1
~~~

The legacy installer targets C:\AI\NVUNLOCKwVENTOY. Some older helper commands still assume that path. Review optional scripts before running them. USB creation may download and run third-party software and dismount volumes. The installer calls Ventoy once and checks its completion file before creating additional partitions. Build and use this project only on hardware you control. Do not disable OS protections to resolve errors.

## Boot layout

| Partition | Contents | Purpose |
| --- | --- | --- |
| P1 Ventoy | Menu, profiles, packages and target commands | Choose Windows with or without the GPU loader, or select another entry |
| P2 VTOYEFI | Ventoy EFI system partition | Inspect the existing loader without writing to P2 |
| P3 NVUNLOCK | EFI/NVUNLOCK/BOOTX64.EFI and tx.ini | Run once, then load Windows |
| P4 DATA | Optional NTFS volume | Store data until the next recreation |

Start Ventoy on P2. Its [custom menu](https://www.ventoy.net/en/plugin_grubmenu.html) addresses P3 on the same device. Windows with mods loads NVUNLOCK once and transfers to the Windows Boot Manager. Direct Windows and ISO entries skip this loader. Legacy P1 files may remain unused. A configuration preview cannot prove which volume the firmware or Windows will choose.

**Preservation is experimental.** The Windows workflow checks a single suitable GPT data partition, reads its normal files before and after provisioning, and requests a native NTFS shrink only when needed. exFAT requires sufficient contiguous unallocated space already present after P1. Boot sectors and the partition table change. [Ventoy documents these restrictions](https://www.ventoy.net/en/doc_non_destructive.html). An error never switches to erasing. Keep a verified external backup.

**Local mode** offers a separate one-time UEFI start after explicit confirmation. This option can create a 512 MiB FAT32 partition in unallocated space on the Windows disk and set a temporary Boot entry and BootNext. It leaves the Windows ESP, BCD and BootOrder intact. The [six installation options](docs/STUDIO-0784.md) include virtual images and an experimental Linux maintenance boot for an NTFS data disk. A confirmed Linux job can move a real partition and rewrite its partition table. Keep a separate backup. The older VHD rehearsal remains available.

Studio starts the verified local SSDiag 0.9.14 probe if available. It can load a temporary Windows driver. Machine IDs are pseudonyms. Device data, observed configurations and boot confirmations remain in a local SQLite database. Review the data before sharing an export or granting MCP clients access.

The bundled profiles use PCI identifiers and family rules. They are not a hardware compatibility certificate. Alternatives already covered by rc7 stay disabled. The BIOS library starts empty.

## More features

<details>
<summary><strong>GPU BIOS Rescue, key 9 and spoken guidance</strong></summary>

**No picture after a bad GPU BIOS flash?** On a prepared drive, **9** in the Ventoy F6 menu opens [GPU BIOS Rescue](docs/RECOVERY.md). It can help you flash back the registered original AMD or NVIDIA VBIOS. The computer must still boot WinPE and detect the card. Key 9 alone never starts a flash. Physical recovery is unverified.

**Recovery update since 0.78.8.** Rebuild WinPE and update existing rescue media. The selector now stops when another AMD or NVIDIA adapter has an incomplete identifier. [See the recovery checklist](docs/RECOVERY.md).


See [the recovery guide](docs/RECOVERY.md). The BIOS window offers the standard tool or a manually selected Windows executable. Review the proposed arguments before starting. The experimental key 9 recovery menu includes audible cues where supported. It requires a locally built WinPE image and an original ROM explicitly registered for the board. It checks the PCI identity, file hashes and the number of adapters before requesting confirmation. Device IDs alone cannot guarantee compatibility. Never use a random ROM from an archive. No physical recovery or cold boot has been validated in this build.

</details>

<details>
<summary><strong>GPU tools, Windows settings and changes in 0.79.0</strong></summary>

- **Existing installations** — Studio can update boot files and GPU profiles on compatible drives without reformatting.
- **GPU tools** — the downloader covers NVIDIA, AMD and Intel tools. Some entries link to a provider for manual setup.
- **Windows settings** — the local tools show service status and registry changes. Scripts can also travel on the USB drive for another PC.

**New in 0.79.0** · [GPU app mods](docs/GPU-MODS.md) generate per-application settings. [Rescue speech](docs/RECOVERY.md#spoken-guidance) adds a Windows rehearsal and optional WinPE narration. The published 0.78.8 binary has beeps only.

</details>

<details>
<summary><strong>Jarvis, CLI, MCP and languages</strong></summary>

The CLI previews configurations. The 0.79.0 MCP server provides 30 tools (26 in 0.78.8) for planning, local model requests and optional paired control of Studio. English is the default. Select Tools → Language and reopen Studio for German, Turkish or Arabic. Untranslated messages use English. The CLI, MCP schema and technical values stay in English.


Use python cli.py commands to inspect tool names, python cli.py schema to inspect arguments, and python cli.py mcp-config to print a local client configuration. Start the stdio server with nvunlock-cli.exe --mcp, pwsh -File ./nvunlock.ps1 mcp or ./nvunlock mcp on Linux. The Linux package supports planning, configuration previews and stdio. It requires Python 3.11 or later. USB creation and the recovery environment require Windows.

Use [the setup guide](docs/JARVIS.md) for AI Suite 1.5.5. Full control starts off. Enabling it in Studio authorizes the paired session to write USB and boot data, reformat the selected drive and apply registry presets without additional Studio prompts. Switch it off to end the session. Work already started can finish.

</details>

<details>
<summary><strong>Persistent boot, test images and prerequisites</strong></summary>

[Option 6](docs/STUDIO-0786.md) tests recurring UEFI startup from a dedicated FAT32 volume or an image inside NTFS in QEMU. The optional boot package is exported to a local folder only. The test uses an EFI marker in place of Windows.

**Start with the read-only checks.** Recreating a stick erases every partition, including any data partition. A profile update also changes boot files. Neither operation proves a successful firmware boot. Keep a separate backup and a working OS boot option. Keep recovery keys private.

</details>

## Diagnostics and development

~~~powershell
pwsh -NoProfile -File .\Test-All.ps1 -LocalOnly -NoReport
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe Studio.py --smoke
pwsh -NoProfile -File .\build-exe.ps1 -NoPause
~~~

The optional full diagnostic can write a desktop report and prompt for SSH. Use -RunSsdiag only if you trust the upstream diagnostic. It requires the SHA256-matched Windows 0.9.14 asset under SSDiag in the project directory. Review output locally before sharing it.

The default build creates the GUI, CLI and SHA256SUMS.txt in dist. These executables are unsigned. CI runs synthetic tests and syntax checks. Hardware boot, disk recreation, registry writes and external downloads need separate validation. Use the versioned release notes for current instructions.

## Dependencies and distribution

This source package excludes boot binaries, driver packages, firmware, ISOs, personal profiles and machine logs. External projects retain their own licenses. See [Ventoy](https://github.com/ventoy/Ventoy), [nv-uefi-unlocker rc7](https://github.com/physicsdolphin/nv-uefi-unlocker/releases/tag/v2.3.0-rc7) and the [upstream chain target documentation](https://github.com/physicsdolphin/nv-uefi-unlocker/blob/v2.3.0-rc7/docs/faq.md). Catalog entries are references to third-party projects. No redistribution rights for their assets are implied.

The original project code is provided under [PolyForm Noncommercial 1.0.0](LICENSE). Third-party code, Python, third-party applications and firmware retain their respective terms. Downloading through Studio does not grant additional rights. Check each provider’s license before using, modifying or redistributing files. The Windows release includes THIRD-PARTY-NOTICES.txt.
