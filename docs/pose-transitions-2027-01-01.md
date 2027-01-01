# T06 · real rig transitions, 2027-01-01

Use the pinned CC0 RobotExpressive asset and retrieval instructions in [the learned-motion report](../reports/v1.0.1/host/learned-infill/). From repo root:

    OPENBLAS_NUM_THREADS=1 python -m tools.transition_case --asset out/real-motion/RobotExpressive.glb --out out/actual-transition

[Contact/continuity record](../reports/v1.0.1/host/full-transition/report.json) · [16 side-by-side rendered states](../reports/v1.0.1/host/full-transition/compared.webp). Top row: live previous and new clips cross-faded, not a frozen source. Bottom: full local-TRS offsets with a 95% response horizon matched to the finite crossfade. These are full-mesh CPU renders with one orthographic camera, before optional ground locking, not perceptual signoff.

Five real artist clips, 74 nodes, 324 eligible-start rows. Keep both feet positions/velocities, pelvis velocity and three 3D future root offsets in the canonical forward actor frame. Signed action labels, required support feet, nearby-frame and tail exclusion, normalized weights and a clip-change penalty constrain the nearest row. Independent exhaustive search checks the bound-based result; on this small case bounds prune no legal rows, so **no search speedup is claimed**. Source is in place: world movement and the mapping to 1.75 m standing height are application-authored, and contacts use an explicit foot-controller height threshold, not mocap truth.

A shortest-arc rotation-vector spring cannot simply subtract the two angular velocities: dynamic target orientation also rotates its contribution. Solve the SO(3) left-Jacobian linear system for the initial derivative of the offset. A noncommuting random-rotation control checks that the usual naive subtraction fails. Capture the actually composed pose and velocity at interruptions instead of snapping back to the first source. Across four cuts inertia has finite-difference angular-velocity jumps below 0.004 rad/s. Its acceleration can be larger than crossfade; this is deliberately measured, not claimed smooth in second derivative.

Independent FK of the skin-bound foot pivots verifies 90 planted samples in six intervals with two contacts crossing state cuts. Without contact locking the worst displacement is 0.733 m under the authored trajectory; with locking it is numerical roundoff. Leg-tip alignment (different nodes on this artist rig) is not certified by that measurement. No device or independent visual review is implied.

Skin-weight audit: normalized non-unit source rows before rendering. All poses reran; the numeric report is byte-identical, the rendered comparison changed. [Cross-case correction evidence](real-hand-weights-2027-01-01.md).
