# vox-2-rome — "How Rome Took the Mediterranean" (history-map vox short)

38s vertical (1080×1920) · voice: ElevenLabs Liam (through DeepSpace) · no burned captions (the
place chips and year card carry the words) · bed: library `docu-pluck` · 15-cue SFX plan.

## The map is data, not a picture

An AI image cannot draw a historical border: asked for "the Roman Empire", it paints today's
countries or invents a shape. So every map layer here is real geography, projected by
`lib/map.tsx` and drawn as SVG:

| layer | source | licence |
|---|---|---|
| land + coastlines | Natural Earth 1:50m land | public domain |
| Rome, 60 BC | Ancient World Mapping Center `roman_empire_bce_60` | ODbL 1.0 (credit AWMC) |
| Rome, AD 117 | Ancient World Mapping Center `roman_empire_ce_117_extent` | ODbL 1.0 (credit AWMC) |
| Rome, 264 BC | the Italian mainland of the 60 BC layer, cut south of the Arno–Rubicon line | approximation |

Built with `tools/geo_layer.py` into `remotion/src/lib/geo/`. AWMC has no layer for 264 BC
or for the steps between 60 BC and AD 117, so the map shows three states; the narration names
the steps in between. Credit when publishing: "Map data: Ancient World Mapping Center (ODbL),
Natural Earth."

## Facts (checked)

- 264 BC: start of the First Punic War; Rome controls peninsular Italy south of the Arno–Rubicon.
- Sicily 241 BC; Carthaginians out of Spain 206 BC; Carthage destroyed and Greece taken 146 BC;
  province of Asia 133 BC.
- Gaul conquered 58–50 BC; Egypt annexed 30 BC after Cleopatra; Claudius invades Britain AD 43.
- AD 117: largest extent, at Trajan's death. Romans called the Mediterranean *mare nostrum*.

## Beat sheet

| t (s) | beat | on screen | VO |
|---|---|---|---|
| 0–5.5 | HOOK | Title + map; camera dives to Italy; 264 BC Italy spreads from Rome; ROME chip | In 264 BC, Rome ruled most of Italy, and nothing beyond it. |
| 5.9–11.8 | CARTHAGE | CARTHAGE chip; camera pulls back; 60 BC extent starts flowing out from Rome; SICILY, SPAIN chips | Then came Carthage. Three wars for the sea won Rome Sicily, Spain and North Africa. |
| 12.2–18.9 | EAST | GREECE, ASIA MINOR chips; year card turns to 60 BC | Greece and Asia Minor followed. By 60 BC, Roman land wrapped around most of the Mediterranean. |
| 19.3–26.1 | WEST | Camera widens; AD 117 extent spreads (lighter red); GAUL, EGYPT, BRITAIN chips | Caesar conquered Gaul. Egypt fell after Cleopatra. Britain was invaded in AD 43. |
| 26.5–32 | PEAK | Year card AD 117; three shades show the growth rings | By AD 117, under Trajan, the empire reached its largest size. |
| 32.4–38 | TAG | "Mare Nostrum." statement over the sea, "Our sea" chip | Romans called the sea in the middle Mare Nostrum. Our sea. |

Cues are not hand-timed: the shot reads the real word starts from `vo.gen.ts`
(`cue(line, word)`), so a re-voiced line retimes every chip and reveal.

## Rebuild

```
python tools/gen_voice.py --beats vox-shorts/vox-2-rome/beats.json --emit-ts remotion/src/shots/vox-2/vo.gen.ts
cd remotion && npm run gen && node scripts/render-all.mjs Vox2Rome --scale=1 && cd ..
python tools/gen_voice.py --beats vox-shorts/vox-2-rome/beats.json --mux remotion/out/Vox2Rome.mp4
python tools/mix_sfx.py vox-shorts/vox-2-rome/sfx-plan.json
python tools/mix_music.py --bed docu-pluck --base vox-shorts/vox-2-rome/output/vox-2-sfx.mp4 --out vox-shorts/vox-2-rome/output/vox-2-final.mp4
```
