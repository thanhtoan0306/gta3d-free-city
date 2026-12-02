# Storyforge Local

Local-first, browser UI for turning a source video into an editable, narrated vertical timeline MP4. Model inference and rendering stay on this PC. The browser interface is served only on `127.0.0.1`.

## On this PC

- Windows 11; NVIDIA RTX 5060 with 8 GB VRAM.
- Python 3.12, `faster-whisper`, VieNeu-TTS v3 Turbo and imageio-ffmpeg are present.
- Locally cached models: `mobiuslabsgmbh/faster-whisper-large-v3-turbo` and `pnnbao-ump/VieNeu-TTS-v3-Turbo`.
- There is not much free system RAM at the moment. Close memory-heavy apps before transcription or rendering. The TTS uses CPU/ONNX where CUDA PyTorch is unavailable.

## Run

Double-click `RUN_STORYFORGE.bat`; the local page opens at <http://127.0.0.1:8765>.

1. Choose a source video (MP4/MOV; up to 1.5 GB; keep projects to ~10 minutes for the one-hour target).
2. Analyze speech offline with Faster-Whisper Large-v3-Turbo. The original video remains available as an on-page preview; the browser never uploads it to the internet.
3. Edit the transcript, choose VieNeu Vietnamese TTS, or retain the original source speech and music.
4. Download the resulting MP4 from the link. Voice cloning is intentionally not exposed in this initial version.

On this PC, offline speech recognition of the 2:02 sample took about 66 seconds on CPU because CUDA/cuBLAS is missing from the current Python environment; the app falls back automatically. First ONNX TTS initialization took about 9 seconds and a short voice sample about 9 seconds to synthesize. Allow several additional minutes for a full-length narration and final render. The one-hour target is realistic for a short source video on this machine when it is not memory-constrained, but cannot be guaranteed for arbitrary lengthy scripts or a heavily loaded PC. The generated video is a new 720x1280 / 30 fps timeline treatment with editable caption text; it does not recreate pixel-identical motion graphics or verify factual claims. It loops and softens the source image as the background, preserving source context without trying to reproduce the original edit exactly.

Projects and derived files are written to `projects/`. Transcripts, generated narration and final MP4 remain there until manually removed. The uploaded source is temporarily staged there during analysis, then automatically deleted. Keep a copy of project files you need before clearing that folder.

To inspect/install dependencies if needed: `python -m pip install -r requirements.txt` (internet needed only for missing packages; cached models are set to offline mode). The FFmpeg binary bundled via imageio-ffmpeg is used locally.
