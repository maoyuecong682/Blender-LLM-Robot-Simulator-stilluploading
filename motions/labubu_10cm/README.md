# cute_shy_wave

`cute_shy_wave.motion.json` is the authoritative six-joint, six-second motion for the 10 cm Labubu robot. It performs a small shy wind-up, turns and tilts the head, gives three soft right-arm waves with a restrained left-arm response, briefly raises both arms with a head bounce, then returns every joint to zero.

The file binds to `urdf/labubu_10cm/labubu_10cm.urdf` by robot ID and SHA-256. All knots have zero velocity and acceleration, so every boundary is C2 and the zero-valued endpoints are loop-compatible. Default playback holds before time zero and after six seconds; pass the evaluator's explicit loop option when continuous repetition is desired.

Validate and inspect it from the repository root:

```bash
python3 -m unittest tests.unit.motion.test_trajectory -v
```

In Blender, load a scene built from the same 10 cm URDF and its matching Robot Description:

```bash
blender path/to/labubu_10cm.blend --python blender/play_motion.py -- \
  --description path/to/labubu_10cm_description.json
```

The playback script maps scene frames to seconds using the scene FPS. `blender/bake_motion.py` creates a deterministic compatibility animation at a requested FPS; the baked F-Curves are not motion truth.
