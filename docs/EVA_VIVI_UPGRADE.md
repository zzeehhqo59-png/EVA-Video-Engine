# vivi-upgrade — motion, sword, action-timed SFX (2026-12-15)

Focused repair PR into `eva-thai-tts-test`. Original EVA chibi art, palettes and sprite
proportions are unchanged (hip/ankle/shoulder anchors are the same pixels).

## Motion in the real film renderer (eva_scene)
- walk_rig.py: trapezoid velocity root (short ease-in/out, constant cruise speed);
  steps scheduled by travelled distance; one foot moves per window, the other is planted
  at a fixed world pixel (sprite offsets are computed against the rounded root, so planted
  feet do not drift); 20% double support; half steps at start/stop so the walk begins and
  ends feet-together; leg bones 24.5 px so the neutral stance is nearly straight (knee
  offset about 8 px instead of 21 px); bob down on double support, up on passing; boot
  toe-off tilt.
- arm_rig.py: walk arms read the actual foot offsets; the forward arm bends and leans
  toward the facing direction, the trailing arm stays long and is painted behind the
  torso, so the arms no longer mirror outward. Automatic arm waving while speaking is
  removed (gestures come only from acting_cues.json). The continuous "attack" loop is
  replaced by a one-shot strike: guard, upright raise beside the head, chop, follow-through,
  back to guard.
- render_scene.py: blocking is a shared WALKS table (same behaviour as before). The girl
  strikes only while an authored slash/wind VFX cue is active and she holds the sword;
  otherwise she holds the guard.

## Sword and framing
- prop_motion.py: drawn blade 118 px (was 66) with a dark 3 px outline, bright edge line,
  wide gold guard and wrapped grip. While sheathed or being drawn the blade length tracks
  the extraction, so nothing pokes out of the scabbard.
- camera_cues.json: l13 (rush plus slash) and l16 (stumble) use a two-shot instead of a wide.

## Sound effects
- eva_scene/assets/sfx: the 16 files actually used, byte-identical to the archive members
  (sha256 in manifest.json), with ATTRIBUTION.txt. Kenney is CC0; Tuomo Untinen (Reemax) is
  CC BY 3.0, and its credit stays in the end credits. CI runs with EVA_SFX_OFFLINE=1. The
  archive download is only a checksum-verified fallback for local use.
- Physical sounds are derived from on-screen actions: a footstep for every real footfall
  of every walk (panned by position), a whoosh at the chop moment of each strike, an impact
  at the stumble dust and magic at the aura start. Bell and comedy stay on their narrative
  line. Effects ducking under speech is .32 (was .14, which buried them).

## Not done / still weak
- The sprite is still a frontal body moving sideways. Arm depth helps, but this is not
  Rig V2.1's angled projection. Integrating eva_motion's EvaluatedPose is the next step.
- The rejected bell sound is unchanged (needs a new licensed recording, see
  EVA_ACCEPTANCE_REPAIR_QUEUE.md). Nobody has listened to the SFX mix yet.
- Footstep timing now depends on walk_rig.py and vfx_cues.json. Consider adding them to
  eva-scene.yml paths.
