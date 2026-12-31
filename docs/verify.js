"use strict";

// Release hashes are pinned when publishing. The browser never sends the selected file.
const releases = new Map([
  ["LICENSE.txt", {"bytes": 4563, "sha256": "c0ea4a896d2c8c394b29f9427589996db826cd501c512279ff0ed3ef48fabbe5"}],
  ["nvunlock-cli.exe", {"bytes": 15498247, "sha256": "9ca45e70897e33fd13a43b7b12592f33ab5d0940c2f6f23e92071bec839c909d"}],
  ["nvunlock.ps1", {"bytes": 948, "sha256": "6754b2c78e91183cdda96488a6d0e026674346652d7bf62143cae22b65655d78"}],
  ["NVUNLOCKwVENTOY-0.78.7-Linux.tar.gz", {"bytes": 2563722, "sha256": "231dd6eeab4b034e2168d3f6eda4954c799ee8864b59920a5765ce81686a97d3"}],
  ["NVUNLOCKwVENTOY-0.78.7-PowerShell.zip", {"bytes": 2796453, "sha256": "b5a318503dba3bf2260c9f887a9f44fa9bf05be7555777a89d8e8f29f565caf0"}],
  ["NVUNLOCKwVENTOY-0.78.7-Windows-x64.zip", {"bytes": 32821205, "sha256": "208054b3aa6d61b7ea17294005068910faed7878895c0ffc6248a63ed5b59cb3"}],
  ["NVUNLOCKwVENTOY-0.78.7-x64.exe", {"bytes": 15476592, "sha256": "5e5cfa76c788d4b8fe1b9b5a430e733e518e96fa819ad518318ae1d84ae06a7c"}],
  ["NVUNLOCKwVENTOY-0.78.7.deb", {"bytes": 302666, "sha256": "7dbff645deb088b80404a9ac4a9970895d455033c881a6fc57f35b429fc363f6"}],
  ["SHA256SUMS.txt", {"bytes": 831, "sha256": "568fd3565b22d89e9bf78f8b189af44387aa391aa7674a5afedca91364d43dff"}],
  ["THIRD-PARTY-NOTICES.txt", {"bytes": 113833, "sha256": "a4a805dd62ae74aff944ed9a26697bbe7765cd9eacf9a2cc72f043f0b456beab"}]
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
    report("idle", "Choose an unmodified download to start.");
    return;
  }

  // Bound memory usage and avoid reading unrelated files.
  const matches = [...releases].filter(([, info]) => info.bytes === file.size);
  if (!matches.length) {
    report("error", "No match. The file size differs from every download in this release. Check the version and download again before running it.");
    return;
  }

  report("busy", "Computing SHA-256 on this device…");
  try {
    const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    const hex = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
    if (current !== sequence) return;

    const matched = matches.find(([, info]) => info.sha256 === hex);
    if (!matched) {
      report("error", "Checksum mismatch. Do not run the file. Download a fresh copy from the release page.");
      return;
    }
    const [name] = matched;
    const renamed = name === file.name ? "" : " The file was renamed.";
    report("success", "Match for " + version + " · " + name + "." + renamed + "\nSHA-256  " + hex);
  } catch {
    if (current === sequence) {
      report("error", "The browser could not read this file. Try again or compare the SHA-256 value manually.");
    }
  }
}

if (window.isSecureContext && window.crypto?.subtle && window.File?.prototype?.arrayBuffer) {
  picker.disabled = false;
  picker.addEventListener("change", () => verifyPackage(picker.files[0]));
  report("idle", "Ready to compare the file size and SHA-256 digest.");
}
