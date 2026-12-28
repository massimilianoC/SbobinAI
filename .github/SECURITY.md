# Security policy

SbobinAI processes local files and talks to a local inference server
bound to the loopback interface. Please report vulnerabilities privately.

## Supported versions

Only the latest release receives fixes; see the
[release notes](../docs/releases/README.md). `sbobinai --version` prints the
installed release date.

## Reporting

Use GitHub's **private vulnerability reporting**: open the repository's
Security tab and choose "Report a vulnerability"
(<https://github.com/massimilianoC/SbobinAI/security/advisories/new>).
If you cannot use GitHub, write to <info@camillucci.com> with `[SECURITY] SbobinAI` at the
start of the subject. Do not open a public issue.

Include the affected version, a description, reproduction steps and the impact.
Please do not include private recordings or transcripts.

## Scope notes

- The llama.cpp adapter only accepts loopback server URLs by design, and never uses a proxy.
- A model server started by the app or with `--manage-server` accepts only requests with a
  key made for that run. A server you start yourself, and the shared Windows server of
  `scripts/start-llamacpp.ps1`, have no key: other programs on the computer can use them.
- The desktop packages are not signed by an identified publisher yet. Download them only from
  the releases page of this repository.
- Downloads happen only through explicit setup commands and are verified by SHA-256.
- Media, transcripts and logs stay in local, git-ignored folders.
- Problems in llama.cpp, FFmpeg, ONNX Runtime or the web view belong to those projects. Tell
  us too when a version that SbobinAI installs is affected.
