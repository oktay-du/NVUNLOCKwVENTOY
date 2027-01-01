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

## Installing library components

Open **Mods → GPU mod library** and use **Tutorial steps** for workflows or **Installable only** for packages and settings. Add whole entries or select just the package, steps or profile. Open the queue, change priority with the arrows and optionally add app presets. Pick the target OS. Enable SSH and enter an already verified alias for another PC. Choose **Review in terminal**. Studio only sends built-in IDs and the priority mode. The target independently identifies its adapter and asks for approval.

Example commands for the CLI and the PowerShell wrapper:

    nvunlock mod-library Polaris --installable --system Windows
    nvunlock mod-plan amd-042,amd-044,dxvk-60 --vendor AMD --generation Polaris --system Linux
    nvunlock remote-manage my-linux-pc --system Linux --action install --selection amd-042:profile,amd-044:profile,dxvk-60 --mode fill
    nvunlock-cli.exe manage --action install --selection amd-008,bios-001

**Fill** gives earlier settings priority. **Chain** uses the last conflicting setting in the merged profile. The queue keeps unrelated settings, deduplicates packages and selects the first mutually exclusive controller in either mode. Components run in queue order and merged profiles commit last. Review any skipped entries, settings and paths on the target. The MCP tools mod_library and mod_plan provide read-only lookup and planning.

- WinGet and APT use exact named packages. APT needs configured repositories and administrator access for installation. Flatpak uses the target user's existing Flathub remote. Some tools require extra repositories or runtime components. No repositories are added. Python components require a working external Python with venv and binary wheels. They use separate job environments and may need several GiB.
- Portable applications and SDK components go into the target user's .nvunlock/apps folder. A portable install does not launch the program, inject game files or enable services. The Polaris and Hawaii tool archives use fingerprints recorded from the upstream release assets. The other release binaries use upstream digests. Vendor licenses apply.
- Profile settings are merged into the selected application folder with backups in the job directory. Use a suitable folder for each application. Launch options are saved as a separate text file. Inspect progress.json after a failed step. Native package installs remain in place until removed with the appropriate package manager.
- An entry may install a supporting tool only. Check the displayed component names. Editing guides operate on separate offline copies. The editor installation workflow never writes firmware.

For RX 470, 480, 570 and 580 models, look up bios-001 through bios-003 in the library. Windows installs the portable Polaris BIOS Editor. Linux prepares Mono and Windows Forms via APT. Open the editor in a graphical session with mono PolarisBiosEditor.exe. The SSH installer never starts the editor. Use the Guide button to review each procedure before working with ROM copies.

## Tutorial queue

The [entry review](Library-review.md) covers the 278 previously unassigned entries. The full library contains 244 entries with component recipes and 265 with steps. They overlap. A total of 454 distinct entries can be queued on at least one platform. Use the same version of the target CLI on both machines.

    nvunlock mod-plan bios-001,bios-002 --system Windows --vendor AMD --generation Polaris
    nvunlock remote-manage my-linux-pc --system Linux --action install --selection amd-115,amd-065:steps

- **all** schedules the available components and then the operation or manual checkpoint. **package** only prepares the tool. **steps** uses the existing target environment. Prerequisites such as a driver, running desktop session or working command on PATH may still be required. Each operation has its own folder under the target job. Driver inventory, encoder tests, generated project fragments and firmware backups each describe just that operation. Settings in another application may still require manual work.
- **Studio** shows a scrollable instruction window. Select the original BIOS when requested. Supported desktop editors open after selection. Use **Copy working path** in the editor's Open dialog if needed. For other applications use **Open application** and choose a trusted local executable. Save the edited copy separately, exit the editor, select the saved file and choose **Done and continue**. **Previous ROM** copies the last completed candidate in this job. MPT exports are recorded separately. File length, identity and differences are checked for BIOS edits. Verify the board, memory and values independently. No tutorial writes GPU firmware.
- **SSH** uses the interactive target terminal without a remote Studio session. Enter absolute paths on that computer. P accepts a previous candidate when offered. Use a graphical session or SFTP for manual editor work and provide the saved path on the target. D confirms completion, S skips, R retries after errors and an empty response cancels at checkpoints. Files stay on the target unless you transfer them yourself.
- **Continue anyway** skips the current step and dependent operations. The queue continues with independent entries. Already installed packages and partial third-party changes can remain. Check before using **Retry**. A reduced profile needs its own approval. A changed device, lost session or cancelled approval stops the queue. Inspect progress.json for successful operations, manual confirmations, errors and skips. A skipped step is never recorded as an installed mod.

## GPU firmware

The **bios** workflow requires administrative privileges and exactly one identifiable AMD or NVIDIA display adapter. An Intel integrated GPU may also be present. Multiple vendor-tool indices are ambiguous, so multi-card flashing stays unavailable. No vendor utility, firmware or personal backup is included.

On Windows, use the verified utility from the Studio flash tool cache. On Linux supply the reviewed native executable at `~/.nvunlock/tools/nvflash` or `~/.nvunlock/tools/amdvbflash` and its adjacent `.sha256` file. Confirm the utility version supports the displayed operation on the exact board before proceeding. Physical GPU behavior has not been tested in this preview.

Choose a backup, an original registered in the target account's rescue library, or a reviewed image in `~/.nvunlock/images`. Use the board key shown on screen as the file stem, with `.rom` and `.sha256` extensions. Each checksum file must contain only the 64 hexadecimal digits of an independently checked SHA-256 digest. The hash and PCI header do not prove board, memory or subsystem compatibility.

The utility first saves a local backup. A separate confirmation is required to write. Press Enter at that prompt to retain only the backup. A successful write is followed by a second read and a byte-level digest comparison. A failed write or readback requires local inspection. There is no automatic retry or recovery. Use stable power and keep an independent local recovery path available. A lost SSH session during writing can leave the card unusable.
