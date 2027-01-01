"use strict";

// Release hashes are pinned when publishing. The browser never sends the selected file.
const releases = new Map([
  ["LICENSE.txt", {"bytes": 4563, "sha256": "c0ea4a896d2c8c394b29f9427589996db826cd501c512279ff0ed3ef48fabbe5"}],
  ["nvunlock-cli.exe", {"bytes": 16786040, "sha256": "893330750bc2e493d8c1d08ea22ac501475e63e389118d8d98aad9be044dc365"}],
  ["nvunlock.ps1", {"bytes": 948, "sha256": "6754b2c78e91183cdda96488a6d0e026674346652d7bf62143cae22b65655d78"}],
  ["NVUNLOCKwVENTOY-0.79.0-Linux.tar.gz", {"bytes": 639188, "sha256": "09dd25678a3712c37b2385998db86719c256df23c721c863d9fc34cc16017a4b"}],
  ["NVUNLOCKwVENTOY-0.79.0-PowerShell.zip", {"bytes": 783370, "sha256": "74a09065b0428a6ece7e9d901c822b83090f37c43edcbc52056f56eaa01704aa"}],
  ["NVUNLOCKwVENTOY-0.79.0-Windows-x64.zip", {"bytes": 33179421, "sha256": "f6440406124be758fa16a3490bb743578eb38f0d72e8e45c775a50e05022b04d"}],
  ["NVUNLOCKwVENTOY-0.79.0-x64.exe", {"bytes": 16760487, "sha256": "8d6a7627b24bdbf624c4a74a8593498f5902fa24270c991f58484e6e5b1f10e8"}],
  ["NVUNLOCKwVENTOY-0.79.0.deb", {"bytes": 400906, "sha256": "d208600f4d63d4a4b4b58a7ab88c9fcd06eeaa4dc98fd2032151b9d3d7de068d"}],
  ["THIRD-PARTY-NOTICES.txt", {"bytes": 38460, "sha256": "ba8bd02a3a05d1c2f264ae14ce3f6936e12bcbf5ff59794e6afb12dcb6b82c99"}],
  ["SHA256SUMS.txt", {"bytes": 831, "sha256": "22abb053f6f342797c9e81a62c9cdb969e46e651e46c9c0a91c1a5aa67a64417"}]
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
