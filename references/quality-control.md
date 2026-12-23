# Quality control

## Accuracy

- [ ] Part count equals the bill of materials for what is visible; nothing invented to fill space.
- [ ] Order and directions confirmed by someone who knows the product, or the piece is labelled illustrative.
- [ ] Every `ignore` and `axis` override has a stated reason.
- [ ] `plan_explode.py` exit code 0; after any hand edit, `check_plan.py` exit code 0.

## Readability (at the open hold)

| Check | Threshold |
|---|---|
| Visible fraction, hero and labelled parts (`fit_camera.py`) | >= 0.6 |
| Visible fraction, any unit | >= 0.3 |
| Smallest labelled part on screen | >= 3 % of frame height |
| Frame margin, every frame (printed by `blender_animate.py`) | >= requested margin, default 0.08 |
| Removal directions in use | <= 3 |

## Motion

- [ ] Order is legible at playback speed: cover the soundtrack and name the sequence after one viewing.
- [ ] No part starts or stops abruptly; no overshoot.
- [ ] Open hold >= 1 s; labels on screen about 0.3 s per word plus 1 s (a house rule, not a measured figure), on still parts only.
- [ ] Parts in the last frame are on their rest transforms. With a static camera the first and last images are identical; with the follow camera the step across the loop is no larger than a normal frame step.

## Picture

- [ ] Parts read against the background in every frame, including newly revealed inner faces.
- [ ] Small fasteners not lost to denoising: compare one frame at 4 times the samples.
- [ ] No fireflies or shadow pops as layers separate.
- [ ] Frame rate, size, colour management and codec match the delivery specification.
