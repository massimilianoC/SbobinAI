# Third-party notices

Third-party parts keep their own licenses, which prevail for those parts over the license of
SbobinAI. There are two groups: parts that setup downloads, and parts inside the desktop
packages. This repository contains only the two fonts and the license texts in
[`packaging/licenses`](../../packaging/licenses).

## Downloaded by setup

SbobinAI does not include model weights or model servers. Setup downloads them from their
publishers after your consent; each download is pinned to an exact version and verified by
SHA-256 (see [`resources.json`](../../config/resources.json)).

| Component | Used for | License | Source |
| --- | --- | --- | --- |
| Qwen3-ASR 1.7B and 0.6B (GGUF conversions by ggml-org) | Speech recognition models | Apache-2.0 | [Qwen](https://huggingface.co/Qwen), [ggml-org 1.7B](https://huggingface.co/ggml-org/Qwen3-ASR-1.7B-GGUF), [ggml-org 0.6B](https://huggingface.co/ggml-org/Qwen3-ASR-0.6B-GGUF) |
| llama.cpp (Metal, CUDA, Vulkan and CPU builds) | Local inference server | MIT | [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) |
| NVIDIA CUDA runtime libraries (cudart package published with llama.cpp) | GPU execution | NVIDIA CUDA EULA (proprietary) | [NVIDIA CUDA Toolkit EULA](https://docs.nvidia.com/cuda/eula/) |
| Silero VAD (ONNX) | Speech detection | MIT | [snakers4/silero-vad](https://github.com/snakers4/silero-vad) |
| FFmpeg for Windows (BtbN LGPL build), desktop package only | Audio and video, as a separate program | LGPL-3.0-or-later | [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) |

## Installed by you or by pip

| Component | Used for | License |
| --- | --- | --- |
| FFmpeg (Homebrew, winget or your own) | Audio and video, as a separate program | LGPL-2.1+ by default; GPL-2.0+ or GPL-3.0 for builds with GPL parts. See [ffmpeg.org](https://ffmpeg.org/legal.html) |
| Microsoft Visual C++ v14 Redistributable (X64), for the Windows desktop package | Runtime of the speech engine and of speech detection. Setup checks it and opens the [Microsoft page](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist) when it is missing | Microsoft terms, accepted by you in its installer |
| ONNX Runtime, NumPy, pywebview, psutil and their dependencies | As in the table below | As in the table below |

## Inside the desktop packages

The complete texts are in `licenses/THIRD-PARTY.txt` of each package and in **License** in the
app. The exact versions are in [`packaging/sources.json`](../../packaging/sources.json).

| Component | Package | License |
| --- | --- | --- |
| CPython 3.14 (python-build-standalone) | Both | PSF-2.0 |
| OpenSSL 3 | Both, in Python | Apache-2.0 |
| bzip2, Expat, libffi, mpdecimal, zlib, zlib-ng, Zstandard | Both, in Python | bzip2, MIT, MIT, BSD-2-Clause, zlib, zlib, BSD-3-Clause |
| SQLite, XZ Utils (liblzma) | Both, in Python | Public domain |
| libedit, libuuid, ncurses | macOS, in Python | BSD-3-Clause, BSD-3-Clause, MIT-style |
| ONNX Runtime 1.32 | Both | MIT, with its own third-party notices |
| NumPy 2.5 | Both | BSD-3-Clause and other permissive licenses; the Windows build includes OpenBLAS (BSD-3-Clause) and the GCC runtime library (GPL-3.0 with the GCC Runtime Library Exception) |
| Protocol Buffers | Both | BSD-3-Clause |
| FlatBuffers | Both | Apache-2.0 |
| packaging | Both | Apache-2.0 or BSD-2-Clause |
| pywebview | Both | BSD-3-Clause |
| Bottle | Both | MIT |
| proxy_tools | Both | MIT in its metadata; code from Werkzeug, BSD-3-Clause |
| psutil | Both | BSD-3-Clause |
| typing_extensions | Both | PSF-2.0 |
| PyObjC (core, Cocoa, Quartz, Security, UniformTypeIdentifiers, WebKit) | macOS | MIT |
| FFmpeg 8.1.4, unmodified, as separate programs | macOS | LGPL-2.1-or-later |
| LAME 3.100, unmodified, in FFmpeg | macOS | LGPL-2.0-or-later |
| pythonnet, clr_loader | Windows | MIT |
| cffi, pycparser | Windows | MIT-0, BSD-3-Clause |
| Microsoft WebView2 SDK libraries, in pywebview | Windows | BSD-3-Clause |
| Microsoft Visual C++ runtime, only the copies that are part of CPython (`vcruntime140.dll`, `vcruntime140_1.dll`); the copy inside the NumPy wheel is removed | Windows | Microsoft Distributable Code (proprietary) |
| simple_launcher, from distlib | Windows | PSF-2.0 |
| Lilita One and Nunito fonts | Both | SIL Open Font License 1.1 |
| Test recording: John F. Kennedy, 1961 inaugural address | Both | Public domain |

The sources of FFmpeg and LAME are at the addresses in `packaging/sources.json`; the package is
built from them, unmodified, by `packaging/build-ffmpeg-macos.sh`.

## Credits

The segmentation algorithm follows the approach of Silero VAD's
`get_speech_timestamps` and of faster-whisper's VAD wrapper (MIT), credited in
the source code.
