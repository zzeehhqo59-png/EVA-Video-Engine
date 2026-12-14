# EVA video development checkpoint
This branch is a development pipeline, not a certified feature-film renderer.

- Narration remains Thai Som for the existing Nile regression clip. The shared registry supports the seven previously auditioned voice IDs; multi-character scene rendering is not yet connected.
- Audio mixing is sample-aligned with offline music ducking and fixed peak headroom. It intentionally does not claim a measured LUFS target.
- QA retains ASR thresholds and ending checks, adds speech-tail signal checks, and preserves original/mixed/decoded audio and timeline in a diagnostic artifact even if final QA fails.
- Regression tests use synthetic signals; the GitHub run is required for real TTS/AAC validation. ASR is not human listening approval.
- Manifest validation defines per-character voice mapping, display/spoken text and SFX cues anchored to lines. Asset loading, license registry and multi-character scene renderer are next steps.
- Film target: 60 minutes, 16:9, intro, credits, post-credit scene; not yet tested. No commercial voice rights are asserted.
- Never upload restricted SFX source files to a public repo. Only use verified license/attribution metadata.
