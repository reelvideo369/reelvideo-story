# story.json — the story video project file (format version 1)

`storypm.py` (the Project Manager) turns one `story.json` into a finished MP4:

```
python tools/storypm.py init  ~/reel-video/projects/my-story   # new project with an example story.json
python tools/storypm.py check ~/reel-video/projects/my-story   # show any problems in story.json
python tools/storypm.py plan  ~/reel-video/projects/my-story   # voice every line + build/timeline.json
#   ... write page.html (one render(t) for the whole video, using build/timeline.js) ...
python tools/storypm.py run   ~/reel-video/projects/my-story   # capture, encode, mix, loudnorm, mux, check
python tools/storypm.py status ~/reel-video/projects/my-story  # what is done
```

`run` keeps every finished step. If it stops (exit code 3, to stay under `--budget`, default 420 s),
run the same command again and it continues where it stopped. Change a line, a scene or page.html and
only the steps that depend on it run again.

Exit codes: `0` done · `2` story.json has a problem · `3` stopped for the time budget, run again ·
`4` waiting for page.html · `1` a step failed.

## Project folder

```
my-story/
  story.json            the story (this file)
  page.html             the animation: window.render(t) for the whole video
  characters/ backgrounds/ js/ css/ assets/   files the page loads (a change here means capturing again)
  audio/music/          background music (optional)
  sfx/                  sound effects (optional)
  voice/                your own WAV per line, only with "engine": "files" (s1-l1.wav, s1-l2.wav, ...)
  build/                made by storypm.py: voice/, timeline.json, timeline.js, frames/, scenes/, audio/, state.json
  out/<name>.mp4        the finished video
```

## story.json fields

| Field | Required | Meaning |
|---|---|---|
| `version` | yes | `1` |
| `name` | yes | file name of the video: letters, digits, `-` or `_` |
| `title`, `brand` | no | passed to the page in the timeline |
| `lang` | yes | `en-us`, `en-gb`, `hi`, `es`, `fr-fr`, `it`, `pt-br`, `ja`, `cmn` |
| `size` | yes | `1080x1920`, `720x1280`, `1920x1080`, `1280x720` or `1080x1080` |
| `fps` | no | `30` (also 24, 25, 60) |
| `target_secs` | no | the length you want; `plan` warns if the story is far from it |
| `line_gap` | no | seconds between lines in one scene (default 0.25) |
| `voice.engine` | no | `"reel"` (reel.py tts, default) or `"files"` (your own WAVs in `voice/`) |
| `voice.narrator` | no | narrator voice, e.g. `hm_omega` |
| `voice.speed` | no | 0.5 to 1.6 (default 1.0) |
| `music.file` | no | e.g. `audio/music/bgm.mp3`; fitted to the length with reel.py music-fit |
| `music.volume_db` | no | music level (default −16) |
| `music.duck_db` | no | how much the music dips while anyone speaks (default −9) |
| `characters[]` | no | `{ "id", "name", "art", "voice" }` — `id` is small letters, used in `cast` and `who`; `art` is a library character (`arjun`, `priya`, `papa`, `mummy`, `dadi`, `chotu`; list them with `storypm.py characters`) or an `.svg` file in the project |
| `scenes[]` | yes | 1 to 60 scenes, in order |

### A scene

| Field | Meaning |
|---|---|
| `id` | `s1`, `s2`, ... (unique) |
| `background` | file in `backgrounds/` (for the page) |
| `cast` | character ids on screen |
| `transition_in` | `cut`, `fade`, `dip-black`, `dip-white`, `wipe-left`, `wipe-right`, `push-left`, `push-right`, `iris`, `zoom`, `whip` |
| `lines[]` | `{ "who": "narrator" or a character id, "text", "emotion" }` — emotion: `neutral`, `calm`, `happy`, `excited`, `sad`, `angry`, `surprised`, `scared`, `whisper`, `serious` |
| `pad_in`, `pad_out` | seconds before the first and after the last line (default 0.4 and 0.5) |
| `min_secs` | the shortest the scene may be (needed for a scene without lines) |
| `sfx[]` | `{ "at": seconds from the scene start, "file": "sfx/pop.wav", "gain_db": -6 }` |
| `notes` | free text for the page writer |

## The character library (assets/characters)

Six original, rigged characters: **arjun** (young man, kurta), **priya** (young woman, salwar kameez),
**papa** (father), **mummy** (mother, saree), **dadi** (grandmother) and **chotu** (school boy).
Each is `assets/characters/<id>/character.svg` + `manifest.json` and has the same rig:
parts `leg-l leg-r body arm-l arm-r head` (pivots in `data-ox` / `data-oy`), faces `neutral happy sad angry
surprised scared` (the line's `emotion` picks one; calm, serious and whisper use neutral, excited uses happy),
mouths `closed mid open`, and blinking eyes. `plan` puts the characters of your story.json into `build/assets.js`.

```html
<script src="build/timeline.js"></script><script src="build/assets.js"></script><script src="build/story.js"></script>
<script>
  const arjun = Story.addCharacter("arjun", document.querySelector("#s1 .cam"));
  Story.run((t, sc, g) => { Story.animate(arjun, "arjun", t, { x: 640, y: 1250, scale: 1.7 }); });
</script>
```

To add your own character, copy a folder in `assets/characters`, keep the same class names, and give it a new id.

## build/timeline.json (and build/timeline.js)

Made by `plan` from the real voice lengths. Every time is in seconds from the start of the video:

```json
{ "width": 1080, "height": 1920, "fps": 30, "total_secs": 12.7, "total_frames": 381,
  "characters": [...],
  "scenes": [ { "id": "s1", "start": 0, "secs": 4.2333, "frames": 127, "transition_in": "fade",
                "background": "backgrounds/bedroom.svg", "cast": ["arjun"],
                "lines": [ { "who": "narrator", "text": "...", "emotion": "calm",
                             "start": 0.4, "end": 3.728, "wav": "build/voice/s1-l1.wav" } ],
                "sfx": [] } ] }
```

**Fonts:** `plan` also writes `build/fonts.css` with every local font of the setup (Inter, Noto Sans Devanagari,
Mukta, Space Grotesk, Cinzel, Cormorant Garamond, Instrument Serif), pointing at the font files on the machine.
Link it in page.html (`<link rel="stylesheet" href="build/fonts.css">`) and name a Hindi font in your font list,
e.g. `font-family: Inter, "Noto Sans Devanagari", Mukta, sans-serif`, so Hindi always renders (never boxes).

In page.html, load it with `<script src="build/timeline.js"></script>` (it sets `window.TIMELINE`;
a page opened from a file cannot fetch the JSON file).

## story.js — the animation engine

`plan` copies `story.js` (next to storypm.py) to `build/story.js`. In page.html:

```html
<svg id="stage">
  <g id="s1" class="scene"><g class="cam"> ...background layers with data-depth, characters... </g></g>
  <g id="s2" class="scene"><g class="cam"> ... </g></g>
</svg>
<script src="build/timeline.js"></script>
<script src="build/story.js"></script>
<script>
  Story.run((t, scene, group) => { /* animate this scene at time t (seconds from the video start) */ });
</script>
```

`Story.run` sets `window.render(t)` for reel.py capture, shows the right scene, plays each scene's
`transition_in` (0.6 s; the old scene stays frozen underneath) and calls your function for every scene on screen.

| Helper | What it does |
|---|---|
| `ease.*`, `spring(dt, {stiffness, damping, mass})` | easing curves and a real damped spring (pure functions of time) |
| `key(t, [[t0, v0], [t1, v1, "outBack"]])` | keyframes for numbers, arrays and `#colours` |
| `progress(t, t0, t1)`, `lerp`, `clamp`, `mix(colourA, colourB, p)` | basic maths |
| `rand(seed)`, `noise(x, seed)` | seeded random and smooth noise (same result on every frame) |
| `sceneAt(t)`, `local(t)`, `sceneProgress(t)` | the scene on screen and the time inside it |
| `lineAt(t)`, `speaking(who, t)`, `emotion(who, t)`, `words(t)` | the line playing, who talks, their emotion, caption words so far |
| `mouth(who, t)` | how open the mouth is (0..1): lip-sync data if present, else a talking rhythm |
| `set(el, {x, y, scale, rot, ox, oy, opacity})` | move, turn, scale and fade a group around a pivot |
| `pose(char, {"arm-l": 20, head: -5})` | turn rig parts (groups with a class and `data-ox` / `data-oy` pivots) |
| `face(head, emotion)`, `lips(char, open)`, `blinking(t, seed)` | expressions (`.face-happy`...), mouths (`.mouth-closed` / `.mouth-mid` / `.mouth-open`), blinks |
| `camera(sceneGroup, {zoom, x, y, rot, shake}, t)` | the scene camera (on its `.cam` group) |
| `parallax(group, camX, camY)` | layers with `data-depth` (0 far, 1 near) move by depth |
| `along(path, p)`, `drawOn(path, p)` | follow a path; draw a line on |
| `wrap(textEl, words, maxWidth)` | captions in lines, never splitting a word (safe for Hindi) |
| `mount(target, svgText)`, `el(tag, attrs, parent)` | put SVG markup in a group; make SVG elements |
| `addCharacter(id, parent)` | put a character of story.json (from `build/assets.js`) into a scene; returns its group |
| `animate(char, id, t, {x, y, scale, facing, walk, wave, armL, armR, head, emotion})` | breathing, blinking, talking gestures, the face for the line's emotion and the mouth for the voice, in one call |

Transitions (`transition_in`): `cut`, `fade`, `dip-black`, `dip-white`, `wipe-left`, `wipe-right`,
`push-left`, `push-right`, `iris`, `zoom`, `whip` (motion blur). Add your own:
`Story.transitions["my-move"] = (p, prevGroup, curGroup) => { ... }`.

Licence: MIT. Copyright (c) 2026 Reel Video setup.
