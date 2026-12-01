# Presenter lip-sync integration plan

## Decision

Use MuseTalk 1.5 as the first open-source audio-driven lip-sync candidate for the creator's own, explicitly authorized presenter footage. Keep the existing six-scene renderer as the no-GPU fallback. Do not upload the creator's source video to this public repository.

Official project: https://github.com/TMElyralab/MuseTalk

## Important execution boundary

Do not use Google Colab managed runtimes as an unattended lip-sync/deepfake worker. Google's Colab FAQ explicitly lists creating deepfakes among prohibited activities on managed runtimes. Free GPU availability and runtime duration are also not guaranteed.

This means the current GitHub Actions CPU runner cannot silently invoke Colab as a GPU backend. A future GPU backend must be a user-controlled local NVIDIA GPU or a hosting provider whose current terms explicitly permit this use. It must be opt-in and must not require paid services under the zero-budget policy.

## MuseTalk 1.5 notes

The upstream README documents:
- Audio-driven lip synchronization from an input video and audio file.
- Python 3.10 and CUDA 11.7 recommended for the upstream environment.
- FFmpeg requirement and model-weight downloads.
- Inference configuration fields including video_path and audio_path.
- A 256x256 face-region processing path.
- Reported 4 GB VRAM testing for the Gradio demo in fp16, with an example eight-second render taking about five minutes on an RTX 3050 Ti laptop GPU.
- Known limitations: facial details such as moustache/lip shape/color may not be perfectly preserved, and frame-to-frame jitter can occur.
- The project states its code is MIT licensed and its trained models are available commercially; other component/model/data licenses must still be checked individually.

Do not assume the creator's 25-second source clip is sufficient for every script. The pipeline must trim narration into suitable segments, avoid stretching a short source clip unnaturally, and reject low-quality lip-sync output.

## Planned production flow

1. Generate and fact-check the daily script.
2. Generate narration audio.
3. If an explicitly configured, policy-compliant GPU worker is available, send only the required source clip and narration to that worker.
4. Run MuseTalk 1.5 and return a rendered presenter segment.
5. Run local checks for duration, frame rate, audio, face visibility and synchronization quality.
6. Composite approved presenter sections with topic-specific technical cutaways, captions, music/SFX and branded transitions.
7. If the GPU worker is unavailable, times out, or fails quality checks, use the existing six-scene motion-graphics renderer. Clearly label the result as a graphics-only fallback in its metadata.
8. Never publish automatically; Instagram publishing remains disconnected.

## Privacy and asset handling

- Keep the original presenter video out of the public Git repository and GitHub Actions logs/artifacts.
- Store it only in a private, access-controlled location chosen by the creator.
- Send the minimum required media to any GPU worker; delete temporary inputs and outputs according to a documented retention policy.
- Never use another person's face or voice without their authorization.
- Do not claim a successful presenter render unless the output was actually generated and inspected.

## Current status

This document records the architecture decision only. MuseTalk is not yet installed, the source video is not uploaded to the repository, no GPU worker is configured, and no AI-presenter reel has been generated or quality-tested. The existing graphics-only pipeline remains the active fallback.
