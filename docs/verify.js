"use strict";

// Release hashes are pinned when publishing. The browser never sends the selected file.
const releases = new Map([
  [
    "NVUNLOCKwVENTOY-0.80.0-x64.exe",
    {
      "bytes": 86985287,
      "sha256": "9379aef275551cb2d6efbcd5437929e7cea8e861e8847efdf875d83c55cb94ac"
    }
  ],
  [
    "NVUNLOCKwVENTOY-0.80.0.deb",
    {
      "bytes": 405336,
      "sha256": "08172f2a039a64f8b40738cc0f18a555aef367dfed0c84cb771b71f3f84964b8"
    }
  ],
  [
    "NVUNLOCK-USB.ps1",
    {
      "bytes": 5072,
      "sha256": "f902c03ad3f2980a0296dda40c48e69c4cae6e802af10d1b76a532eea4045d14"
    }
  ],
  [
    "NOTICES.txt",
    {
      "bytes": 128735,
      "sha256": "1d9d40b7c062ba101930f5ed04706309f323425edb7b49e5ecd87ed1f4ef9c63"
    }
  ],
  [
    "SHA256SUMS.txt",
    {
      "bytes": 351,
      "sha256": "c6e0f597e17f1839555403bd258489f562e6f55eb1c8ea05c1177dfec59bbc02"
    }
  ]
]);

const picker = document.querySelector("#package-file");
const message = document.querySelector("#verification");
const version = document.querySelector("#verification-version").textContent;
let sequence = 0;

function report(state, text) {
  message.dataset.state = state;
  message.textContent = text;
}

async function verifyPackage(file) {
  const current = ++sequence;
  if (!file) {
    report("idle", "Wähle die heruntergeladene Datei.");
    return;
  }

  // Bound memory usage and avoid reading unrelated files.
  const matches = [...releases].filter(([, info]) => info.bytes === file.size);
  if (!matches.length) {
    report("error", "Die Größe passt zu keiner Datei dieser Version. Prüfe die Version und lade die Datei erneut herunter.");
    return;
  }

  report("busy", "SHA-256 wird auf diesem Gerät berechnet …");
  try {
    const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    const hex = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
    if (current !== sequence) return;

    const matched = matches.find(([, info]) => info.sha256 === hex);
    if (!matched) {
      report("error", "Die Prüfsumme stimmt nicht überein. Führe die Datei nicht aus. Lade sie erneut von GitHub herunter.");
      return;
    }
    const [name] = matched;
    const renamed = name === file.name ? "" : " Die Datei wurde umbenannt.";
    report("success", "Bestätigt für " + version + " · " + name + "." + renamed + "\nSHA-256  " + hex);
  } catch {
    if (current === sequence) {
      report("error", "Der Browser konnte die Datei nicht lesen. Vergleiche die Prüfsumme manuell.");
    }
  }
}

if (window.isSecureContext && window.crypto?.subtle && window.File?.prototype?.arrayBuffer) {
  picker.disabled = false;
  picker.addEventListener("change", () => verifyPackage(picker.files[0]));
  report("idle", "Die Prüfung läuft lokal im Browser. Die Datei bleibt auf deinem Gerät.");
}
