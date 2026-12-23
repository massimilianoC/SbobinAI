# SbobinAI

> **Status: open source, alpha. Expect changes.** The most tested path is
> **Windows 11 + an NVIDIA GPU (CUDA)**. **macOS on Apple Silicon (Metal)** is beta;
> Linux, AMD and Intel GPUs are untested. There is no graphical installer yet: one
> Python command sets everything up. Details in [Support status](#support-status).
>
> **Latest release: [2026.11.16-critical](docs/releases/2026.11.16-critical.md)**:
> the desktop app now starts the model from a cold start without hanging, and
> shows a live map of the run. See [What's new](#whats-new).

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

**Unreleased** (on `main` after 2026.11.16)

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
| Linux x64 (Vulkan, CPU) | **Untested** | `sbobinai.py` and `setup` support it and the tests run in CI, but no real transcription has been done. There is no pinned Linux CUDA runtime yet: NVIDIA cards use Vulkan. |
| `sbobinai.py` on Windows | **Untested** | Verified on macOS only. On Windows use the [step-by-step installation](#installation-windows--nvidia), which also installs CUDA. |
| macOS 27 + Apple Silicon (Metal) | **Beta** | One machine (M4 Max, 36 GB). A 2-hour recording: 581/581 chunks, 547 with the same words as the earlier CUDA run, 0.32 % of words different; about 3 min 35 s in total (interrupted once and resumed). A 57-minute meeting took 1 min 45 s. Other Apple chips not tested. See [verification](docs/verification.md#macos-and-metal-2026-12-23). |
| Intel Mac (CPU only) | **Untested** | `setup` installs the pinned CPU runtime; never run. |
| Qwen3-ASR bf16 profile | **Untested** in production | Measured once on 10 minutes (same text as Q8_0); not used for full runs. |
| Desktop GUI and interval selection | **Beta** | Five-step single-file pywebview preview plus an optional review step with live subtitles; start/end handles, automatic background waveform, live map of preparation and chunks, close confirmation, optional 720p MP4 preview and exact result folder. Driven through the real window on one machine: a 17-minute recording (CUDA, NVENC MP4 preview, review playback), a 2 h 10 min recording from a cold model start (533 chunks in under 5 minutes) and a 7-minute interval with the live map; plus a generated-audio GUI check. On macOS the automated real-window check passes with simulated transcription, and one real 57-minute meeting was transcribed. UI currently English; standalone bundles pending. See [desktop guide](docs/desktop.md). |
| HTTP API, browser UI, portable installer, speaker identification, word-level timestamps, a measured word error rate, a reviewed-and-corrected transcript as a separate derived stage, desktop batch, cancelling a desktop run without closing the window | **Planned** | See the [distribution design](docs/distribution-design.md) and the [installer plan](docs/installer-plan.md). CLI intervals use `--start-seconds` plus `--max-duration`. |

If you run SbobinAI on an untested setup, please open an
[issue](https://github.com/massimilianoC/SbobinAI/issues) with the output of
`sbobinai doctor --json` (remove any private paths) and whether the transcript
looked right.

## Requirements

| Component | Requirement |
| --- | --- |
| OS | Windows 10/11 x64, macOS on Apple Silicon (beta); Linux x64 and Intel Macs untested |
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

For **macOS on Apple Silicon**; the same commands are meant for Linux (untested). On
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
`models/`; use `install --store DIR` for another folder and `install --yes` to skip the
questions. To uninstall, move your results elsewhere and delete the project folder.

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
It processes one file at a time and opens the exact result folder.
On macOS run `python3 sbobinai.py desktop` instead.
The UI is currently in English; standalone bundles are pending. See the [desktop guide](docs/desktop.md).

In desktop step 3, select the desired transcript/report formats and optional MP3,
FLAC audio or a 720p MP4 preview of a video (a small preview render, not a
preservation copy; encoded with NVENC on the GPU when available, otherwise on the CPU). Defaults are all text/reports plus MP3. A recording you
import through the picker is copied into input and, by default, that copy is deleted
only after complete success and verified selected outputs; the original you
picked stays untouched. A file that was already in input defaults to Keep (it is
archived in processed); deleting it is possible but warned about.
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
| [Distribution design](docs/distribution-design.md) | Packaging, API, UI and cloud plans |
| [Installer plan](docs/installer-plan.md) and [roadmap ideas](docs/roadmap.md) | Proposals, not implemented |

## Releases and versioning

Releases are named after their date plus one word about them, for example
`2026.11.16-critical`; `sbobinai --version` prints the date. Each release has a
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

SbobinAI is free software licensed under the
[GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0-only). You may use,
study, modify and share it; if you distribute it, or let others use a modified
version over a network, you must publish the corresponding source code under
the same license.

**Commercial license:** organisations that want to use or embed it without the
AGPL obligations can obtain a separate commercial license from the author —
see [COMMERCIAL-LICENSE.md](docs/legal/COMMERCIAL-LICENSE.md).

Models and tools downloaded during setup keep their own licenses
(Qwen3-ASR: Apache-2.0, llama.cpp: MIT, Silero VAD: MIT, FFmpeg: LGPL/GPL); see
[THIRD_PARTY_NOTICES.md](docs/legal/THIRD_PARTY_NOTICES.md) and the
[licensing review](docs/licensing-review.md). They are downloaded from their
original publishers and are not redistributed by this repository.
