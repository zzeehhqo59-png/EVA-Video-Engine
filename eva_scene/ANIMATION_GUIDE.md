# EVA animation reference and suitability guide

## Chosen approach
The film is an offline 2D chibi animation (Python/Pillow/FFmpeg), not an interactive 3D game. Keep the renderer; use established techniques, not entire unrelated engines.

| Reference | Use in EVA | Exclude |
| --- | --- | --- |
| https://openlab.bmcc.cuny.edu/mmp260-1301-f2019/week-7/ | contact/down/passing/up, alternating steps and timing | manual Flash authoring workflow |
| https://www.animationmentor.com/blog/tutorial-animating-human-walk-cycle/ | planted feet, root translation, avoid knee pops | 3D-specific editor setup and human proportions |
| https://docs.godotengine.org/en/stable/tutorials/animation/cutout_animation.html | articulated limbs, IK for feet/hands | runtime Godot dependency |
| https://marionettestudio.com/how-to-animate-a-walk-cycle/ | pose sequencing and 2D silhouette | copying example assets |

## EVA-specific rules
- Short steps for chibi bodies; default maximum 28 px per step at the current sprite scale.
- Each support foot remains fixed in world space until its swing; the other leg lifts.
- Analytic two-link leg IK with fixed lengths; body weight shifts without bouncing planted boots.
- Walk paths are tied to action beats, not restarted when each subtitle changes. Stop and settle both feet before talking in place.
- Rendered coordinates quantized to one pixel for cache efficiency. Full-resolution look, gait personality, reverse walking, cloth and shoe readability still require visual review.
- The test verifies ground contact and lengths; a real GIF is emitted before speech/SFX synthesis, even if later network or audio QA fails.
- Sources are used as teaching references; implementation and artwork are original. Do not download copyrighted course graphics or include unrelated third-party code without checking licensing.
