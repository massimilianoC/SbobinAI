# Roadmap ideas

**Status:** proposals only. Nothing here is implemented or promised, and priorities
may change. Current behavior is described in the [README](../README.md) and the
[desktop guide](desktop.md); the installer has its own [plan](installer-plan.md).

## Chunk length and subtitle readability

**Idea:** let users choose the maximum chunk length within a safe range, for example
10–20 seconds, around today's 15-second default.

- `chunk_seconds` already exists in the configuration file and is part of job
  identity, so a different value produces a separate version. The desktop app does
  not expose it yet.
- Accuracy comes first. Shorter chunks give the model less context, and longer ones
  may raise the risk of looping or truncated answers. Measure each value on reviewed
  reference speech before offering it, and keep any range limited to what the
  measurements support.
- Chunk length is not the only way to get shorter subtitles, and may not be the best.
  An alternative is to keep the chunk size chosen for accuracy and split long cues
  only at export time, on sentence boundaries. Without word alignment, those split
  times would be estimates and must be labeled as such.

## Step 7: refine a finished transcript

**Idea:** an optional desktop step after the review, called *Refine*, that improves the
deliverables of a finished version **without transcribing again**. It reads the saved
`transcript.json`, the raw responses and the speech-detection data, so most actions take
seconds and need no model.

### Subtitle density

- Today one cue is one audio chunk (up to 15 seconds), too long to read comfortably at
  1.5x or 2x.
- Offer presets with a live preview over the player: **Relaxed** (today's cues),
  **Standard** (about 2 lines of 42 characters, at most 7 seconds) and **Dense** (one
  short line, about 2-4 seconds). Advanced fields: characters per line, lines, minimum
  and maximum duration, reading speed in characters per second.
- Split at sentence ends, then commas, then words. Place the new times on pauses found
  by the speech detector when possible, otherwise in proportion to the text length.
- These times are **estimates** and must be labeled as such. A forced aligner is a
  possible later option for word times; it needs its own model and measurements.
- Regenerate SRT and VTT as separate files (for example `transcript.dense.srt`) that
  record their settings. The original files and the job identity never change.
- Expose the same operation on the command line, for one version or many.

### Other actions that reuse the finished work

| Action | Needs | Note |
| --- | --- | --- |
| Find and replace names or terms, with a reusable glossary | Nothing | Saved as a corrected copy, with the list of changes |
| List low-confidence passages and jump to them in the player | Saved log-probabilities | The score is not calibrated: a reading aid, not an error count |
| Join chunks into readable paragraphs | Pauses already detected | TXT and Markdown only |
| Transcribe only selected passages again, with more context | ASR model, those chunks only | Show both texts and let the user choose |
| Chapters with times | Text model | Also usable as video chapters |
| Summary, brief and RAG document | Text model | See [below](#summary-and-information-extraction) |

## Review playback speed

**Idea:** 1x, 1.25x, 1.5x and 2x buttons in the review step, keeping the voice pitch and
remembering the choice, plus keyboard shortcuts for speed, pause and 5-second jumps.
Subtitles follow the media position, so they stay in sync at any speed.

## Recordings split into parts

**Idea:** treat a subfolder of `input` as one recording. Show the order and duration of
the parts and ask for confirmation, then produce one transcript with continuous times and
a mark where each part begins. Warn when two parts are identical files. Loose files stay
separate jobs and the original parts are never modified.

## Settings screen

**Idea:** a gear icon in the desktop app that opens a settings screen and writes the
configuration file, so preferences do not need manual TOML editing.

- First candidates: default output formats, default language, maximum chunk length
  and maximum subtitle length.
- `output_formats` already exists in the configuration file, but the desktop app
  starts from its own preselected formats. The app should read these defaults.
- Show which settings change job identity, since those cause a new transcription.
- Validate with the same rules as the command line, write atomically and preserve
  comments or keep a backup.
- Deleting a recording stays a per-run choice. Settings must not preselect deletion
  for files found in the input folder.

## Summary and information extraction

**Idea:** part of [step 7](#step-7-refine-a-finished-transcript): produce a short summary, highlights,
decisions or other extracted information from a finished transcript.

- The ASR model cannot do this: in a text-only check it repeated its input or returned
  nothing ([backend compatibility](backend-compatibility.md)). A separate text model
  is required.
- **Local first:** evaluate compact local text models, such as the Gemma family,
  through the same llama.cpp runtime. Choose the model from measured quality, Italian
  and multilingual results, speed and memory use.
- **External API, opt-in only:** an endpoint such as a hosted model could be offered
  as an explicit choice, clearly stating that the transcript leaves the computer. It
  must never be the default.
- **Memory:** on smaller GPUs the ASR model may need to be unloaded before the text
  model loads. Keep execution sequential and report which model and device were used.
- **Derived output:** write the result as a separate artifact, such as `summary.md`,
  recording model, prompt and source version. The raw transcript is never changed.
- **Resource check:** read total and free memory, the GPU limit and free disk space, then
  propose a model that fits, or none. Candidates to measure (Q4 GGUF file sizes, checked
  2026-12-23): Gemma 4 E4B 4.6 GB, 12B 7.2 GB, 26B A4B 14.6 GB, plus memory for context.
- **Outputs:** a half-page brief; a structured summary with topics, decisions, actions and
  open questions, each with its time in the recording; and a document for retrieval (RAG)
  with an introduction, metadata, glossary and passages split by topic with times.
- **Quality:** very long transcripts may not fit in one request, so this needs a
  chunked summarization method and a real evaluation of omissions and invented content.
  A summary must be presented as a draft to check against the transcript.
