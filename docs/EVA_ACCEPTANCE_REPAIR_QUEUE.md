# Acceptance repair queue — 2026-12-14
Based on user's latest feedback and the user-provided review by Vivi. Reviewer could not listen to SFX; exact counts/claims from that review are not independent verification. User explicitly accepts V2.1 walk as usable, not polished. Old full scene remains rejected. Latest checked Rig V2.1 run 49336549892 passed 6 geometry + 4 artwork tests, not production visual approval.

## Work order (no unrelated additions)
1. Character and motion integration: preserve V2.1 gait; refine original chibi model sheet, directional art and clean sleeve/leg silhouettes. Integrate new walk into actual scene using shared pose/prop anchor, distinct start-stop and direction handling; no old walk fallback hidden in accepted shots. Verify actual motion.
2. Duel: larger recognizable sword proportion, intentional one-shot arm/body poses, stable grip and sheath, closer framing where useful. Repair light blade/power/impact effects; do not obscure silhouettes. Render actual courtyard excerpt for inspection.
3. Offline SFX: remove rejected bell from cue sheet; source multiple redistributable commercial-use sound libraries with explicit licenses, prefer CC0; curated variation for steps, cloth, sword draw/swing/clash, impacts, magic, reactions and ambience. Store the actual files and license/provenance/checksum manifest in repo; default runtime no SFX download. Test offline and actual cue mix; listen or explicitly state listening limitation.
4. Emotional voice: prototype short same-character Thai lines in neutral, shock, shout with held vowel, confusion, fatigue, etc. Compare verified model capabilities and rights; keep spoken/display text separate; preserve tonal intelligibility and voice identity; sync expression/action; evaluate real audio. No unsupported emotion tags in TTS.
5. Regenerate same full short duel using verified pieces, check speech completeness and actual clip; user approval required. Only then resume 60-minute production planning.

This commit is scope/priority documentation and repo-name correction only. No renderer, audio assets, or full scene modified. No new build triggered intentionally. 
