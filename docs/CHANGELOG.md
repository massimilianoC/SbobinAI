# Changelog

All notable changes, newest first, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. Releases are named
`YYYY.MM.DD-<kind>` and each has a short [release note](releases/README.md).

## [Unreleased]

### Fixed
- Setup of the Windows package tries Vulkan and then the processor when the NVIDIA engine is
  listed but does not start, for example with an old driver or a GTX 10 card. It stopped with an
  error before. Setup downloads about 33 MB more on computers with an NVIDIA card.

## [2026.12.28-feature] - 2026-12-28

[Release note](releases/2026.12.28-feature.md)

### Added
- Desktop packages for Apple Silicon and Windows x64 in one folder, with guided setup, checks, repair and
  uninstaller. See [the guide](installer.md).
- Light model: Qwen3-ASR 0.6B Q8.
- **I'm in a hurry: transcribe everything** in the desktop app: every queued recording in full,
  with no questions, then the results folder opens. Several files can be imported at once.
- **AI agents** can use SbobinAI: setup offers a skill for Claude Code, Codex and Antigravity,
  and `sbobinai skills` lists, installs or removes it. The packages have a `sbobinai` command.
- The license is shown and accepted before the first use, and again when its text changes.
- Copyright, project page, license and third-party notices in the desktop app.
- **Open my recordings folder** in the desktop app.
- MP4 previews use the system H.264 encoder when FFmpeg has no libx264.

### Changed
- **License:** from this release SbobinAI is source available under the
  [PolyForm Noncommercial License 1.0.0](../LICENSE.md): free for personal use, nonprofits,
  schools and government institutions; commercial use needs a
  [commercial license](legal/COMMERCIAL-LICENSE.md). Versions up to 2026.12.23 stay under
  AGPL-3.0-only.
- The desktop packages include the license texts of the libraries inside Python and WebView2.
- The desktop app keeps every recording by default, also imported copies.
- On Windows the package proposes the visible folder `SbobinAI` of the user, not `AppData`.

### Fixed
- **Privacy:** onnxruntime 1.32 sent usage events to Microsoft during speech detection. They
  are now switched off before the library loads. Earlier versions are affected when a
  telemetry-enabled onnxruntime is installed.
- **Security:** stricter connection to the local model server, stricter opening of media files
  and a size limit on downloads. Updating is recommended.
- Closing the desktop app during a run could leave the model server running on macOS.
- The desktop process could stay open after its window closed.

## [2026.12.23-feature] - 2026-12-23

[Release note](releases/2026.12.23-feature.md)

### Added
- macOS on Apple Silicon: `metal` inference backend, pinned llama.cpp b11389 runtime and
  default order `metal`, `cpu`. Verified on one M4 Max; see
  [verification](verification.md#macos-and-metal-2026-12-23).
- `sbobinai.py`, one entry point for every system: installs what is missing, creates the
  queue folders and the configuration, checks the result, and starts the guided run, the
  desktop app or any command. `scripts/transcribe.command` for a double-click on macOS.
- `--manage-server` for `run`, `watch`, `wizard` and `doctor`: starts the configured
  llama.cpp server, and stops it at the end on macOS and Linux.
- `setup` installs `.tar.gz` runtimes: macOS arm64 (Metal), macOS x64 (CPU), Linux x64
  (Vulkan and CPU). Only the first has been run for real.
- `monitor` extra (`psutil`): CPU and RAM readings on macOS.
- AGENTS.md: code map, common changes and verification commands.
- Roadmap: refine step (subtitle density, corrections), summary and RAG document,
  playback speed, recordings split into parts.

### Changed
- `init-config` writes the backend order of the system it runs on.
- The wizard can open the result folder on macOS.
- CI also runs on macOS.

### Fixed
- On macOS and Linux a run started right after another one failed with "Model port is
  occupied" while the previous connections were closing.
- The real-window desktop check read the file notes before they were shown.

## [2026.11.16-critical] - 2026-11-16

[Release note](releases/2026.11.16-critical.md)

### Added
- Desktop live feedback: measured progress of audio extraction, speech detection
  and chunk cutting (`stage.progress` with `stage` `preparation` and `step`), a live
  map of waveform, speech curve, chunk cuts and chunk states (`job.prepared`
  `spans`), the latest transcribed lines from the local checkpoint and a heartbeat
  that shows how long ago the pipeline last reported progress.
- Desktop close confirmation during a run: *Stop and close* ends the worker
  process tree; checkpoints are kept.
- Speech detectors and `prepare` accept an optional `progress` callback; detectors
  without it keep working.
- Release notes in `docs/releases/`.

### Changed
- Date-based versions: the package version is now `2026.11.16` (was `0.1.0`);
  earlier releases were reconstructed from the git history.
- The desktop running view is more compact to make room for the live map.

### Fixed
- The desktop no longer hangs on "Starting the model" when it has to start the model
  server itself: the launcher output goes to a log file instead of a pipe that the
  detached server kept open.
- Closing the desktop during a run no longer fails silently or leaves an orphaned
  worker holding the run lock.
- The desktop text preview rejects a job identifier that would point outside the
  process folder.

## [2026.11.05-feature] - 2026-11-05

[Release note](releases/2026.11.05-feature.md)

### Added
- Guided desktop app (Windows preview, optional `desktop` extra, `desktop.cmd`):
  queue and import, automatic background waveform, start/end selection, retention
  default based on how the file reached the queue, grouped output selection, live
  progress with resource cards, results with per-section times and file checks,
  and an optional review step with subtitles, waveform and clickable cues.
- Selectable deliveries (`--output-formats`): TXT, Markdown, SRT, VTT, JSON, reports,
  MP3, FLAC and an optional 720p MP4 preview rendered with NVENC when available,
  otherwise `libx264`, with a visible warning. Complete canonical exports stay in
  `process`, and a verified `intermediate.zip` replaces loose intermediates.
- `--start-seconds` for transcribing an interval; it has its own job identity.
- Events `stage.progress` and `job.reused`, and the `gpu_encoder_percent` resource key.
- Installer plan (proposal; no installer exists yet).
- README hero image and gallery with screenshots of the desktop preview from a real run
  (`docs/images/`); transcript text and sensitive picture details are blurred.

### Changed
- Alpha status stated at the top of the README; the support-status level "Stable" is
  now called "Verified" (same evidence, clearer for an alpha project).
- The default `backend` is now `llamacpp` (it was the legacy `nexa`).
- Vulnerability reports go through GitHub private vulnerability reporting and commercial
  license requests through a GitHub issue; no e-mail address is published.
- Hardware references in the documentation are generic (one measurement on a desktop
  NVIDIA GPU) instead of naming a specific GPU or CPU.

### Removed
- The legacy Nexa backend (never verified end to end here, superseded by Qwen3-ASR on
  llama.cpp): the adapter, the Qwen2-Audio projector converter script and its test, the
  `conversion` extra (`gguf`), the `--device`, `--model-path` and `--projector-path`
  options and the top-level `model_path` and `projector_path` keys, and the supplied Nexa
  framework reference in `docs/framework/`. A configuration with `backend = "nexa"` now
  fails with a clear message, and the removed keys are explained when found. A top-level
  `device` is still accepted but ignored (and no longer written by `init-config`), so older
  configurations load. The job fingerprint is unchanged, so earlier versions and
  checkpoints stay valid.
- Internal dated planning and review documents (`docs/implementation-plan.md`,
  `docs/execution-review.md`) left the public tree; the facts other documents rely on
  are in `docs/verification.md`.
- The internal process notes `docs/TODO.md` and `docs/documentation-policy.md`; open
  public items are listed as planned in the README.
- Unused names `progress.STAGE_SEQUENCE`, `session.JOB_OK` and `ui.UI_MODES`.

### Fixed
- Desktop steps 3 (with the MP4 option selected) and 5 (with ten result files) no longer
  scroll the page at the default window; `scripts/check-desktop-ui.py` now asserts both.
- The desktop compares the result folder with a resolved output root.

## [2026.10.04-feature] - 2026-10-04

[Release note](releases/2026.10.04-feature.md)

### Added
- `after_success` (`--after-success`, `-AfterSuccess`, wizard question): after a
  complete full-length transcription keep everything (default), keep only a
  lossless 16 kHz FLAC of the audio and delete the original (`keep-audio`, about
  50 MB per hour; verified by duration before deleting), or delete the original
  (`delete-all`). Both remove the version's chunk WAVs and record
  `source_disposition`; failures keep the original with `disposition_warning`.
  The wizard never remembers a deleting answer as the next default.
- Beginner-friendly wizard: numbered language menu (auto, the guide's language
  first, then English, Italiano, Español, Français, Deutsch, Português), the
  other supported codes, examples of accepted answers, explained scope and
  context syntax with examples, and "(Enter = yes)" hints on confirmations.
- Guided wizard in the system language: English, Italian, Spanish, French, German
  and Portuguese, detected from the Windows display language or `LC_ALL`/`LANG`,
  with English as fallback; `--ui-language` and `ui_language` choose one
  (`-UiLanguage` in `process-input.ps1`). Texts live in one JSON file per language
  (`src/audio_transcript/locales/wizard/<code>.json`); a test keeps keys and
  placeholders aligned with English. Yes/no and "full file" answers are accepted
  in any of these languages.
- Language names are accepted wherever a spoken language is asked: `it`,
  `Italian`, `italiano`, `it-IT` (also `--language italiano` for Qwen3-ASR).
- README **Quick start**: install by asking an AI coding agent (for example Claude Code)
  or by hand, then transcribe; the manual steps now include Git/Python prerequisites,
  `git clone` and a per-window execution-policy bypass. `AGENTS.md` gained rules for
  agents that install SbobinAI for a user.
- README **Support status** table: what is verified (Windows + NVIDIA CUDA, the
  reference setup), beta (Vulkan/CPU fallback, auto language, parallel requests,
  context, confidence, setup downloads), untested (Linux, macOS, AMD/Intel GPUs,
  bf16 profile) and planned.
- Automatic inference-backend fallback CUDA -> Vulkan -> CPU: `[server].backend`
  (`auto`, `cuda`, `vulkan`, `cpu`), `fallback`, `[server.runtimes]`, `device`, `threads`;
  `server-profile` and `doctor` report the selection and warn on fallback; the launcher
  accepts `-Backend`, `-Device`, `-Threads` and prints a prominent warning with the expected
  slowdown; the backend, device and fallback flag are recorded in `inference_configuration`,
  `report.json`, `run-report.md`, `source.json`, the `run.started` event and the live header.
  Not part of job identity (identical transcripts were measured on all backends).
- `setup` installs the pinned llama.cpp b11389 Vulkan and CPU runtimes (download, SHA-256,
  atomic extraction, `runtime-manifest.json`, `PROVENANCE.txt`); new `setup --backends`.
- Agent-native CLI (CLI-Anything conventions): full `--help` per command with
  examples and exit status, `sbobinai help`, `sbobinai man` (text, markdown, json,
  skill), `--json` on every command with structured error codes, `doctor --json`,
  `repl` shell, generated `docs/cli-reference.md` and `skills/sbobinai/SKILL.md`,
  `TEST.md`, alias `cli-anything-sbobinai`, `--version`.
- Multiplatform porting analysis with measured CUDA, Vulkan and CPU runs.

### Changed
- The wizard no longer asks for a transcript language: the transcript is always in
  the spoken language and translation is out of scope (a separate step for
  applications built around SbobinAI).

### Fixed
- A bounded run (`--max-duration`) on a file shorter than the bound archived the
  input, contrary to the specification; bounded runs now always keep it in the
  queue.
- The wizard rejected the spoken language itself (`it`, `italiano`) as the
  transcript language, and stored language names verbatim (`italian`), which
  created a separate version for the same language; answers are now normalized
  to the ISO code.
- Atomic state, export and audit writes retry brief Windows sharing locks
  instead of failing the job (`PermissionError` on `checkpoint.json`).
- `transcribe.cmd` / `transcribe-batch.cmd` no longer run twice when started
  from a command line containing `&&`.
- Server readiness polling no longer writes false "fatal error" lines to
  launcher transcripts while the model loads.

## [2026.10.02-feature] - 2026-10-02

[Release note](releases/2026.10.02-feature.md). Published at the time as package
version `0.1.0`.

### Added
- Initial local pipeline: FFmpeg preparation, a llama.cpp Qwen2-Audio backend
  (superseded the same day by Qwen3-ASR, below), resumable jobs, exports (TXT,
  Markdown, SRT, VTT, JSON) and input archival.
- Project name **SbobinAI** (command `sbobinai`, alias `audio-transcript`).
- Pause-aware speech segmentation with Silero VAD (CPU), chunks of at most 15 s.
- Qwen3-ASR response mode for llama.cpp with forced language and optional context.
- Per-chunk recovery ladder (temperature fallback, split) and `incomplete` job status.
- Versioned per-source output layout, `source.json`, `catalog.json`, Markdown run reports,
  `catalog` and `migrate-layout` commands.
- Uncalibrated confidence score from token log-probabilities.
- Optional concurrent chunk requests (`parallel_requests`).
- One-command run (`transcribe.cmd`) that also manages the local llama.cpp server.
- Guided wizard (`transcribe.cmd`, `audio-transcript wizard`): spoken language or auto,
  optional context/glossary, scope, live progress and a results table; `transcribe-batch.cmd`
  for unattended runs; `language = "auto"`.
- Single local configuration with `[resources]` and `[server]` tables, pinned resource
  manifest (`resources.json`), `setup`, `init-config` and `server-profile` commands.
- AGPL-3.0-only license with a commercial licensing option.
- Real-time monitoring: live console (`--ui auto|live|plain|jsonl`) with stage marks, chunk
  progress bar, ETA, counters and CPU/RAM/GPU/VRAM/power/temperature sparklines; a versioned
  event stream (`process/runs/<run-id>/events.jsonl`, `status.json`, `latest.json`, per-version
  `events.jsonl`), a pipeline-written `pipeline.log`, the `events [--follow]` command and
  `--monitor-interval` / `--no-monitor`. See `docs/events.md`.

### Changed
- `scripts/process-input.ps1` no longer relies on `Start-Transcript` for pipeline output
  (PowerShell does not capture native-process output); it prints the paths of the run's
  `pipeline.log` and `events.jsonl` and accepts `-Ui` and `-NoMonitor`.

### Fixed
- CI: Silero VAD tests no longer re-import NumPy inside a patched `sys.modules`
  ("cannot load module more than once per process"); all matrix jobs run to completion
  and actions moved off the deprecated Node 20 runtime.
- Long recordings no longer stop on a single looping chunk.
- Silence no longer produces invented sentences or prompt echoes.
- Fully processed files are archived despite millisecond rounding of the source duration.
