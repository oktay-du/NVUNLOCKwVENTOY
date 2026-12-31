# Laptop Performance for Windows 11

Open Start.cmd with PowerShell 7 available. Review current values, select individual changes and apply only the settings you understand. Opening the window leaves settings unchanged. See [the 44 options](OPTIONS.md) and [sources and limits](SOURCES.md).

## Windows settings

Game Mode, windowed games, hardware scheduling, foreground priority and cache size can be adjusted separately. Some changes require signing out or restarting. This app will not restart the PC automatically. Performance varies by device and workload.

Select the same entries and use Restore to undo backed-up settings. Clearing a checkbox alone leaves the current value in place. Backups are stored locally in the Software\LaptopPerformanceLocal registry branch under HKCU or HKLM. System changes require administrator access. Cancelling an elevation request can leave earlier user-level changes applied.

## GPU and CPU

RTD changes runtime power management on a single identified NVIDIA adapter. Disabling runtime power management can increase battery use. Check the active driver and GPU before applying a preset. Compare BAR1 with VRAM and inspect CPU-visible memory when Vulkan tools are available.

Process profiles affect running programs. Console options apply to child processes. Use AC power and keep the session window open. Press Q to end a session. If you force the window closed, a temporary setting can remain until the affected process exits. These profiles do not start mining software.

## Services and storage

Inspect the service list and preview Nahimic components before any removal. Full removal can permanently delete programs and settings. Only supported drivers are exported. SSD inspection is read-only. ReTrim is a separate manual action. NekoDrop diagnostics run on request.

## PowerShell examples

~~~powershell
.\Performance.ps1 -Action Status
.\Performance.ps1 -Action Apply -Options "Game,Window"
.\Performance.ps1 -Action Restore -Options "Game,Window"
~~~

Pass multiple options as one quoted comma-separated string.
