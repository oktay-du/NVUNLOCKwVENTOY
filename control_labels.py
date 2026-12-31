"""Labels used only in the Studio pairing dialog."""
from ui_language import tr

EN = dict(
    label="Full control", offline="Off", online="Connected", no_usb="No USB selected",
    error="Pairing failed. Request a new code.",
    prompt="Enter the code from your own Jarvis or MCP session only.\n"
           "The AI can change profiles, boot files and the Windows registry and erase the entire "
           "selected disk without further prompts.\nUSB: {}\n"
           "Turning this off blocks new requests. Work in progress can finish.",
)
CONTROL_TEXT = {name: tr(message) for name, message in EN.items()}
