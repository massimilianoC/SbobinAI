# Install, move and remove the desktop package

**Status (2026-12-28):** preview. The macOS package was checked from install to uninstall
without a window; see [verification](verification.md#desktop-package-for-20261228-2026-12-28).
The Windows package was checked the same way on one Windows 11 virtual machine without a
graphics card. It also supports NVIDIA cards (CUDA) and AMD and Intel graphics (Vulkan), which
are not tested yet with the package:
[what was tested](../README.md#windows-graphics-cards).

## Install on macOS (Apple Silicon, macOS 14 or later)

1. Download the `.dmg` from the
   [releases page](https://github.com/massimilianoC/SbobinAI/releases) of this repository, open
   it, then open SbobinAI. macOS blocks it the first time: see
   [the macOS warning](#the-macos-warning).
2. Setup checks the computer and selects the recommended model:

   | Model | Download | For |
   | --- | --- | --- |
   | Quality (1.7B) | about 2.8 GB | Better text; Apple graphics with 16 GB or a capable card |
   | Light (0.6B) | about 1 GB | Less memory or no graphics card; a few more mistakes |

   Before that, setup shows the license of SbobinAI in English, the text that applies, next to
   a summary in Italian; it continues only after **I accept the license**. The app asks again only when the text of the license changes.
3. Check the folder, sizes and licenses. **Download and install** is the consent: nothing is
   downloaded before that click. An interrupted download continues at the next start.
4. Setup checks every part and transcribes a short speech. **Open SbobinAI** starts the app and
   closes setup once the app is on the screen; **Close** only closes setup.

## The macOS warning

The app is not signed with an Apple developer certificate and not notarized, so Apple has not
checked it and macOS says that it cannot verify it. Continue only if the file comes from the
releases page of this repository.

1. Optional check: in Terminal run `shasum -a 256` followed by a space, drag the `.dmg` into
   the window and press Return. The result must be the one in `SHA256SUMS.txt` on the same
   releases page.
2. Open SbobinAI. In the warning choose **Done**, not *Move to Trash*.
3. Open System Settings, **Privacy & Security**, and scroll to *Security*. Beside the message
   about SbobinAI choose **Open Anyway**, then confirm with your password or Touch ID.
4. Open SbobinAI again if it did not start. The same steps may be needed once for the
   installed app and once for **Uninstall SbobinAI**.

Do not switch off Gatekeeper and do not use Terminal commands that remove its protection. On a
managed Mac the administrator may forbid this. If macOS says that the app *is damaged*,
download it again and repeat the check of step 1.

## Install on Windows (x64)

1. Download the `.zip` from the
   [releases page](https://github.com/massimilianoC/SbobinAI/releases) of this repository.
   Optional check: in PowerShell run `Get-FileHash` followed by the file name and compare the
   result with `SHA256SUMS.txt` on the same page.
2. Right click the file, **Extract All**. Do not start setup from inside the ZIP.
3. Open **Install SbobinAI**. The package is not signed: Windows may show *Windows protected
   your PC*. Continue only if the file comes from the releases page: **More info**, then
   **Run anyway**. Do not switch off SmartScreen or the antivirus.
4. Follow the same steps as on macOS.

Setup needs
two free Microsoft components and opens their official page when one is missing: the Edge
WebView2 Runtime, and the Visual C++ v14 Redistributable (X64), version 14.51 or later. The
second needs an administrator password. Start setup again after installing them.

## AI agents

Setup shows **Let my AI agents use SbobinAI** when it finds an agent, and the box is ticked:
untick it to leave the agents alone. It writes one file, `sbobinai/SKILL.md`, in the personal
skill folder of each agent found:

| Agent | Folder |
| --- | --- |
| Claude Code | `~/.claude/skills` |
| Codex and other agents that read the shared folder | `~/.agents/skills` |
| Google Antigravity | `~/.gemini/config/skills` |

The skill holds the full command of this installation, so nothing is added to `PATH`. After
moving the folder, run `sbobinai skills --install` from it (`sbobinai.cmd` on Windows). A
different skill with the same name is never overwritten. The uninstaller removes only the skill
of its own installation.

Agents that run on this computer and can start commands can use it; chats in a browser cannot.
The transcription stays local, but **a transcript that a cloud agent reads leaves the
computer**. The skill tells the agent to return the path and to open the text only on request.

## One folder

The default is `/Applications/SbobinAI`, or `~/Applications/SbobinAI` when the first needs a
password or holds something else. On Windows it is `%USERPROFILE%\SbobinAI`; an earlier
installation or data in `%LOCALAPPDATA%\Programs\SbobinAI` is continued there.

| Item | Content |
| --- | --- |
| `SbobinAI.app`, `Uninstall SbobinAI.app` | Program, private Python and FFmpeg |
| `sbobinai`, or `sbobinai.cmd` on Windows | The [command line](cli-reference.md), already configured |
| `data/input`, `data/processed` | Recordings waiting, and recordings already transcribed |
| `data/output`, `data/process` | Transcripts, and working files that allow resuming |
| `engine/` | Models, speech engine, speech detection |
| `settings/`, `cache/` | Choices, the accepted license (`license-accepted.json`), logs and temporary files |

**Open my recordings folder** in the app shows `data`. On macOS the install folder is private
to the user (mode 0700). The folder can be moved, also to another disk; the Desktop icon then
has to be made again. Setup refuses temporary folders, disk images, read-only disks and
folders of another account, and warns about folders that a cloud service may copy.

Outside the folder there are only the Desktop icon and what macOS keeps for every app with a
web view, under the names `io.github.massimilianoc.sbobinai` and `….uninstall`: `~/Library`
(WebKit, Caches, HTTPStorages, Preferences, Saved Application State) and the private cache
folder of the user. The uninstaller lists and removes them. macOS keeps some empty,
protected WebKit folders in its temporary area and its shared Metal cache. These names are
shared by all copies of the app on one account.

## Remove

Open **Uninstall SbobinAI**. It shows what goes, with sizes. Recordings and transcripts stay,
unless you tick the box and type `DELETE`; there is no copy in the Trash. It removes only what
setup recorded, never follows links, and names the files it leaves.

## Without a window

For tests and agents. `APP` is `SbobinAI.app/Contents/MacOS/SbobinAI`; the uninstaller is
`Uninstall SbobinAI.app/Contents/MacOS/Uninstall SbobinAI`.

| Command | Effect |
| --- | --- |
| `APP --install [--folder DIR] [--model quality\|light] [--shortcuts]` | Print the plan; add `--yes` to accept it and, the first time, `--accept-license` |
| `APP --show-license` | Print the license and its summary in Italian and English |
| `APP --repair --no-window --yes` | Check every file and download what is missing or damaged |
| `APP --cli run --language it` | Any `sbobinai` command with the private configuration |
| `… --uninstall --no-window [--yes]` | Print the plan, or remove; data stays |
| `… --uninstall --no-window --yes --delete-data --confirm DELETE` | Also delete the data |

`--allow-temporary` accepts a temporary folder, for tests only.

## Privacy

Transcription uses only this computer. Setup contacts the publishers of the listed files;
links open the browser when clicked. The official onnxruntime builds send usage events to
Microsoft by default; SbobinAI switches this off before the library loads. The package is
**not** an operating system sandbox and does not enforce offline use.

## Build

On a Mac with the Command Line Tools and Python 3.12 or later:

```bash
python3 packaging/build.py macos-arm64    # dist/SbobinAI-<version>-macos-arm64.dmg
python3 packaging/build.py windows-x64    # dist/SbobinAI-<version>-windows-x64.zip
```

Every part is pinned with its SHA-256 in `packaging/sources.json`. FFmpeg for macOS is built
from source with LGPL options and without network support.
