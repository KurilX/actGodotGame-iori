# Ori / movement cells

> Historical revision. For current gameplay clips, source and validation, see [Ori · full action tree](../ori_volume/README.md). Running this legacy entry now invokes the full-tree builder to preserve the shared attack hand-offs.

`build.py` (Python 3 standard library) rebuilds the eight non-attack clips in
`art/characters/ori/frames`. Run `python tools/ori_motion/build.py` from any
directory. The 48 attack cells, collision boxes, input windows, velocity and
damage are not authored here.

- **Idle**: fixed boots, rising shoulders, delayed hair tips, a two-cell blink.
  Cell zero is copied byte for byte from the approved light-attack hand-off
  (`ori_atk1_0.png`), so both light and heavy chains still land on one silhouette.
- **Run**: contact, lift and passing drawings, with a lighting/weight exchange
  on the second step. The torso faces the same way throughout.
- **Jump**: three ascending and three descending drawings selected by the
  existing vertical-velocity thresholds. The apex is not the landing pose.
- **Land**: contact, squash, rebound, then straighten inside the existing
  80 ms landing window; short frames can be skipped at low frame rates.
- **Dash**: crouch, extend, slide and recover inside the original dash timer.
- **Gain**: gather, look up, open palms, settle. Movement still works during
  the visual overlay; damage or a new action takes priority.
- **Hurt / defeat**: recoil, fold, settle. The existing invulnerability period,
  damage, retry logic and timing are independent of these drawings; a campaign
  failure overlay can cover the later defeat frames.

`poses.txt` is the editable, palette-indexed 100 px key-pose source (one
letter per solid pixel, dot for alpha); the final pixel grid is expanded 3×.
Key drawings were created with built-in ImageGen using the game's canonical
idle and running Ori references, then sampled into the project palette, posed,
timed, grounded and rendered deterministically. The brief asked for 12 matching
poses in a transparent 4×3 sheet: ready, three running gaits, takeoff, apex,
descent, crouch, dash, raised palms, recoil and kneeling defeat. No external
character or artwork is required to rebuild the frames.

After Godot import, `python tools/check_thread.py --godot PATH --full` includes
`verify_ori_motion.gd`: it exercises the actual campaign player, including
movement inputs, six velocity-driven air frames, land, pickup, dash, damage
and the hand-off back to held run. The older `verify_ori_attack_art.gd`
separately checks all seven untouched attacks.
