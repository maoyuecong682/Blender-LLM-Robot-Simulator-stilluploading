# Continuous motion format v1

The JSON format `robot-motion-quintic`, version 1, is the authoritative motion representation. Blender keyframes and other sampled exports are derived artifacts.

Required top-level fields are `format`, `version`, `name`, `duration`, `time_unit`, `angle_unit`, `float_model`, `robot`, `joints`, `interval_rule`, `playback`, and `segments`. `robot` contains the URDF robot ID and lowercase SHA-256. The declared joint array is ordered and must exactly match the six controllable joints for this robot.

Each segment stores `t0`, `t1`, and a `coefficients` object containing exactly one six-number array per joint. For normalized time `u = (t - t0) / (t1 - t0)`, the array `[c0, ..., c5]` means:

```text
q(t) = c0 + c1*u + c2*u^2 + c3*u^3 + c4*u^4 + c5*u^5
```

Numbers are evaluated as IEEE-754 binary64. The reference evaluator uses Horner order from `c5` to `c0`. Intervals are left-closed/right-open; only the final interval includes its right endpoint. `playback.before` is `hold`; `playback.after` is either `hold` or `loop`. A caller may explicitly request looping when a file declares `loop_compatible: true`.

Files must cover `[0, duration]` without gaps or overlaps and contain every joint in every segment. The validator requires position, velocity, and acceleration continuity and can verify the URDF hash, the Robot Description identity, complete joint coverage, and joint limits. Optional `markers` attach semantic labels to times without affecting evaluation.
