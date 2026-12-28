# Contributor instructions

This is a public source-available repository; never call it "open source" (see
[LICENSE.md](LICENSE.md), the unmodified PolyForm text: never edit it). Read this file first; it
tells you where things are, how to run and verify them, and what must never be published.

## Orientation

| You want to | Go to |
| --- | --- |
| Install or run the app | `sbobinai.py` (every system), README *Installation* |
| Use the CLI as an agent | `skills/sbobinai/SKILL.md`, `docs/cli-reference.md` (both generated) |
| Know the required behaviour | `docs/specification.md` |
| Understand the design | `docs/architecture.md` |
| See what really works, and where | README *Support status*, `docs/verification.md` |
| Port to another system or GPU | `docs/multiplatform-porting.md` (status and missing steps) |
| Find ideas not yet built | `docs/roadmap.md` |

Code map, under `src/audio_transcript/`:

| Path | Responsibility |
| --- | --- |
| `cli.py`, `clidoc.py` | Commands; options and help text live only in `clidoc.py` |
| `config.py` | Validates `config.local.toml`, default backends per system |
| `domain/` | Data types, protocols and chunk planning; imports no adapter |
| `application/pipeline.py` | Job orchestration, recovery, resume |
| `application/backend_select.py` | Chooses CUDA, Metal, Vulkan or CPU |
| `application/resources.py`, `config/resources.json` | Pinned downloads and their installation |
| `application/agent_skills.py` | Installs the generated skill for the AI agents of the user |
| `adapters/` | FFmpeg, llama.cpp HTTP client, speech detection, exports, monitoring |
| `packaging/` (repository root) | Desktop packages: `build.py`, pinned `sources.json`; guide in `docs/installer.md` |
| `desktop/` | pywebview app; `packaged.py`, `setup_bridge.py` for the desktop package; `runtime.py` also starts the server for `--manage-server` |

Common changes:

- **New option or command:** edit `clidoc.py`, then run `scripts/gen-cli-docs.py`; tests
  fail when the generated files are stale.
- **New runtime or system:** add the pinned asset (URL, size, SHA-256 from the official
  release) to `resources.json`, then extend `config.py` and `backend_select.py`.
- **Server start:** Windows checkouts use `scripts/start-llamacpp.ps1`, a shared server
  that keeps running. Other systems use `desktop/runtime.py`, which stops it at the end.

## Verify a change

```sh
.venv/bin/python -m pip install -e '.[dev,vad]'      # Windows: .venv\Scripts\python.exe
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m ruff check src tests scripts sbobinai.py
.venv/bin/python -m ruff format --check src tests scripts sbobinai.py
.venv/bin/python scripts/gen-cli-docs.py --check
.venv/bin/python scripts/check-desktop-ui.py         # optional: opens a real window
python3 sbobinai.py doctor                           # needs the installed model
```

Tests must not depend on the system that runs them: inject or patch the platform.
`sbobinai.py` must stay valid for Python 3.9, the version shipped with macOS tools.

## Rules

Use `docs/specification.md` as the acceptance contract. Write source code, tests,
specifications, and public documentation in English. Keep supplied private
material (local notes, reference documents) in ignored local folders and keep
an exact copy before restructuring a working document. Never publish private
media, transcripts, filenames, absolute machine paths, credentials, or runtime
reports in tracked artifacts. Git never receives real recordings, transcripts,
subtitles or anything derived from them, not even as a demo, a test fixture or
quoted lines (test text is invented); screenshots must have transcript text and
sensitive data irreversibly blurred; real runs and their outputs stay in
ignored folders such as `.local/`.

Keep this application lightweight: Python standard library for the core, FFmpeg
for media, and optional lazy inference dependencies behind domain protocols.
Domain code must not import adapters. Run jobs sequentially by default. Preserve
original media bytes. Treat input as the operational queue: archive fully
transcribed real queued sources into processed after success; retain failed,
bounded, preparation-only and synthetic jobs in input. Delete an original only
when the user explicitly chose `after_success = keep-audio` or `delete-all`, only
after a complete full-length transcription, and for keep-audio only after the
FLAC copy is verified; never delete external `--file` sources. The desktop GUI always defaults to keep, also for copies it imported itself. Keep metadata in process.
Write job state atomically and keep failures recoverable.
Do not imply that coarse chunk times are word alignment or that model speaker
labels are verified diarization. Never substitute synthetic text for inference.

For delegated work, use separate agents for planning/review and for
implementation. Give agents disjoint files and explicit interfaces.
Run meaningful tests for pipeline behavior, exports, and adapter failures. Keep
mock end-to-end tests separate from actual media preparation and real inference.
The only real backend is the local llama.cpp HTTP server (the legacy Nexa backend
was removed); `mock` exists for tests. Record verified compatibility and unresolved
runtime requirements honestly. Do not commit or publish without instructions.

Prefer the fastest native GPU backend, CUDA on NVIDIA and Metal on Apple Silicon, and
verify both model and audio-encoder GPU placement. When it is unavailable, automatic
fallback (Vulkan, then CPU; on macOS CPU) is allowed only if it is visibly warned about and recorded (backend, device,
fallback flag) in reports and events; an explicitly configured backend never
falls back silently. Each backend must pass a real end-to-end check before it is
claimed as supported.
Keep prompt, response mode, seed and temperature configurable and part of job
identity. Preserve raw model responses; prefer constrained transcript output to
arbitrary removal of text. Derived analysis must remain a separate explicit stage.

When behaviour changes, keep the affected documents accurate and cross-linked
(specification, architecture, verification) and record only what was actually
verified, with dates.

## Releases

At every release with packages, update the links and sizes in *Download* at the top of the README.

List user-visible changes under *Unreleased* in `docs/CHANGELOG.md`. At every
release or published update, also add a short note in `docs/releases/` named
`YYYY.MM.DD-<kind>` (for example `2026.11.16-feature`) and set the date as the
version in `pyproject.toml` and `src/audio_transcript/__init__.py`.

## Installing for a user

When asked to install SbobinAI on a machine (rather than develop it), follow
the README "Installation" section for the user's system in order and stop at each problem instead of
improvising. Ask which folder should hold models and runtimes; on Windows keep it off
the system drive unless the user agrees, elsewhere propose the default `models/`. Show the download plan and sizes
(`setup` prints them) and wait for consent before downloading. The first start asks to
accept the license: show it to the user and pass `--accept-license` only after their own yes; fetch models and
runtimes only through `setup` and the pinned `config/resources.json`, never from other
sources. Never commit or publish `config.local.toml`, media or outputs. Finish
with `doctor`, then a short real check (`scripts/transcribe.cmd -MaxDuration 120
-NoArchive -Label quick`; on macOS and Linux `python3 sbobinai.py run --max-duration 120
--no-archive-inputs`) on a file the user provides, and report the backend `doctor`
selected: if it is not CUDA or Metal, say so and why.
