# SbobinAI

<p align="center"><img src="docs/brand/sbobina.svg" width="420" alt="Sbobina, the SbobinAI mascot: a snake made of cassette tape"></p>

## Download

| Your computer | Download | Then |
| --- | --- | --- |
| **Windows 11**, 64-bit | **[SbobinAI for Windows (.zip, 55 MB)](https://github.com/massimilianoC/SbobinAI/releases/download/2026.12.28-feature/SbobinAI-2026.12.28-windows-x64.zip)** | Extract the whole ZIP and open **Install SbobinAI**. [Guide](docs/installer.md#install-on-windows-x64) |
| **Mac** with Apple Silicon (M1 or later), macOS 14 or later | **[SbobinAI for Mac (.dmg, 82 MB)](https://github.com/massimilianoC/SbobinAI/releases/download/2026.12.28-feature/SbobinAI-2026.12.28-macos-arm64.dmg)** | Open it and start **SbobinAI**. macOS blocks it the first time: [what to do](docs/installer.md#the-macos-warning) |

Setup then downloads the speech model: about 1 GB (light) or 2.8 GB (quality), and about
575 MB more for an NVIDIA card.

**On Windows it uses your graphics card**: CUDA for NVIDIA, Vulkan for AMD and Intel, and the
processor when there is no usable card. See [what was tested](#windows-graphics-cards).

The packages are not signed with a paid certificate, so Windows may warn as well. The other files of the
[latest release](https://github.com/massimilianoC/SbobinAI/releases/latest) are not needed to
use SbobinAI: they are sources and checksums. Linux, or from the source: [Quick start](#quick-start).

> **Status: source available, alpha. Expect changes.** The most tested path is
> **Windows 11 + an NVIDIA GPU (CUDA)**. **macOS on Apple Silicon (Metal)** is beta;
> Linux was tried on one machine with an NVIDIA card; AMD and Intel GPUs are untested.
> A [desktop package](docs/installer.md)
> with guided setup exists for Apple Silicon and Windows; one Python command also sets
> everything up from the source. Details in [Support status](#support-status).
> Free for personal, nonprofit, school and government use; commercial use needs a
> [commercial license](#license).
>
> **Latest release: [2026.12.28-feature](docs/releases/2026.12.28-feature.md)**: desktop packages
> for Apple Silicon and Windows, security fixes and a new license. Updating is recommended. See
> [What's new](#whats-new).

![SbobinAI desktop preview: results screen of a real run, with the verified files](docs/images/step-5-results.png)

| | |
| --- | --- |
| ![Step 1: the recording in the input queue](docs/images/step-1-recording.png)<br>**1. Pick a recording** from the queue. | ![Step 3: waveform, interval and grouped outputs](docs/images/step-3-selection.png)<br>**3. Choose the interval and the outputs**, with an automatic waveform. |
| ![Step 4: live progress while transcribing](docs/images/step-4-progress.png)<br>**4. Follow the progress**: chunks, speed, CPU, GPU, VRAM and RAM. | ![Step 6: review with subtitles](docs/images/step-6-review.png)<br>**6. Review with subtitles** (optional). Transcript text and parts of the video picture are blurred here. |

<sub>Screenshots of the Windows desktop preview from one real run (a 17-minute recording, NVIDIA GPU). The recording itself is private and not published.</sub>

*From the Italian* sbobinare *— to transcribe a recorded lecture or meeting.*

Local, private transcription of long audio and video recordings on your own
computer, on an NVIDIA GPU or Apple Silicon (with automatic slower fallbacks). Drop a
file into a folder, run one command, get a clean transcript (TXT, Markdown, SRT,
VTT, JSON) plus a readable run report.

- **Accurate on long recordings.** Speech is detected with Silero VAD and cut at
  natural pauses into chunks of at most 15 seconds; silence never reaches the
  model, so it cannot invent text there.
- **Fast and light.** Default model: [Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B)
  (Q8_0 GGUF) on a local [llama.cpp](https://github.com/ggml-org/llama.cpp)
  server. A 2-hour talk took about 4–5 minutes on a recent NVIDIA GPU and about 4 on
  an Apple M4 Max, with about 4 GB of GPU memory (one measurement each).
- **Desktop app (preview).** A guided window: pick a recording, set language and
  context, trim the interval on a waveform, choose the outputs (text, subtitles, JSON,
  reports, MP3 or FLAC, an optional 720p MP4 preview), and follow the run on a live map
  of the recording: measured progress while the audio is prepared, then every chunk
  as it is cut and transcribed, the latest lines, CPU, GPU, VRAM and RAM cards and a
  "last update" heartbeat. Review the result with subtitles. See
  [Transcribe a file](#transcribe-a-file).
- **Robust.** Looping or unusable model answers are retried with a fallback
  ladder; a chunk that still fails is reported as a gap instead of stopping the job.
  Interrupted jobs resume.
- **Versioned and traceable.** Each input gets its own folder; each run with
  different settings becomes a separate version with model, settings, timings,
  completion and an (uncalibrated) confidence score.
- **Private.** Everything runs locally. No cloud API, no account, no telemetry.

## Measured speed: Apple GPU and CPU only

The same recording of 56 min 51 s, 293 of 293 chunks transcribed in both runs, no retries.
Times come from the `report.json` of each run.

| | Apple GPU (Metal) | CPU only |
| --- | --- | --- |
| Computer | Apple M4 Max, 36 GB, macOS 27 | Windows 11 virtual machine, 8 cores of a Ryzen 9 3900X, 16 GB, no graphics card |
| Model | Quality, Qwen3-ASR 1.7B Q8 | Light, Qwen3-ASR 0.6B Q8 |
| Audio preparation and speech detection | 9.7 s | 24.5 s |
| Transcription | 2 min 11 s | 10 min 5 s |
| **Total** | **2 min 21 s** | **10 min 29 s** |
| **Speed** | **24x real time** | **5.4x real time** |
| One hour of audio, at the same speed | about 2 min 30 s | about 11 min |

One run each (23 and 28 December 2026). The start of the model is not included. The models
are different, each the one that setup recommends for that computer, so this does not compare
the two chips. Accuracy was not measured: there is no reference text for this recording.

<details>
<summary>Figures from the two <code>report.json</code> files</summary>

```json
[
  {
    "backend": "metal", "device_name": "Apple M4 Max", "model": "qwen3-asr-1.7b-q8",
    "analysed_audio_seconds": 3411.243, "audio_seconds_sent": 3274.952,
    "chunks_ok": 293, "chunks_failed": 0, "splits_used": 0,
    "stages_seconds": {"audio_extraction": 1.19, "speech_detection": 8.452, "preparation": 9.719, "inference": 131.191, "export": 0.013},
    "real_time_factor": 0.0382
  },
  {
    "backend": "cpu", "threads": 8, "model": "qwen3-asr-0.6b-q8",
    "analysed_audio_seconds": 3411.243, "audio_seconds_sent": 3274.952,
    "chunks_ok": 293, "chunks_failed": 0, "splits_used": 0,
    "stages_seconds": {"audio_extraction": 3.117, "speech_detection": 20.778, "preparation": 24.508, "inference": 604.599, "export": 0.09},
    "real_time_factor": 0.1751
  }
]
```

`real_time_factor` covers the transcription alone. More runs, also on NVIDIA:
[verification](docs/verification.md) and
[multiplatform porting](docs/multiplatform-porting.md).

</details>

### Windows graphics cards

SbobinAI was born on Windows with an NVIDIA card. The table above shows a computer **without**
one, the slowest case. The desktop package chooses the engine by itself:

| Computer | Engine | From the source | With the desktop package |
| --- | --- | --- | --- |
| NVIDIA card | CUDA | **Tested**: a 2-hour recording in about 4–5 min, 26x real time on speech | Supported, **not tested yet** |
| AMD or Intel graphics | Vulkan | Supported; tested only on an NVIDIA card (14x), never on AMD or Intel | Supported, **not tested yet** |
| No usable card | CPU | **Tested**: 2.9x with the quality model, 12 threads | **Tested**: 5.4x with the light model, 8 cores |

The figures from the source are for the quality model on one desktop computer with a 16 GB
NVIDIA card, October 2026: [measurements](docs/multiplatform-porting.md#measured-evidence).

**Older cards and drivers:** the CUDA 13.4 engine needs a recent NVIDIA driver and an RTX 20,
GTX 16 or later card. It is not built for the GTX 10 series and earlier.

On Linux, from the source, both engines transcribed the same 18-minute public domain recording
on an RTX 2080 SUPER (28 December 2026, quality model, 84 of 84 chunks):

| Engine | Total | Speed |
| --- | --- | --- |
| Vulkan (installed by `setup`) | 1 min 15 s | 14.5x real time |
| CUDA 12.8 (installed by hand) | 1 min 27 s | 12.6x real time |

Details and limits: [verification](docs/verification.md#linux-with-an-nvidia-card-2026-12-28). If
you use the package with a graphics card, tell us how it went in an
[issue](https://github.com/massimilianoC/SbobinAI/issues), without private recordings or text.

## Quick start

**macOS on Apple Silicon** (about 2.8 GB of downloads, asked first):

```sh
git clone https://github.com/massimilianoC/SbobinAI.git && cd SbobinAI
python3 sbobinai.py
```

It installs what is missing and starts a guided transcription; put recordings in the
`input` folder it creates. For the desktop app use `python3 sbobinai.py desktop`. Details
in [Installation](#installation).

**Windows + NVIDIA GPU** (about 4 GB of downloads), either way:

- **Let an AI coding agent do it.** Install [Claude Code](https://claude.com/claude-code)
  (or another coding agent that can run commands), open a terminal in an empty
  folder, start it (`claude`) and paste (on a Mac, name a folder there instead of
  `D:\ai-models`):

  ```text
  Clone https://github.com/massimilianoC/SbobinAI and install it on this PC by
  following its README.md and AGENTS.md. Put the models in D:\ai-models (ask me
  if that drive does not exist). Show me the download sizes and ask before
  downloading. When done, run doctor and a 2-minute test on a file I put in the
  input folder, then explain how to use it.
  ```

  The repository's [`AGENTS.md`](AGENTS.md) tells the agent the project rules
  (models outside the system drive, downloads only through the pinned `setup`,
  private files never committed). Check its commands before approving them.
- **Do it yourself** with the commands in [Installation](#installation-windows--nvidia).

**Transcribe on Windows:** copy a recording into `input`, double-click `scripts\transcribe.cmd`,
answer the questions, read the result in `output\<file>-<id>\<version>\transcript.txt`.
For a quick check on a long file, run `.\scripts\transcribe.cmd -MaxDuration 120 -NoArchive -Label quick`
(first 2 minutes only, the file stays in `input`).

## Contents

- [Quick start](#quick-start)
- [What's new](#whats-new)
- [How it works](#how-it-works)
- [Support status](#support-status)
- [Requirements](#requirements)
- [Installation](#installation)
- [Installation (Windows + NVIDIA)](#installation-windows--nvidia)
- [Transcribe a file](#transcribe-a-file)
- [Where the results are](#where-the-results-are)
- [Configuration](#configuration)
- [Command-line reference](#command-line-reference)
- [Troubleshooting](#troubleshooting)
- [For AI coding agents](#for-ai-coding-agents)
- [Repository layout](#repository-layout)
- [Documentation](#documentation)
- [Releases and versioning](#releases-and-versioning)
- [Development](#development)
- [License](#license)

## What's new

**[2026.12.28-feature](docs/releases/2026.12.28-feature.md)** (update recommended for everyone)

- **Desktop packages for Apple Silicon and Windows**: one folder, guided setup, repair and uninstaller.
- **I'm in a hurry**: one button transcribes everything and opens the results folder.
- **Ready for AI agents**: a skill for Claude Code, Codex and Google Antigravity, installed by
  setup or with `sbobinai skills --install`.
- **Security fixes** for the connection to the local model, media files and downloads.
- **New license**: PolyForm Noncommercial 1.0.0, from this release. See [License](#license).
- A light model for computers with less memory, and subtitle density in the review step.

**[2026.12.23-feature](docs/releases/2026.12.23-feature.md)**

- **macOS on Apple Silicon** through llama.cpp Metal, for the command line and the
  desktop app (beta).
- **One entry point for every system**, `sbobinai.py`: it installs what is missing,
  creates the folders, checks the result and starts a guided run or the desktop app.
- `--manage-server` starts the model for `run`, `watch`, `wizard` and `doctor`, so
  macOS and Linux no longer need the PowerShell launchers.

**[2026.11.16-critical](docs/releases/2026.11.16-critical.md)** (update recommended
for desktop users)

- The desktop app starts the model server by itself without hanging; before, a cold
  start could wait forever on "Starting the model".
- A live map of the recording: speech-probability curve, chunk cuts and the state of
  every chunk while it is transcribed, plus the latest transcribed lines.
- Measured progress for audio extraction, speech detection and chunk cutting, and a
  heartbeat that turns red when nothing has progressed for 45 seconds.
- Closing the window during a run asks first; *Stop and close* keeps the completed
  chunks, and a new run with the same settings resumes from there.

Earlier releases: [all release notes](docs/releases/README.md) ·
[full changelog](docs/CHANGELOG.md).

## How it works

```text
input/<file>  ->  FFmpeg (16 kHz mono)  ->  Silero VAD (CPU): speech chunks <= 15 s
              ->  llama.cpp server (CUDA, Metal, ...) + Qwen3-ASR, one or two chunks at a time
              ->  output/<source>/<version>/ transcript.* + report.json + run-report.md
              ->  input file archived to processed/<source>/
```

The Python application uses only the standard library at its core (VAD needs
`onnxruntime` and `numpy`). FFmpeg and llama.cpp run as separate programs.

## Support status

What has actually been run on real recordings, and what has not. Automated
tests (no model, no GPU) run on Windows, Linux and macOS with Python 3.11 and 3.14; this table is about real use.

| Level | Meaning |
| --- | --- |
| **Verified** | Verified end to end on real recordings with the production pipeline, on one machine. The most dependable path today; the project is still alpha. |
| **Beta** | Works in real runs, but tested on one machine or on short samples only. Expect rough edges; reports welcome. |
| **Untested** | Should work by design, never run for real. Try it at your own risk and please report. |
| **Planned** | Not implemented. |

| Area | Level | Evidence and limits |
| --- | --- | --- |
| Windows 11 + NVIDIA GPU (CUDA), Qwen3-ASR-1.7B Q8_0 | **Verified** | Full 2-hour recording, 581/581 chunks in about 4–5 min on one desktop NVIDIA GPU (~4 GB VRAM; one measurement, varies by hardware). This is the most thoroughly tested setup. |
| Silero VAD segmentation, recovery ladder, resume, `incomplete` status | **Verified** | Exercised on the full recording, including interrupted and resumed jobs. |
| `scripts\transcribe.cmd` wizard, `scripts\transcribe-batch.cmd`, `run`, live console | **Verified** | Used for all real runs. |
| `after_success` = `keep-audio` / `delete-all` (delete the original after success) | **Beta** | Covered by automated tests (the FLAC is verified before the original is deleted; any failure keeps it); not yet used on a real recording. |
| Wizard in Italian, Spanish, French, German, Portuguese (system language or `ui_language`) | **Beta** | English and Italian used for real; the other translations are AI-assisted and not yet reviewed by native speakers. Corrections welcome: one JSON file per language. |
| Exports (TXT, MD, SRT, VTT, JSON), run report, versioned outputs, catalog | **Verified** | Produced by every real run. |
| Italian with forced language (`language = "it"`) | **Verified** | Reviewed qualitatively on real recordings; no word-error-rate measurement yet. |
| Context / glossary (`prompt`) | **Beta** | Fixed all product-name misspellings on one reference recording; prompt echo on noise is handled by a fallback rung. |
| `parallel_requests = 2` | **Beta** | ~28 % faster on the full recording; about 9 % of lines differ slightly (punctuation, minor words), so it is a separate version. |
| Other languages, `language = "auto"` | **Beta** | Auto detection measured on 10 minutes of Italian only (one short greeting mislabelled). Other languages are supported by the model but not reviewed here. |
| Vulkan fallback (automatic when CUDA is missing) | **Beta** | Verified on the same NVIDIA GPU through its Vulkan driver: identical text, about 2× slower. **Not tested on AMD or Intel GPUs.** |
| CPU fallback | **Beta** | Verified on a 12-core desktop CPU: identical text, about 9× slower than CUDA. Fine for short files, slow for long ones. |
| Confidence score | **Beta** | Computed from token log-probabilities; **not calibrated**, use it only to compare versions. |
| `watch`, `repl`, `events --follow`, `migrate-layout`, agent `--json` output | **Beta** | Covered by automated tests; not yet used in long real sessions. |
| `setup` downloads and SHA-256 checks | **Beta** | Verified downloading the Vulkan and CPU runtimes; the CUDA runtime still uses its own install script. |
| First-time install on a new PC, manual or by an AI coding agent | **Untested** | The steps are documented but have not yet been run on a clean machine. Reports welcome. |
| Windows 10, other NVIDIA GPUs, GPUs with less VRAM | **Untested** | Expected to work (needs about 4 GB of free VRAM and a current driver). |
| AMD and Intel GPUs (Vulkan) on Windows | **Untested** | The automatic fallback should pick them; never run. |
| Linux x64 (Vulkan, CUDA, CPU) | **Tried on one machine** | Containers on one server. Vulkan and CUDA on an RTX 2080 SUPER with an 18-minute recording; CPU with short ones. `setup` installs Vulkan and CPU; CUDA has to be installed by hand. The desktop app, AMD and Intel are untested. |
| `sbobinai.py` on Windows | **Untested** | Verified on macOS only. On Windows use the [step-by-step installation](#installation-windows--nvidia), which also installs CUDA. |
| macOS 27 + Apple Silicon (Metal) | **Beta** | One machine (M4 Max, 36 GB). A 2-hour recording: 581/581 chunks, 547 with the same words as the earlier CUDA run, 0.32 % of words different; about 3 min 35 s in total (interrupted once and resumed). A 57-minute meeting took 1 min 45 s. Other Apple chips not tested. See [verification](docs/verification.md#macos-and-metal-2026-12-23). |
| Intel Mac (CPU only) | **Untested** | `setup` installs the pinned CPU runtime; never run. |
| Qwen3-ASR bf16 profile | **Untested** in production | Measured once on 10 minutes (same text as Q8_0); not used for full runs. |
| Desktop GUI and interval selection | **Beta** | Five-step single-file pywebview preview plus an optional review step with live subtitles; start/end handles, automatic background waveform, live map of preparation and chunks, close confirmation, optional 720p MP4 preview and exact result folder. Driven through the real window on one machine: a 17-minute recording (CUDA, NVENC MP4 preview, review playback), a 2 h 10 min recording from a cold model start (533 chunks in under 5 minutes) and a 7-minute interval with the live map; plus a generated-audio GUI check. On macOS the automated real-window check passes with simulated transcription, and one real 57-minute meeting was transcribed. UI currently English. The desktop packages were installed, used and removed without a window on one Mac and one Windows 11 virtual machine. See [desktop guide](docs/desktop.md). |
| HTTP API, browser UI, Linux package, speaker identification, word-level timestamps, a measured word error rate, a reviewed-and-corrected transcript as a separate derived stage, a desktop queue with its own settings for each recording, cancelling a desktop run without closing the window | **Planned** | Some ideas are in the [roadmap](docs/roadmap.md). CLI intervals use `--start-seconds` plus `--max-duration`. |

If you run SbobinAI on an untested setup, please open an
[issue](https://github.com/massimilianoC/SbobinAI/issues) with the output of
`sbobinai doctor --json` (remove any private paths) and whether the transcript
looked right.

## Requirements

| Component | Requirement |
| --- | --- |
| OS | Windows 10/11 x64, macOS on Apple Silicon (beta); Linux x64 tried on one machine; Intel Macs untested |
| GPU | Apple Silicon: built in, uses Metal. PC: NVIDIA recommended (6 GB VRAM or more, current driver; the CUDA 13.x runtime is downloaded). Without one the run falls back automatically to Vulkan (any GPU with a Vulkan driver, about 2x slower) or the CPU (about 9x slower), with a clear warning; transcripts were identical on those three |
| Python | 3.11 or newer (on macOS and Linux `sbobinai.py` can fetch it through [uv](https://docs.astral.sh/uv/) when uv is installed) |
| Disk | ~4 GB for runtime and models, plus space for your recordings |
| Network | Only during setup, to download the runtime and model files |

Download sizes (default profile). macOS: Metal runtime ~12 MB. Windows: llama.cpp CUDA runtime
~575 MB (only when an NVIDIA GPU is detected), Vulkan runtime ~33 MB, CPU runtime
~19 MB, Qwen3-ASR-1.7B Q8_0 + audio projector ~2.8 GB, Silero VAD 2.3 MB,
FFmpeg ~100 MB. All files are pinned to exact versions and verified by SHA-256
(see [`config/resources.json`](config/resources.json)).

## Installation

For **macOS on Apple Silicon**; the same commands work on Linux (tried on one machine). On
Windows follow [the next section](#installation-windows--nvidia).

```sh
git clone https://github.com/massimilianoC/SbobinAI.git
cd SbobinAI
python3 sbobinai.py install
```

The command can be repeated safely; finished steps are skipped. It:

1. creates `.venv` with the Python packages;
2. checks FFmpeg (on macOS it offers to install it with [Homebrew](https://brew.sh); on
   Linux it prints the command);
3. creates `input`, `output`, `process`, `processed` and `config.local.toml`;
4. shows the download plan, about 2.8 GB, **asks for confirmation**, and verifies every
   file by SHA-256;
5. starts the model once and runs `doctor`.

Everything stays inside the project folder and is ignored by Git. Models go to
`models/`; the first time it shows the [license](#license) and asks you to accept it.
Use `install --store DIR` for another folder and `install --yes` to skip the
questions about downloads. To uninstall, move your results elsewhere and delete the project folder.

Then:

| Command | What it does |
| --- | --- |
| `python3 sbobinai.py` | Guided transcription in the terminal |
| `python3 sbobinai.py desktop` | Desktop app (the first time it installs the window toolkit) |
| `python3 sbobinai.py run --language it` | Unattended: transcribe everything in `input` |
| `python3 sbobinai.py doctor` | Start the model and check every component |
| `python3 sbobinai.py help` | Every other command |

On macOS you can also double-click `scripts/transcribe.command`. The model server runs
only while a command needs it.

## Installation (Windows + NVIDIA)

Prerequisites: an up-to-date NVIDIA driver, Git and Python 3.11 or newer. If
Git or Python are missing, install them and then open a **new** PowerShell
window, so they are on the `PATH`:

```powershell
winget install --id Git.Git --exact
winget install --id Python.Python.3.12 --exact
python --version    # must print 3.11 or newer; if not found, add Python to PATH or reinstall it with that option
```

Then run these once in PowerShell. Replace `D:\ai-models` with the folder where
downloaded models should live (any drive; avoid the system drive if space is short).

```powershell
# 0. Get the code and allow this window to run the project's scripts
git clone https://github.com/massimilianoC/SbobinAI.git
cd SbobinAI
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass   # this window only

# 1. Python environment with the speech-detection extra
.\scripts\setup.ps1
.\.venv\Scripts\python.exe -m pip install -e '.[vad]'

# 2. FFmpeg (via winget)
.\scripts\install-ffmpeg.ps1

# 3. Local configuration (config.local.toml, git-ignored) with all paths filled in
.\scripts\run.ps1 init-config --store D:\ai-models --profile qwen3-asr-1.7b-q8

# 4. Model files: shows the plan and total download size, asks before downloading,
#    verifies SHA-256, installs the small Vulkan and CPU runtimes itself and prints the
#    command for the (large) CUDA runtime when an NVIDIA GPU is present
.\scripts\run.ps1 setup --config config.local.toml
.\scripts\install-llamacpp-cuda.ps1 -RuntimeDirectory D:\ai-models\runtimes\llama.cpp-cuda

# 5. Check everything
.\scripts\run.ps1 doctor --config config.local.toml
```

`config.local.toml` is the single place that connects the application to your
machine: queue folders and transcription settings in `[audio_transcript]`, the
resource folder in `[resources]`, and the llama.cpp server (runtime, model
files, alias, port, slots) in `[server]`. Relative paths resolve against the
resource folder. [`config/resources.json`](config/resources.json) lists every downloadable
file with its pinned URL, size, SHA-256 and license.

## Transcribe a file

**Desktop preview:** after the installation above, install the optional UI with
`.\.venv\Scripts\python.exe -m pip install -e '.[desktop]'` and open `desktop.cmd`.
It guides you through six screens: queue/import, language/context,
start/end selection with an automatic waveform and retention, recap/live progress,
results, and an optional review that plays the recording with live subtitles.
It opens the exact result folder. **I'm in a hurry** transcribes the whole queue without
questions, one recording after the other.
On macOS run `python3 sbobinai.py desktop` instead.
The UI is currently in English; the [desktop packages](docs/installer.md) need none of these steps. See the [desktop guide](docs/desktop.md).

In desktop step 3, select the desired transcript/report formats and optional MP3,
FLAC audio or a 720p MP4 preview of a video (a small preview render, not a
preservation copy; encoded with NVENC on the GPU when available, otherwise on the CPU). Defaults are all text/reports plus MP3. A recording you
import through the picker is copied into input; the original you picked stays untouched.
After success every recording is kept by default (archived in processed). Deleting it is
an explicit choice and happens only after verified selected outputs.
Completed cumulative intermediate exports are packaged into `intermediate.zip`.
The recap collapses on start to make room for stages, progress and the live map;
closing the window during a run asks for confirmation first.

1. Copy one or more audio/video files into the `input` folder (create it in the
   repository folder if it does not exist yet; the first run also creates it)
   (`mp4`, `mkv`, `mov`, `mp3`, `wav`, `m4a`, `flac`, `ogg`, `webm`, …).
2. Windows: double-click **`scripts\transcribe.cmd`** (or run `.\scripts\transcribe.cmd` in a terminal from the repository folder).
   macOS and Linux: run `python3 sbobinai.py`.
3. Answer the questions (press Enter to keep the value in brackets). They are
   asked in your system language when it is English, Italian, Spanish, French,
   German or Portuguese, and in English otherwise; choose another with
   `ui_language` in `config.local.toml` or `--ui-language` (for example
   `sbobinai wizard --config config.local.toml --ui-language en`).

   Each question shows its choices with examples, so you can answer with a
   number from the list, a code or a name:

   | Question | Answer |
   | --- | --- |
   | Spoken language | A number from the menu (`1` = auto-detect, then English, Italiano, Español, Français, Deutsch, Português), a code (`it`, `en`, `en-US`) or a name (`italiano`, `Italian`) |
   | Context | Optional: topic, names, product names or jargon (one line, or `@path\to\glossary.txt`). It helps the model spell them correctly |
   | Scope | Enter for the whole file, or a number of minutes (`10` = only the first 10 minutes, for a quick check) |
   | Original file (whole files only) | `1` keep everything (moved to `processed`), `2` delete the original and keep only its audio as FLAC (about 50 MB per hour of recording, enough to transcribe it again), `3` delete the original and its audio. Default from `after_success` in the configuration; a deleting choice is never remembered |

   The transcript is always in the spoken language: translation is out of scope
   (run it as a separate step on the finished text if you need it).

   The wizard shows the queue with durations and an estimated time, a summary
   to confirm, then the progress and a results table (status, version,
   chunks, confidence, total time, paths to `transcript.txt` and
   `run-report.md`), and can open the output folder.

The script starts the model server if needed (or restarts it when the
configuration changed), checks dependencies, transcribes every queued file and
prints one line per chunk:

```text
Prepared talk.mp4: 7546.0s analysed, detector=silero, speech 6873.8s (91%), 581 chunks, ...
Chunk 58/581 [574.6-588.9s, 14.3s audio] t=0 ok 0.3s 48 tok
Execution: chunks ok=581 no_speech=0 failed=0, inference 203.9s, concurrency 1.93x, ...
Timings: total 4 min 25 s | preparation 1 min 01 s | inference 3 min 24 s | export 48 ms
```

Useful variants (Windows; elsewhere use `python3 sbobinai.py run ...` with the options of
`sbobinai help run`):

```powershell
.\scripts\transcribe-batch.cmd                                     # unattended: use config.local.toml settings, no questions
.\scripts\transcribe-batch.cmd -MaxDuration 600 -NoArchive -Label quick # first 10 minutes only, keep the file in input
.\scripts\process-input.ps1 -Interactive -AnswersFile answers.json # guided run with answers from a JSON file
.\scripts\run.ps1 run --config config.local.toml --language auto  # override settings on the command line
.\scripts\run.ps1 watch --config config.local.toml                 # keep watching input until Ctrl+C
```

An answers file looks like
`{"language": "it", "context": "Names: Rossi, Bianchi", "max_minutes": null, "after_success": "keep-all", "confirm": true}`.
The wizard remembers your last answers in `.local/wizard/last-answers.json`.
Different language, context or scope settings produce a new version of the
transcript; earlier versions are kept for comparison.

Translating the transcript is **not** a goal of SbobinAI: it produces a faithful
transcript in the spoken language, which an application built around it can pass
to a separate translation step (for example another LLM call).

Every run is logged to `.local/pipeline-runs/<time>[-label].log` (the launcher's own
messages) and, written by the pipeline itself, to `process/runs/<run-id>/pipeline.log`.

### Live progress and monitoring

On an interactive terminal the run shows a live display: the current file and
stages, a chunk progress bar with ETA and x-realtime speed, counters (ok, no
speech, failed, fallbacks, splits), audio processed, tokens, confidence so far,
sparklines of CPU, RAM, GPU, VRAM, power and temperature, and the latest
events. Pipes, CI and logs get the plain status lines instead.

```powershell
.\scripts\run.ps1 run --config config.local.toml --ui plain      # plain status lines (default when not a terminal)
.\scripts\run.ps1 run --config config.local.toml --ui jsonl      # one JSON event per line on stdout
.\scripts\run.ps1 run --config config.local.toml --no-monitor    # no CPU/GPU sampling
.\scripts\run.ps1 events --follow                                # follow the latest run's events (JSONL)
```

Every run also writes `process/runs/<run-id>/events.jsonl` (all events),
`status.json` (latest snapshot, for polling) and `process/runs/latest.json`; each
version keeps its own `events.jsonl`. GPU numbers come from `nvidia-smi` and are
system-wide; on macOS only CPU and RAM are shown. See [run events and monitoring](docs/events.md).

## Where the results are

```text
output/catalog.json                          every input file, latest activity first
output/<name>-<id>/source.json               all versions of one input, newest first
output/<name>-<id>/<version>/
    transcript.txt  transcript.md  transcript.srt  transcript.vtt  transcript.json
    report.json                              settings, timings, counts, confidence
    run-report.md                            the same, human-readable (minutes, seconds)
    audio.mp3, audio.flac, video.mp4         only when chosen (desktop app)
    intermediate/ or intermediate.zip        live partial results while a job runs / packaged after success
process/<name>-<id>/<version>/               working files: audio chunks, checkpoint, raw model responses
processed/<name>-<id>/<original file>        your original file after a complete transcription
processed/<name>-<id>/<stem>.audio.flac      only its audio, if you chose keep-audio (original deleted)
```

- `<id>` is derived from the file content, so renaming or moving a file keeps
  its folder. `<version>` reads `<UTC time>_<model>_<full|firstNs>_<settings id>`.
- Changing the model, language, context or other settings creates a **new
  version**; earlier versions are never deleted.
- A job that could not transcribe some chunks ends **incomplete**: the partial
  result lists the gaps, the file stays in `input`, and re-running retries only
  the missing chunks.
- Subtitle times are speech-chunk boundaries (≤ 15 s), not word alignment.
  Speakers are not identified.

## Configuration

Main settings in `config.local.toml` (full reference in
[`config/config.example.toml`](config/config.example.toml) and
[inference controls](docs/inference-controls.md)):

| Setting | Default | Meaning |
| --- | --- | --- |
| `language` | `it` | Expected spoken language (ISO code). Forces the output language for Qwen3-ASR. |
| `prompt` | none | Optional context for Qwen3-ASR (topic, names, terms). |
| `chunk_seconds` | `15` | Maximum chunk length. |
| `vad` | `silero` | Speech detector: `silero`, `energy` or `none`. |
| `parallel_requests` | `1` | Chunks sent at the same time (needs as many server slots). `2` is ~28 % faster; output may differ slightly, so it is a separate version. |
| `collect_logprobs` | `true` | Confidence score; costs some speed. |
| `ui` | `auto` | Console output: `auto`, `live`, `plain` or `jsonl`. |
| `after_success` | `keep-all` | After a complete full-length transcription: `keep-all` (move the original to `processed`), `keep-audio` (keep a lossless FLAC of its audio, delete the original) or `delete-all`. Deletion is permanent; partial, bounded and failed runs never delete. |
| `ui_language` | `auto` | Language of the wizard's questions: `auto` (system language) or `en`, `it`, `es`, `fr`, `de`, `pt`. Never changes the transcript. |
| `monitor`, `monitor_interval` | `true`, `1.0` | Resource sampling and its interval in seconds. |
| `fallback_temperatures` | `[0.2, 0.4]` | Retry temperatures for looping/unusable answers. |

The command-line tool is `sbobinai` (alias `audio-transcript`; the Windows
wrapper `.\scripts\run.ps1` calls it). Command-line options override the file,
for example
`.\scripts\run.ps1 run --config config.local.toml --language en --file input\talk.mp4`.

## Command-line reference

Every command and option is documented in the program itself, from one source:

```powershell
sbobinai --help                  # overview: workflow, commands by group, global notes
sbobinai help run                # same as `sbobinai run --help`: options, examples, exit status
sbobinai man                     # full manual (configuration keys, files, exit codes, recipes)
sbobinai man --format json       # machine-readable interface description (schema_version 1)
sbobinai repl --config config.local.toml   # interactive shell with history
```

The generated manual is committed as [`docs/cli-reference.md`](docs/cli-reference.md)
(regenerate with `python scripts/gen-cli-docs.py`). **Agents and scripts:** every
command accepts `--json`, results and errors have stable shapes and exit codes, and
the manual's *Agent usage* section lists copy-paste recipes; see also the agent
manifest [`skills/sbobinai/SKILL.md`](skills/sbobinai/SKILL.md). The console script
is also installed as `audio-transcript` and `cli-anything-sbobinai`.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| `doctor` says the model is not loaded | Run `.\scripts\transcribe.cmd` (it starts the server) or check `[server]` in `config.local.toml`. |
| "Port 8088 is already occupied" | Another program uses the port. Stop it or change `port` and `base_url`. |
| "Model port 8088 is occupied" (macOS, Linux) | Another SbobinAI command or program uses the port. Wait for it or stop it, or change `port` and `base_url`. |
| "FFmpeg is required" | Run the command it prints, then the same `sbobinai.py` command again. |
| Yellow "GPU backend fallback" warning | CUDA was not usable, so Vulkan or the CPU runs instead (slower, same transcript). Update the NVIDIA driver, check `nvidia-smi`, or see [runtime setup](docs/runtime-setup.md#inference-backends-and-automatic-fallback). |
| "backend = cuda is not usable" | `[server].backend` is fixed and never falls back; fix the runtime/driver or set `backend = "auto"`. |
| Job ends `incomplete` | Open `output/<source>/<version>/intermediate/run-report.md`; re-run to retry the gaps. |
| Names or jargon misrecognized | Add them as context (`prompt`), which creates a new version to compare. |
| File stays in `input` after success | Read `archive_warning` in `process/<source>/<version>/metadata.json`. |

## For AI coding agents

Read [AGENTS.md](AGENTS.md) first: it has a map of the code, the commands to run, how to
verify a change and the privacy rules. To *use* the tool rather than change it, read the
[agent manifest](skills/sbobinai/SKILL.md); every command accepts `--json`.

## Repository layout

| Path | Content |
| --- | --- |
| `sbobinai.py` | Single entry point: install, guided run, desktop app, any command |
| `desktop.cmd` | Windows launcher of the desktop preview |
| `scripts/` | `transcribe.cmd` and `transcribe.command` (guided run on Windows and macOS), `transcribe-batch.cmd` (unattended), PowerShell installers and helpers |
| `config/` | `config.example.toml` (template) and `resources.json` (pinned downloads) |
| `src/audio_transcript/` | The Python package (CLI, pipeline, adapters, desktop UI) |
| `tests/` | Automated tests and `TEST.md` |
| `docs/` | Specification, guides, verification, [changelog](docs/CHANGELOG.md), [release notes](docs/releases/), [legal documents](docs/legal/) and `images/` (the screenshots above) |
| `skills/` | Agent manifest |
| `.github/` | CI, contributing guide and security policy |

Your own data is never tracked: `config.local.toml`, and the `input/`, `process/`,
`output/` and `processed/` folders (created on first use when missing).

## Documentation

| Document | Content |
| --- | --- |
| [Documentation index](docs/README.md) | All documents and their roles |
| [Release notes](docs/releases/README.md) and [changelog](docs/CHANGELOG.md) | What changed in each release |
| [Desktop guide](docs/desktop.md) | The guided desktop app: steps, outputs, live progress, results and review |
| [Command-line reference](docs/cli-reference.md) | Every command, option, config key, exit code and agent recipe |
| [Specification](docs/specification.md) | Behaviour and acceptance criteria |
| [Inference controls](docs/inference-controls.md) | Segmentation, recovery ladder, response modes, metrics |
| [Run events and monitoring](docs/events.md) | Live console, event stream, status files, resource monitor |
| [Runtime setup](docs/runtime-setup.md) | llama.cpp CUDA runtime, server lifecycle, models |
| [Backend compatibility](docs/backend-compatibility.md) | Model comparison and decision |
| [Verification](docs/verification.md) | Dated test and real-run evidence |
| [Roadmap ideas](docs/roadmap.md) | Proposals, not implemented |

## Releases and versioning

Releases are named after their date plus one word about them, for example
`2026.12.28-feature`; `sbobinai --version` prints the date. Each release has a
short [release note](docs/releases/README.md).

## Development

```powershell
.\scripts\setup.ps1 -Dev     # adds the test and lint tools
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m ruff check src tests scripts
.\.venv\Scripts\python.exe -m ruff format --check src tests scripts
```

On macOS and Linux use `.venv/bin/python` (after `pip install -e '.[dev,vad]'`).
Tests need no network, model weights or private media. See
[CONTRIBUTING.md](.github/CONTRIBUTING.md) before opening a pull request, and
[AGENTS.md](AGENTS.md) for the project rules followed by AI coding agents.

## License

Copyright (C) 2026 Massimiliano Camillucci.

SbobinAI is **source available**, not open source, under the
[PolyForm Noncommercial License 1.0.0](LICENSE.md). [LICENSING.md](LICENSING.md) is a
summary in Italian and English, and the public page is
<https://camillucci.com/legal/licenza/>; the license text prevails.

**Any commercial context always requires a commercial license, even if you install and run
SbobinAI yourself.** What matters is how it is used, not who installs it. This includes
internal use within a company or professional practice, with nothing being resold.

| Who uses it | Terms |
| --- | --- |
| Individuals, for personal use with no commercial purpose | Free |
| Charities, schools, public research, government institutions and the other organizations listed in the license | Free |
| Professionals, sole traders and companies of any size, including self-installed use | [Commercial license](docs/legal/COMMERCIAL-LICENSE.md), agreed **before** use at <https://camillucci.com/contatti/> |

Installation, customization, training and support are paid services for everyone, and
optional. They do not replace the commercial license where one is required. The transcripts,
subtitles and other files you produce are yours and contain no code of SbobinAI.

**Earlier versions:** every version already published, up to and including
2026.12.23, stays under the GNU AGPL-3.0-only for whoever has it. This license
applies from 2026.12.28.

Models and tools downloaded during setup keep their own licenses
(Qwen3-ASR: Apache-2.0, llama.cpp: MIT, Silero VAD: MIT, FFmpeg: LGPL/GPL); see
[THIRD_PARTY_NOTICES.md](docs/legal/THIRD_PARTY_NOTICES.md). They are downloaded from their
original publishers and are not redistributed by this repository. The desktop
packages also contain Python, some libraries and, on macOS, FFmpeg.
