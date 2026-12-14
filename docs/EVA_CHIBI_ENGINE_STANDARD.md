# EVA Video Engine — reusable 2D chibi production standard
Updated 2026-12-14. User-approved direction: future videos may have different genres, but retain reusable 2D chibi characters and animation technology. Do not assume all stories are cultivation fantasy.

## Separate reusable engine from story content
- Engine: timeline, audio-first synthesis, ASR and final mux QA, articulated 2D character rig, camera, compositing, subtitles, SFX, music and credits.
- Project: cast, costume, hair, palette, props, background, story and voice assignments, genre-specific animation cues. Keep stable character IDs, and expose configurable body proportions, pace, scale, costume and props.
- Default aesthetic: expressive original 2D chibi; simple stylized proportions, readable silhouette, short limbs, lively but purposeful movement. Code-drawn or optional generated image assets can share the same rig. No image generation required until the user approves that approach. Avoid copying existing characters and copyrighted assets.
- The current Python/Pillow/FFmpeg renderer is the baseline. Do not add 3D or migrate to a game engine without measurable justification. Evaluate references for fit, license, maintenance, runtime, output quality and reuse before integrating.

## Animation knowledge to retain
- Walk cycle: contact, down, passing, up; alternating support/swing, opposite arm movement, fixed ground contact, weight shift, smooth start/stop, distance-based root movement. Chibi adaptation rather than adult human gait. References: https://openlab.bmcc.cuny.edu/mmp260-1301-f2019/week-7/ and https://www.animationmentor.com/blog/tutorial-animating-human-walk-cycle/
- Arm rig: shoulder, elbow and wrist; forward kinematics for normal gestures, inverse kinematics for reaching and holding props; keyframes for expressive gestures, preparation/action/recovery; avoid continuous repetitive waving; conceal joint seams beneath sleeves and layer front/back limbs correctly.
- Arm/rig references: https://esotericsoftware.com/spine-ik-constraints ; https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html ; https://docs.godotengine.org/en/stable/tutorials/animation/cutout_animation.html . Use principles as reference, not proprietary runtime or assets without license review.
- Reusable motion library target: idle, talk, blink, walk, run, turn, stop, reach, point, wave, bow, arms crossed, surprise, hold object, attack/recovery. Each should be data-driven and genre independent. Foot contact and object attachment need regression tests.
- Props must read immediately at viewing scale; sword has distinct blade, guard, grip, tip and stays attached to the hand. This principle applies to phones, cups, tools and other genre-specific items.
- Keep motion tests and previews independent from TTS where practical. Inspect real frames and clips, not merely green workflow status.

## Audio and pacing
- Audio before visuals. Natural pauses instead of filling target runtime with dead air; target duration should come from content. Test actual speech completeness, tail signal and final MP4; never weaken QA just to pass.
- User rejected basic synthesized sound effects. Prefer curated free recordings with verifiable licenses and credits; use ambience, action-timed cues, stereo and speech ducking. Review quality by listening where possible.
- Voice library retains all seven auditioned voices, with Thai Som as the preferred narrator. Verify commercial rights separately for each model and asset. No paid services without approval.

## Current quality status and priorities (2026-12-14)
- User verdict on Rig V2.1: walking is usable, not polished; do not discard it or restart locomotion research. Integrate carefully into the existing duel with style-preserving character art improvements. Existing full film still uses old motion; do not claim this fixed until actual film review.
- Character visual design needs improvement, retaining original 2D chibi identity. Improve faces, hair, clothing, hands/feet and angled views; preserve movement already accepted as usable.
- Existing sword too small in wide shots; improve readable scale, shot framing, intentional arm movement, shared prop anchor, and visual sword light/power/impact effects on the original courtyard. No arbitrary particle overload.
- User rejects current bell sound and other poor SFX. Curate recorded assets from multiple free sources; verify commercial use AND redistribution in a public repository, per-asset provenance and attribution. Store vetted ready-to-use audio inside this repo; no recurring external SFX fetch in normal builds. Do not import indiscriminately; keep a manifest, checksums, variants, and a bounded library. Reject unverified, NC, ND where adapted, or terms forbidding standalone redistribution. 
- Expressive Thai dubbing: investigate existing voice capability and free alternatives; test actual emotional delivery, elongated words, surprise, shouting, hesitant pauses and emphasis, with original voice identity and Thai tones/clarity. Do not claim pitch/rate processing alone produces acting. Audio-first, actual final audio QA unchanged.
- Freeze unrelated feature expansion and long-form production until the existing short film passes user review. Prioritize integrated character/motion, sword/staging/VFX, offline SFX and expressive voice. Build, engineering QA, visual/audio review, and user approval are separate. No feature count or green badge substitutes for quality.
- Preserve existing references in eva_scene/ANIMATION_GUIDE.md and consult EVA_VIDEO_AI_HANDOFF.md before production, overriding outdated repository references. Use only zzeehhqo59-png/EVA-Video-Engine branch eva-thai-tts-test; never main. Speaker is unrelated.
