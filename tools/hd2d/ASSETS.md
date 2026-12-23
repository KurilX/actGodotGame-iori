# Iori · HD-2D chapter landmark kit

These are original modelling sources, not third-party models. Each zone has a distinct, full 3D silhouette; the regular runtime can light or rotate the real mesh. Each 256×256 transparent fallback is an orthographic Blender render of **the same mesh**, not a substitute for the interactive room geometry. No gameplay collision or navigable platforms exist in these assets.

- `build_landmarks.py`: modelling, materials and fallback renderer. Blender 4.5.18 LTS, CPU Cycles, two threads; no external dependencies or downloaded textures. Palettes and order come from `levels/thread.json`.
- `check_landmarks.py`: actual exported GLB re-import, mesh/material/node budgets, triangle area, dimensions, grounded pivot, transparent silhouette and luminance range checks. The 256px fallback is camera-framed to fill ~89% of its width or height and is artwork, not a collision reference.
- Units are metres; identity scale, base near zero. Godot +Y is up and +Z is the face. A high-left/front key reveals bevels and faces; a broad cool fill keeps the shaded side readable. The fallback camera is slightly above the object and approximately 12° off-axis. Flattened Planar outlines, broken arches, metallic inlays and textile motifs echo the 2D game. Textured screen overlays and HUD characters remain a separate concern.
- One mesh per GLB, 4–5 material surfaces, no collision, animations, texture dependencies or external buffers. The final 12 GLBs total 583,864 bytes. The final 12 rendered PNGs total 865,135 bytes (unimported source sizes; not a loaded-memory benchmark).
- Visual review corrected tilted fungus crowns and coplanar plinth caps, then raised offline sampling to 48 for cleaner highlights. See the runtime test and deployment evidence separately.

## Rebuild and verify

From repository root with Blender on PATH:

```sh
blender -b --factory-startup -t 2 --python-exit-code 2 -P tools/hd2d/build_landmarks.py
blender -b --factory-startup -t 2 --python-exit-code 2 -P tools/hd2d/check_landmarks.py
```

To rebuild one chapter, append `-- --zones 1` to the first command. Hashes below identify this checkout's exact shipping sources; different Blender/codec versions are not expected to give byte-identical exports or renders.

## Asset manifest

| Chapter | Geometry motif | Triangles | GLB SHA-256 | PNG SHA-256 |
|---|---|---:|---|---|

| 01 | Cracked porcelain moon gate and hanging bell | 1328 | `cda0206705d4476c28a5e71716c7fc2b512035a08646bd834d9f1d6b1f81d559` | `fbe644ed346cef08aa86d99f29d355701047a469852080f4516b572724131adc` |
| 02 | Bioluminescent spore lanterns | 1164 | `b214819568ab47d7997ce5257dc49a0deb1095ce67b96939a5821a341c1e6a52` | `80b4f55c9a60a3f9c622c4d863d8f38e8fe691176b29369bd742f226c104e40d` |
| 03 | Banded copper crucible and overflow pipes | 688 | `39d71c7cfe1033c852c7cad9c75519ac3ad74025953fb2b5ca80f36441d8d586` | `9b1402ddb5576dae199add9ea4cde4777883deb3d989e27512d0a6e7ad2eea2e` |
| 04 | Frozen bell pavilion | 1000 | `6da4fcf6b278e2637e7b7194d2b1ef29afd70033a781b913dc8fcc8960686ba3` | `d02642ad64ee5da4c5f824b8415510dad368409267e7ed731ce942852d48f5e8` |
| 05 | Calibrated tidal lock | 792 | `81d8d79420965f2fc54f63f5ce6442c0350f90d93fb785fa58e90e96077e2caa` | `fe9c13131f0caa3329c9579174e6ed4ace3db0b1d0e3745bcc8a5a274a900b8f` |
| 06 | Ruined sundial and gnomon | 740 | `8425bb3cd1965403cc8a2efd67ba6c86844486075ee581576e9d4d20996d72b5` | `ffd851a0ac3aeb64016343412e13b16ad12ee3628614306ceacaea1721f6e909` |
| 07 | Forked flowering graft tree | 808 | `a66ff578a865b6c4e603ea0e5c6212b463af7d347114c0025aa1fa2663e971b8` | `e51e7f7839f7980b13f2e63abe0b42d5186085066941a0f6e4c1e5bd7671a868` |
| 08 | Port sail mill | 380 | `1daeeef3e453c18ea2dd6e88b8002988e86d73df13c15fc191dd31354f7e2cba` | `a15231e2c70196e059fccb91da1a7d04a848551edb2caa8049e39df328d24d9b` |
| 09 | Unbound gilded folio | 804 | `53acfadac484c210d86354f67847e180b50fea2b07c2510cb98592cf3c6f770e` | `60eeaefd9ce19f93c440cacd405952f7a59927e12190e92d231ae10168fa3cc6` |
| 10 | Mirror geode | 310 | `d131bdc8dc7ec6643a7f193f5a6e79b06f150e482d8fbe7d4af7c7996ea025eb` | `ee2a7e777c2ffbd02ff43c0a6e5b028667966715ff295073002ff874ec7bc779` |
| 11 | Three-axis armillary | 1372 | `6538d6ad78557ba69dd80488da50889d45e20d7142370fb9981b86c910c86f3d` | `119fea983c891230731faae3085f9e5ca5a48ee8154a5d1fce1d411c5cb60d7e` |
| 12 | Dawn weaving loom | 956 | `27e85e32276c7a9f37e8843b591a83dd6ad1c0bcca2828fce02892afc5fb6efb` | `35e4a132c05b17261436dfed7a8f51b967116074ac36cf33325e3e4269341303` |

## Method references

Consulted for workflow only; no external specialist scripts or assets ship in this library:

- [Scenario: Hard Surface](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-hard-surface/SKILL.md): design bevels/trim wide enough to catch light; preserve flat planes; review raised edges and silhouette in renders.
- [Scenario: Lighting / Rendering](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-lighting-rendering/SKILL.md): motivated key and opposing fill, judging scene value separation on the actual render. The numerical check uses the 10th/90th percentile on opaque silhouette pixels.
- [Scenario: Export](https://github.com/scenario-labs/skills/blob/main/skills/dcc/blender/scenario-blender-export/SKILL.md): metric dimensions, grounded pivot, standard GLB materials and actual re-import measurement. These scripts use Blender 4.5 LTS-compatible calls, not the skill's 5.2 sample tooling.
