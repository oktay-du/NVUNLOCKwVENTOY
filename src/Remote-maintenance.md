# NVUNLOCK remote maintenance preview

Use an existing SSH account on a computer you administer. Check its host key independently before using **Verify SSH**. Put this preview's CLI on the target account's PATH. Windows needs the console executable `nvunlock-cli.exe`. The Debian package provides `nvunlock`. The target can run without Studio. The application does not enable a network listener, install a service, copy credentials or restart the PC.

From Studio, choose **Tools → Remote PCs & GPU tests → Manage via SSH**. Select the correct platform. From a console, replace the host alias in these examples with your own.

```text
nvunlock-cli.exe remote-manage my-windows-pc --system Windows --action history
nvunlock-cli.exe remote-manage my-linux-pc --system Linux --tmux
nvunlock manage
```

The PowerShell wrapper accepts the same arguments when placed beside the Windows CLI. The last command opens the menu on the current Linux machine. The Linux tmux option opens or resumes a single maintenance session for that login. An ordinary SSH connection can end in the middle of an operation. Never assume that a disconnected write has finished. Inspect the target and the local job record before considering another operation.

## Target menu

- **inventory** lists GPUs and drives on the target. **diagnose** reads Windows SSDiag results when available and lists detected Linux cards.
- **partition** requires an authorized administrator or root session. The Windows installer needs a supported NVIDIA GPU. It can initialize a disk with no partitions, keep a supported single GPT data partition using the existing Windows preservation workflow, or refresh the rc7 payload on an existing managed Ventoy-first installation. The preservation workflow keeps the start of P1 fixed. It can shrink NTFS at the end. Keep an independently verified backup. An empty partition table does not establish that a drive contains no recoverable data. On Linux this menu opens cfdisk only on an identifiable blank device. Review the device again before committing changes. The Linux editor does not deploy Ventoy.
- **mods** previews built-in application profiles in priority order. Select the target application's directory. Existing files with the listed names are backed up and replaced. A launch-options file is a suggestion for the launcher.
- **library** searches the bundled external references. The same search is available through `mod-library` and the read-only MCP tool `mod_library`. The provider determines support, licensing and distribution rights. A search match is not a compatibility check.
- **registry** previews Windows presets before approval. User settings affect the SSH account. Registry backups are kept on that account's Desktop.
- **scripts** lists previously reviewed local files in `~/.nvunlock/scripts`. Use UTF-8 PowerShell scripts on Windows and Bash scripts on Linux. Inspect their contents and fingerprint before approval. They run with the account's access rights.
- **history** shows the latest target-side jobs. Keep `~/.nvunlock/jobs` private. A job record contains the review, status and any related backups. The lock applies to this account. Avoid concurrent operations by other accounts or programs.

## GPU firmware

The **bios** workflow requires administrative privileges and exactly one identifiable AMD or NVIDIA display adapter. An Intel integrated GPU may also be present. Multiple vendor-tool indices are ambiguous, so multi-card flashing stays unavailable. No vendor utility, firmware or personal backup is included.

On Windows, use the verified utility from the Studio flash tool cache. On Linux supply the reviewed native executable at `~/.nvunlock/tools/nvflash` or `~/.nvunlock/tools/amdvbflash` and its adjacent `.sha256` file. Confirm the utility version supports the displayed operation on the exact board before proceeding. Physical GPU behavior has not been tested in this preview.

Choose a backup, an original registered in the target account's rescue library, or a reviewed image in `~/.nvunlock/images`. Use the board key shown on screen as the file stem, with `.rom` and `.sha256` extensions. Each checksum file must contain only the 64 hexadecimal digits of an independently checked SHA-256 digest. The hash and PCI header do not prove board, memory or subsystem compatibility.

The utility first saves a local backup. A separate confirmation is required to write. Press Enter at that prompt to retain only the backup. A successful write is followed by a second read and a byte-level digest comparison. A failed write or readback requires local inspection. There is no automatic retry or recovery. Use stable power and keep an independent local recovery path available. A lost SSH session during writing can leave the card unusable.
