"use strict";

// Release hashes are pinned when publishing. The browser never sends the selected file.
const releases = new Map([
  ["LICENSE.txt", {"bytes": 4563, "sha256": "c0ea4a896d2c8c394b29f9427589996db826cd501c512279ff0ed3ef48fabbe5"}],
  ["nvunlock-cli.exe", {"bytes": 15498039, "sha256": "01ce5fc8d437d6a4d93f80865ccefc98feb52679e3d269b04e5215a0a1ea1ab6"}],
  ["nvunlock.ps1", {"bytes": 948, "sha256": "6754b2c78e91183cdda96488a6d0e026674346652d7bf62143cae22b65655d78"}],
  ["NVUNLOCKwVENTOY-0.78.8-Linux.tar.gz", {"bytes": 2564015, "sha256": "de1d3c9e984239d72e2f010fbfc6e6e52d81d0a4336bd2008fbf5dafff48bab4"}],
  ["NVUNLOCKwVENTOY-0.78.8-PowerShell.zip", {"bytes": 2797719, "sha256": "a3b5a85a935517f45adaf0070dd3e9cfb9efe159aadb8d1f98bb9456e8c50e95"}],
  ["NVUNLOCKwVENTOY-0.78.8-Windows-x64.zip", {"bytes": 32823409, "sha256": "6cae4b4413c68a09a67bcb739355c25fe35b78f6424bbc339f7c5ac17beb2116"}],
  ["NVUNLOCKwVENTOY-0.78.8-x64.exe", {"bytes": 15477851, "sha256": "43b59ab7f17f9657882394f29dde5c5d286444226bc3e4c3a93cb49ed1bae778"}],
  ["NVUNLOCKwVENTOY-0.78.8.deb", {"bytes": 302822, "sha256": "81c92cd3d4799b126967f97d0d12ceccee4a82b95d2046adc59a49f72dad6f8a"}],
  ["SHA256SUMS.txt", {"bytes": 831, "sha256": "66d95a335de967b28cd9d3acf95933204db28694718b32d36db748d92e094b23"}],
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
