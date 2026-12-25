# reelvideo-story

Animated story videos for the [Reel Video setup](https://github.com/reelvideo369/reelvideo-setup):
write the story once in `story.json`, and the kit turns it into a finished MP4 —
voices, scene timing, SVG animation, scene transitions, music with ducking, loudness, checks.

| File | What it is |
|---|---|
| `storypm.py` | Project Manager: `story.json` → MP4. Runs every step in order, remembers what is done, and continues after a time limit |
| `story.js` | SVG animation engine + scene transition engine (plain JavaScript, no libraries) |
| `docs/STORY_FORMAT.md` | The `story.json` format and the `story.js` helpers |
| `assets/characters/` | 6 original rigged characters (arjun, priya, papa, mummy, dadi, chotu) with 6 expressions and 3 mouth shapes each |
| `example/` | An example `story.json` and `page.html` (3 scenes, 2 characters from the library) |
| `tools-dev/make_characters.py` | Makes the character library (for changing or adding characters) |
| `install.sh` | Copies the kit into `~/reel-video/tools` and makes a test video |

## Install

1. Install the setup first: https://github.com/reelvideo369/reelvideo-setup
2. Then:

```bash
git clone --depth 1 https://github.com/reelvideo369/reelvideo-story ~/reelvideo-story
bash ~/reelvideo-story/install.sh
```

It ends with `STORY KIT TEST: ALL PASS` and a 12-second test video in
`~/reel-video/projects/story-test/out/my-story.mp4`. If it prints `STOPPED`, run the same command
again: it continues where it stopped.

## Use

```bash
cd ~/reel-video
.venv/bin/python tools/storypm.py init   projects/my-story   # new project with an example story.json
.venv/bin/python tools/storypm.py check  projects/my-story   # problems in story.json, if any
.venv/bin/python tools/storypm.py plan   projects/my-story   # voices + build/timeline.json
#   write projects/my-story/page.html with story.js (see docs/STORY_FORMAT.md)
.venv/bin/python tools/storypm.py run    projects/my-story   # capture, encode, mix, loudnorm, MP4, check
.venv/bin/python tools/storypm.py status projects/my-story   # what is done
```

Exit codes of `run`: `0` done · `2` story.json has a problem · `3` stopped for the time budget (run again) ·
`4` waiting for page.html · `1` a step failed.

## Needs

Everything comes from the Reel Video setup: Python 3.8+ with numpy, scipy, soundfile and Playwright,
Chromium, FFmpeg, and `reel.py` in `~/reel-video/tools`. Nothing else is downloaded.

## Licence

MIT (see LICENSE). All code and example artwork in this repo are original.
The voice model, Chromium, FFmpeg and the fonts come from the Reel Video setup under their own licences.
