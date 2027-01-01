# Jarvis and MCP

The Windows CLI and Linux launcher provide the same 27 MCP tools in the development build (26 in release 0.78.8). Start the server with nvunlock-cli.exe --mcp, ./nvunlock mcp or pwsh -File ./nvunlock.ps1 mcp. Keep the stdio process running for paired sessions. Use the mcp-config command for the local client configuration. Tool names, JSON fields and responses use English regardless of the Studio language.

## Inspect the project

~~~text
nvunlock commands
nvunlock schema studio-usb
nvunlock gpu-config --dev 28A0
nvunlock diagnostic-history
nvunlock diagnostic-compare
~~~

History includes imported observations. The comparison groups confirmed boots by PC, GPU, driver and configuration. An MCP client can read these records. Do not share sensitive logs or recovery keys. The model commands send the text you supply to the local AI Suite service.

## Optional AI Suite 1.5.5 integration

This source integration requires the supported desktop build. Close AI Suite first. Keep the extracted project in its final location. The installer verifies two source files and backs them up before making changes. Adjust the example directories for your installation.

~~~powershell
python .\integrations\install_jarvis.py "C:\Apps\AI-Suite" "C:\Backups\Jarvis-1.5.5"
pwsh -NoProfile -File .\integrations\Start-Jarvis.ps1 -Suite "C:\Apps\AI-Suite" -Mode Status
pwsh -NoProfile -File .\integrations\Start-Jarvis.ps1 -Suite "C:\Apps\AI-Suite" -Mode Desktop
~~~

Use --remove with the same installer paths to restore the original files. After a Suite update, check compatibility before installing again. The integrated server prefixes tool names with nvunlock__. The standalone server does not use this prefix.

## Full control

**Pairing authorizes the client to erase the selected drive, change boot files and apply registry settings without further Studio prompts.** Only pair a local client you trust. Leave Full control off for planning. Firmware flashing stays in the manual menu.

1. Open Studio. Check the physical drive number and size.
2. In a local Jarvis conversation, enter /nvunlock pair. A persistent MCP client can use studio_pair instead.
3. In Settings, enable Full control and enter only the code from your own session within 120 seconds.
4. Check /nvunlock status and /nvunlock check before making any changes.
5. Use /nvunlock disconnect or switch Full control off to block new requests. Operations already in progress can finish.

The studio_usb operations have different effects. Check inspects the layout. Boot rewrites the menu and loader configuration. Update also writes profiles and packages. Recreate erases every partition. After an interruption, verify the actual drive state before trying again.

The optional /nvunlock ai command can plan up to five actions using the local orchestrator. For inspection, prefer explicit read-only commands.
