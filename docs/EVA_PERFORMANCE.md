# Faster development workflow
- Preview on every graphics/core change: no neural voice or SFX download, no full render. Outputs actual GIF, weapon poses, subtitle image, timing JSON. Not a final movie or audio QA pass.
- Full render on audio/manifest/workflow changes; manual workflow dispatch for graphics-only final approval. Newest full build replaces older full build. All QA remains mandatory.
- Correct repo after rename: zzeehhqo59-png/EVA-Video-Engine, branch eva-thai-tts-test. Never use the new Speaker repo.
- Previous run 49302174026 failed BadZipFile after speech 26/26; run 49306835747 failed checkout after rename. Both already completed; no active old jobs to cancel at time of change.
- SFX validated before heavy dependencies or speech. Official pack URLs may change or return HTML; log URL, check ZIP, try current same-source link. Still fail closed if assets unavailable. File-name mappings and live downloads need verification.
- Persist pip, HF and validated speech caches; source and final ASR still run. Speech cache keys include text, voice, engine, rate, package version and explicit model epoch; bump epoch when model weights change. Upstream TTS weights are not immutable-pinned yet. No generated audio from a failed source check enters cache.
- Time limits per stage and elapsed-time JSON; save diagnostics even on failure. Cache reuse and real speedup must be measured on subsequent runs. No claim of incremental scene rendering yet.
