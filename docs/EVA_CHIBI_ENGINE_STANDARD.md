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

## Status vs. target
- Current implementation has arm FK, articulated leg IK and foot-locking prototypes, natural pacing and a recorded SFX import attempt. The latest V4 run must be checked before claiming these features passed.
- Arm IK, authored gesture library, fully configurable rig/asset pipeline, reusable character profiles and genre-independent scene orchestration are planned improvements, not completed features.
- The proof-of-concept three-minute scene passed technical QA, but user flagged dead air, poor SFX, walking and unclear sword. Treat these as real acceptance feedback.
- Preserve existing references in eva_scene/ANIMATION_GUIDE.md and consult EVA_VIDEO_AI_HANDOFF.md before video production. Use only zzeehhqo59-png/Speaker branch eva-thai-tts-test; never main.
