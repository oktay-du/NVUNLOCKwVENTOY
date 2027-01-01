# NVUNLOCKwVENTOY

[![Latest release](https://img.shields.io/github/v/release/oktay-du/NVUNLOCKwVENTOY)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/latest) [![Downloads](https://img.shields.io/github/downloads/oktay-du/NVUNLOCKwVENTOY/total)](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases) [![Quality](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/quality.yml) [![Security](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/oktay-du/NVUNLOCKwVENTOY/actions/workflows/security.yml)

**Start NVUNLOCK from USB or an internal SSD**

Create a bootable Ventoy drive, update an existing USB stick or start once before Windows without a stick.

[Windows x64 · EXE](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.79.1/NVUNLOCKwVENTOY-0.79.1-x64.exe) · [USB via PowerShell · PS1](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.79.1/NVUNLOCK-USB.ps1) · [Debian · DEB](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.79.1/NVUNLOCKwVENTOY-0.79.1.deb)

[Website](https://oktay-du.github.io/NVUNLOCKwVENTOY/) · [Release v0.79.1](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/tag/v0.79.1) · [SHA-256](https://github.com/oktay-du/NVUNLOCKwVENTOY/releases/download/v0.79.1/SHA256SUMS.txt) · [Deutsch](README.de.md)

[![NVUNLOCKwVENTOY · Windows](docs/images/studio-0.png)](https://oktay-du.github.io/NVUNLOCKwVENTOY/#tour)

## Windows

Run the EXE and review the destination and licenses in SharedSetup. The installer includes the desktop, CLI and MCP server. To update, back up your settings, close the app and run the new EXE.

Choose **Device & USB → Choose installation**. Use a USB stick, an empty second SSD or **Temporary Start** for one boot. Temporary Start requires a suitable NVONCE partition or 512 MiB of unallocated space immediately after Windows. Physical boot and BIOS recovery remain unverified.

### USB from PowerShell

Open an administrator terminal in the download directory. The script checks the latest stable release and offers setup when needed. Choose one command.

- `.\NVUNLOCK-USB.ps1 update` refreshes NVUNLOCK and SSDiag while retaining partitions, profiles and Ventoy.
- `.\NVUNLOCK-USB.ps1 new` **erases the entire selected USB stick**. Back up your files first.

Installed CLI · `.\nvunlock-cli.exe usb update` / `.\nvunlock-cli.exe usb new`. MCP uses `studio_usb` with local confirmation in a paired Studio session.

Run these separately in PowerShell from the installation folder. The second command starts the app’s stdio MCP server.

```powershell
& ".\nvunlock-cli.exe" commands
& ".\nvunlock-cli.exe" mcp
```

## Debian

Mount both Ventoy and NVUNLOCK. Run `nvunlock usb audit /media/name/NVUNLOCK` and then `nvunlock usb update /media/name/NVUNLOCK` with your mount path. The update replaces a recognized earlier EFI loader with 2.3.0-rc7 after local confirmation. MCP offers `usb_audit` and `usb_update`. Create new sticks on Windows.

```sh
sudo apt install ./NVUNLOCKwVENTOY-0.79.1.deb
nvunlock commands
nvunlock mcp
```

<details>
<summary>Install or update from the CLI or an MCP client</summary>

From the download folder, review the plan for an empty destination.

```powershell
$setup = ".\NVUNLOCKwVENTOY-0.79.1-x64.exe"
$ziel = "$env:LOCALAPPDATA\Programs\NVUNLOCKwVENTOY"
$env:SHAREDSETUP_REPORT = "$env:TEMP\nv-plan.txt"
Start-Process $setup -Wait -ArgumentList "--plan install `"$ziel`" --no-network"
Get-Content $env:SHAREDSETUP_REPORT
```

Run the next command only after reviewing the plan and accepting the licenses shown in the wizard.

```powershell
Start-Process $setup -Wait -PassThru -ArgumentList "--apply install `"$ziel`" --confirm --accept --no-network"
```

To update, use the registered directory and replace `install` with `update` in both commands. For MCP, launch the downloaded installer with `--setup-mcp`. `setup_plan` identifies the operation. `setup_install` / `setup_update` apply it after local review and confirmation.

</details>

<details>
<summary>GPU BIOS Rescue</summary>

On prepared drives, press 9 in the Ventoy F6 menu to open recovery. WinPE must still boot, detect the card and find the registered original BIOS. The key alone never flashes a card. Physical recovery is unverified.

[Recovery](docs/RECOVERY.md) · [GPU app settings](docs/GPU-MODS.md)

</details>

<details>
<summary>Source and packaging</summary>

Every Windows release must be an installable SharedSetup EXE. Validate the desktop, CLI, MCP and runtime files against the pinned [SharedSetup catalog](https://github.com/oktay-du/SharedSetup/tree/fa5fb37b516e22ccc8295265cbfc7be0e0c46109/catalog). The Debian builder reads the same repository using `SHAREDSETUP_COMMIT=fa5fb37b516e22ccc8295265cbfc7be0e0c46109`.

[Download Start.ps1 · 0.79.1](Start.ps1) · Source checkout only

SHA-256 `CC89974E3E2D47EA43A4F65B50445230D3A2B928A76FA456384DDB36758E7512`

</details>

[License](LICENSE) · [Issues](https://github.com/oktay-du/NVUNLOCKwVENTOY/issues) · [Security](https://github.com/oktay-du/NVUNLOCKwVENTOY/security/policy)
