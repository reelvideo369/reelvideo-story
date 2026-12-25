#!/usr/bin/env python3
"""storypm.py - the Project Manager for animated story videos (Reel Video setup).

One file, story.json, describes the whole video: size, language, voices, music, characters and the
scenes with their lines. storypm.py turns it into a finished MP4 by running the reel.py helpers in
order, and it remembers what is already done, so a run that stops (for example at a tool's time limit)
continues where it left off when you run the same command again.

  storypm.py init  PROJECT                 make a new project folder with an example story.json
  storypm.py check PROJECT                 check story.json and print what is wrong, if anything
  storypm.py plan  PROJECT                 voice every line, then write build/timeline.json (scene and line times)
  storypm.py run   PROJECT [--budget 420]  do every step that is not done yet: voice, plan, capture, encode, mix, loudnorm, mux, check
  storypm.py status PROJECT                show which steps are done
  storypm.py characters                    list the characters in the asset library

The page (PROJECT/page.html, with a render(t) function) is written by you or by the AI after "plan".
It loads the times with <script src="build/timeline.js"></script> (window.TIMELINE, the same data as build/timeline.json). Steps after "plan" wait until page.html exists.

Exit codes: 0 done, 2 story.json has a problem, 3 stopped to stay under --budget (run again to continue),
4 waiting for page.html, 1 a step failed.

Licence: MIT. Copyright (c) 2026 Reel Video setup.
Needs: Python 3.8+, numpy, scipy, soundfile, FFmpeg, and reel.py in the same folder.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REEL = os.path.join(HERE, "reel.py")
PY = sys.executable
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FORMAT_VERSION = 1

SIZES = ("1080x1920", "1920x1080", "1280x720", "1080x1080", "720x1280")
EMOTIONS = ("neutral", "calm", "happy", "excited", "sad", "angry", "surprised", "scared", "whisper", "serious")
TRANSITIONS = ("cut", "fade", "dip-black", "dip-white", "wipe-left", "wipe-right", "push-left", "push-right", "iris", "zoom", "whip")
LANG_VOICES = {"en-us": ("am_michael", "af_heart"), "en-gb": ("bm_george", "bf_emma"), "hi": ("hm_omega", "hf_alpha"),
               "es": ("em_alex", "ef_dora"), "fr-fr": ("ff_siwis", "ff_siwis"), "it": ("im_nicola", "if_sara"),
               "pt-br": ("pm_alex", "pf_dora"), "ja": ("jm_kumo", "jf_alpha"), "cmn": ("zm_yunjian", "zf_xiaobei")}
STEPS = ("voice", "plan", "page", "capture", "encode", "mix", "loudnorm", "mux", "check")

EXAMPLE = {
    "version": FORMAT_VERSION,
    "name": "my-story",
    "title": "The Early Bird",
    "brand": "Acme",
    "lang": "en-us",
    "size": "1080x1920",
    "fps": 30,
    "target_secs": 30,
    "voice": {"engine": "reel", "narrator": "am_michael", "speed": 1.0},
    "music": {"file": "audio/music/bgm.mp3", "volume_db": -16, "duck_db": -9},
    "characters": [
        {"id": "arjun", "name": "Arjun", "art": "arjun", "voice": "am_michael"},
        {"id": "priya", "name": "Priya", "art": "priya", "voice": "af_heart"},
    ],
    "scenes": [
        {"id": "s1", "background": "backgrounds/bedroom.svg", "transition_in": "fade", "cast": ["arjun"],
         "lines": [{"who": "narrator", "text": "Arjun was always late. Every single morning.", "emotion": "calm"}]},
        {"id": "s2", "background": "backgrounds/street.svg", "transition_in": "push-left", "cast": ["arjun", "priya"],
         "lines": [{"who": "priya", "text": "Late again, Arjun?", "emotion": "happy"},
                   {"who": "arjun", "text": "I know, I know!", "emotion": "surprised"}]},
        {"id": "s3", "background": "backgrounds/office.svg", "transition_in": "iris", "cast": ["arjun"],
         "lines": [{"who": "narrator", "text": "Then one small habit changed everything. Try it free today.", "emotion": "happy"}]},
    ],
}


# ---------------------------------------------------------------- small helpers
def say(msg):
    print(msg, flush=True)


def die(msg, code=1):
    print("storypm: " + msg, file=sys.stderr, flush=True)
    sys.exit(code)


def h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def rjson(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def wjson(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def reel(*args):
    if not os.path.isfile(REEL):
        die("reel.py was not found next to storypm.py (%s)" % REEL)
    r = subprocess.run([PY, REEL] + [str(a) for a in args])
    if r.returncode:
        die("reel.py %s failed (exit %d)" % (args[0], r.returncode))


class Project:
    def __init__(self, root):
        self.root = os.path.abspath(os.path.expanduser(root))
        self.file = os.path.join(self.root, "story.json")
        self.build = os.path.join(self.root, "build")
        self.state_file = os.path.join(self.build, "state.json")
        self.state = rjson(self.state_file, {}) or {}

    def p(self, *parts):
        return os.path.join(self.root, *parts)

    def b(self, *parts):
        return os.path.join(self.build, *parts)

    def save(self):
        wjson(self.state_file, self.state)

    def done(self, step, key):
        return self.state.get(step) == key

    def mark(self, step, key):
        self.state[step] = key
        self.save()

    def load(self):
        s = rjson(self.file)
        if s is None:
            die("cannot read %s (missing or not valid JSON)" % self.file, 2)
        return s


# ---------------------------------------------------------------- check
def validate(s, root):
    """A list of problems with story.json (empty = fine)."""
    err = []
    if not isinstance(s, dict):
        return ["story.json must be one JSON object"]
    if s.get("version") != FORMAT_VERSION:
        err.append("version must be %d" % FORMAT_VERSION)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", str(s.get("name", ""))):
        err.append("name: 1 to 60 letters, digits, - or _ (it becomes the MP4 file name)")
    if s.get("size") not in SIZES:
        err.append("size must be one of %s" % ", ".join(SIZES))
    if s.get("fps", 30) not in (24, 25, 30, 60):
        err.append("fps must be 24, 25, 30 or 60")
    if s.get("lang") not in LANG_VOICES:
        err.append("lang must be one of %s" % ", ".join(LANG_VOICES))
    v = s.get("voice") or {}
    if v.get("engine", "reel") not in ("reel", "files"):
        err.append('voice.engine must be "reel" (reel.py tts) or "files" (your own WAV per line in voice/)')
    sp = v.get("speed", 1.0)
    if not isinstance(sp, (int, float)) or not 0.5 <= sp <= 1.6:
        err.append("voice.speed must be a number from 0.5 to 1.6")
    m = s.get("music")
    if m is not None and not isinstance(m, dict):
        err.append("music must be an object or null")
    ids = set()
    for i, c in enumerate(s.get("characters") or []):
        cid = str((c or {}).get("id", ""))
        if not re.fullmatch(r"[a-z0-9_-]{1,30}", cid):
            err.append("characters[%d].id: 1 to 30 small letters, digits, - or _" % i)
        if cid in ids or cid == "narrator":
            err.append("characters[%d].id \"%s\" is used twice (or is \"narrator\")" % (i, cid))
        ids.add(cid)
        art = (c or {}).get("art")
        if art and not find_character(root, art):
            have = ", ".join(m.get("id", "?") for m in library_list()) or "none installed"
            err.append('characters[%d].art "%s" was not found (a library id: %s; or a .svg file in the project)' % (i, art, have))
    scenes = s.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        err.append("scenes: at least 1 scene")
        return err
    if len(scenes) > 60:
        err.append("scenes: at most 60")
    sids = set()
    for i, sc in enumerate(scenes):
        w = "scenes[%d]" % i
        if not isinstance(sc, dict):
            err.append(w + " must be an object")
            continue
        sid = str(sc.get("id", ""))
        if not re.fullmatch(r"s\d{1,2}", sid) or sid in sids:
            err.append(w + '.id must be s1, s2, ... and unique (got "%s")' % sid)
        sids.add(sid)
        if sc.get("transition_in", "cut") not in TRANSITIONS:
            err.append(w + ".transition_in must be one of %s" % ", ".join(TRANSITIONS))
        for who in sc.get("cast") or []:
            if who not in ids:
                err.append(w + '.cast: "%s" is not in characters' % who)
        lines = sc.get("lines") or []
        if not lines and not sc.get("min_secs"):
            err.append(w + " needs lines, or min_secs for a scene without voice")
        for j, ln in enumerate(lines):
            lw = "%s.lines[%d]" % (w, j)
            if not isinstance(ln, dict) or not str(ln.get("text", "")).strip():
                err.append(lw + ".text is empty")
                continue
            if ln.get("who", "narrator") not in ids | {"narrator"}:
                err.append(lw + '.who "%s" is not "narrator" or a character id' % ln.get("who"))
            if ln.get("emotion", "neutral") not in EMOTIONS:
                err.append(lw + ".emotion must be one of %s" % ", ".join(EMOTIONS))
            if len(str(ln["text"])) > 400:
                err.append(lw + ".text: at most 400 characters (split it into more lines)")
        for k, fx in enumerate(sc.get("sfx") or []):
            f = (fx or {}).get("file", "")
            if not f or not os.path.isfile(os.path.join(root, f)):
                err.append("%s.sfx[%d].file not found: %s" % (w, k, f))
    if s.get("target_secs") is not None and not (isinstance(s["target_secs"], (int, float)) and 3 <= s["target_secs"] <= 600):
        err.append("target_secs must be 3 to 600 (or left out)")
    return err


def cmd_check(pr, a):
    s = pr.load()
    err = validate(s, pr.root)
    if err:
        for e in err:
            say("  - " + e)
        die("story.json has %d problem(s)" % len(err), 2)
    n = sum(len(sc.get("lines") or []) for sc in s["scenes"])
    say("story.json OK: %d scenes, %d lines, %s, %s, %d fps" % (len(s["scenes"]), n, s["size"], s["lang"], s.get("fps", 30)))
    return s


# ---------------------------------------------------------------- voice + plan
def voice_for(s, who):
    v = s.get("voice") or {}
    if who == "narrator":
        return v.get("narrator") or LANG_VOICES[s["lang"]][0]
    for c in s.get("characters") or []:
        if c.get("id") == who:
            return c.get("voice") or v.get("narrator") or LANG_VOICES[s["lang"]][0]
    return LANG_VOICES[s["lang"]][0]


def line_wav(pr, sid, j):
    return pr.b("voice", "%s-l%d.wav" % (sid, j + 1))


def wav_secs(path):
    import soundfile as sf
    info = sf.info(path)
    return info.frames / float(info.samplerate)


def step_voice(pr, s, budget):
    v = s.get("voice") or {}
    for sc in s["scenes"]:
        for j, ln in enumerate(sc.get("lines") or []):
            out = line_wav(pr, sc["id"], j)
            key = h([ln.get("text"), ln.get("who"), ln.get("emotion"), voice_for(s, ln.get("who", "narrator")), v.get("speed", 1.0), s["lang"], v.get("engine", "reel")])
            sk = "voice:" + os.path.relpath(out, pr.root)
            if pr.state.get(sk) == key and os.path.isfile(out):
                continue
            budget.check("voice %s line %d" % (sc["id"], j + 1))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if v.get("engine", "reel") == "files":   # your own recording or another voice engine: voice/s1-l1.wav ...
                src = pr.p("voice", os.path.basename(out))
                if not os.path.isfile(src):
                    die("voice.engine is \"files\" but %s is missing" % src, 2)
                import shutil
                shutil.copyfile(src, out)
            else:
                speed = float(v.get("speed", 1.0)) * {"excited": 1.08, "sad": 0.92, "calm": 0.96, "whisper": 0.94, "angry": 1.05}.get(ln.get("emotion"), 1.0)
                reel("tts", str(ln["text"]), out, "--lang", s["lang"], "--voice", voice_for(s, ln.get("who", "narrator")), "--speed", "%.2f" % speed)
            pr.state[sk] = key
            pr.save()
    say("voice: all lines ready")


def asset_dirs():
    """Where the asset library is: REEL_STORY_ASSETS, ~/reel-video/story-kit/assets (install.sh), or assets/ next to storypm.py (the repo)."""
    env = os.environ.get("REEL_STORY_ASSETS")
    cands = [env] if env else []
    cands += [os.path.join(HERE, "..", "story-kit", "assets"), os.path.join(HERE, "assets")]
    return [os.path.abspath(c) for c in cands if c and os.path.isdir(c)]


def find_character(root, art):
    """art = a library id ("arjun") or a file in the project ("characters/me.svg") -> (svg text, manifest) or None."""
    if not art:
        return None
    f = os.path.join(root, art)
    if art.endswith(".svg") and os.path.isfile(f):
        with open(f, encoding="utf-8") as fh:
            return fh.read(), {"id": os.path.splitext(os.path.basename(art))[0], "scale": 1.0, "source": art}
    for lib in asset_dirs():
        d = os.path.join(lib, "characters", art)
        if os.path.isfile(os.path.join(d, "character.svg")):
            man = rjson(os.path.join(d, "manifest.json"), {}) or {}
            with open(os.path.join(d, man.get("file", "character.svg")), encoding="utf-8") as fh:
                return fh.read(), man
    return None


def library_list():
    out = []
    for lib in asset_dirs():
        cdir = os.path.join(lib, "characters")
        for n in sorted(os.listdir(cdir)) if os.path.isdir(cdir) else []:
            man = rjson(os.path.join(cdir, n, "manifest.json"), {}) or {}
            if man:
                out.append(man)
        break
    return out


def write_assets_js(pr, s):
    """build/assets.js: window.ASSETS = {characters: {<story id>: {svg, manifest}}} for story.js (Story.addCharacter)."""
    chars = {}
    for c in s.get("characters") or []:
        got = find_character(pr.root, c.get("art"))
        if got:
            chars[c["id"]] = {"name": c.get("name", c["id"]), "art": c.get("art"), "svg": got[0], "manifest": got[1]}
    with open(pr.b("assets.js"), "w", encoding="utf-8") as f:
        f.write("window.ASSETS = " + json.dumps({"characters": chars}, ensure_ascii=False) + ";\n")
    return chars


def font_dirs():
    """Where the setup's fonts are: REEL_FONTS, else ~/reel-video/fonts/@fontsource (from fonts.tgz)."""
    env = os.environ.get("REEL_FONTS")
    cands = [env] if env else []
    cands += [os.path.join(os.path.expanduser("~"), "reel-video", "fonts", "@fontsource"), os.path.join(HERE, "..", "fonts", "@fontsource")]
    return [os.path.abspath(c) for c in cands if c and os.path.isdir(c)]


def write_fonts_css(pr):
    """build/fonts.css: every local font of the setup (Inter, Noto Sans Devanagari, Mukta ...), with its unicode ranges,
    pointing at the font files on this machine, so the page needs no web fonts and Hindi letters always have a font."""
    out, seen = [], set()
    for root in font_dirs():
        for fam in sorted(os.listdir(root)):
            d = os.path.join(root, fam)
            if not os.path.isdir(d) or fam in seen:
                continue
            seen.add(fam)
            for n in sorted(os.listdir(d)):
                if not re.fullmatch(r"\d{3}(-italic)?\.css", n):
                    continue
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    css = f.read()
                base = "file://" + os.path.join(d, "files").replace(os.sep, "/")
                out.append(re.sub(r"url\(\./files/", "url(" + base + "/", css))
    head = "/* made by storypm.py plan: the setup's local fonts (%s) */\n" % (", ".join(sorted(seen)) or "none found")
    with open(pr.b("fonts.css"), "w", encoding="utf-8") as f:
        f.write(head + "\n".join(out))
    return sorted(seen)


def make_plan(pr, s):
    """build/timeline.json: every scene's start, length and frames, and every line's start and end (seconds)."""
    fps = int(s.get("fps", 30))
    gap = float(s.get("line_gap", 0.25))
    t, scenes = 0.0, []
    for sc in s["scenes"]:
        pad_in, pad_out = float(sc.get("pad_in", 0.4)), float(sc.get("pad_out", 0.5))
        lt, lines = pad_in, []
        for j, ln in enumerate(sc.get("lines") or []):
            d = wav_secs(line_wav(pr, sc["id"], j))
            lines.append({"who": ln.get("who", "narrator"), "text": ln["text"], "emotion": ln.get("emotion", "neutral"),
                          "start": round(t + lt, 3), "end": round(t + lt + d, 3), "wav": os.path.relpath(line_wav(pr, sc["id"], j), pr.root)})
            lt += d + gap
        secs = max(float(sc.get("min_secs", 0) or 0), lt - (gap if lines else 0) + pad_out)
        frames = max(1, int(round(secs * fps)))
        secs = frames / float(fps)
        scenes.append({"id": sc["id"], "start": round(t, 3), "secs": round(secs, 4), "frames": frames,
                       "transition_in": sc.get("transition_in", "cut"), "background": sc.get("background"),
                       "cast": sc.get("cast") or [], "lines": lines, "sfx": sc.get("sfx") or [], "notes": sc.get("notes", "")})
        t += secs
    w, hgt = (int(x) for x in s["size"].split("x"))
    tl = {"version": FORMAT_VERSION, "name": s["name"], "title": s.get("title", ""), "brand": s.get("brand", ""),
          "width": w, "height": hgt, "fps": fps, "total_secs": round(t, 4), "total_frames": sum(x["frames"] for x in scenes),
          "characters": s.get("characters") or [], "scenes": scenes}
    wjson(pr.b("timeline.json"), tl)
    with open(pr.b("timeline.js"), "w", encoding="utf-8") as f:   # for page.html: <script src="build/timeline.js"> (file:// pages cannot fetch JSON)
        f.write("window.TIMELINE = " + json.dumps(tl, ensure_ascii=False) + ";\n")
    write_assets_js(pr, s)   # build/assets.js: the characters' artwork for Story.addCharacter
    fams = write_fonts_css(pr)   # build/fonts.css for <link rel="stylesheet" href="build/fonts.css">
    if not fams:
        say("plan: NOTE no local fonts found (~/reel-video/fonts/@fontsource); Hindi text may show boxes")
    eng = os.path.join(HERE, "story.js")   # the animation engine, next to storypm.py: copied so the page can load build/story.js
    if os.path.isfile(eng):
        import shutil
        shutil.copyfile(eng, pr.b("story.js"))
    return tl


def step_plan(pr, s, budget):
    art = [hashlib.sha256((find_character(pr.root, c.get("art")) or ("", {}))[0].encode("utf-8")).hexdigest()[:12] for c in s.get("characters") or []]
    key = h([s, art, [pr.state.get(k) for k in sorted(pr.state) if k.startswith("voice:")]])
    tl = rjson(pr.b("timeline.json"))
    eng = os.path.join(HERE, "story.js")
    if not (pr.done("plan", key) and tl and os.path.isfile(pr.b("timeline.js")) and os.path.isfile(pr.b("fonts.css")) and os.path.isfile(pr.b("assets.js")) and (not os.path.isfile(eng) or os.path.isfile(pr.b("story.js")))):
        tl = make_plan(pr, s)
        pr.mark("plan", key)
    if os.path.isfile(eng):   # always the latest engine (a changed story.js means capturing again, see page_key)
        import filecmp, shutil
        if not (os.path.isfile(pr.b("story.js")) and filecmp.cmp(eng, pr.b("story.js"), shallow=False)):
            shutil.copyfile(eng, pr.b("story.js"))
    say("plan: %d scenes, %.2f s, %d frames -> build/timeline.json" % (len(tl["scenes"]), tl["total_secs"], tl["total_frames"]))
    tgt = s.get("target_secs")
    if tgt and abs(tl["total_secs"] - tgt) > max(2.0, 0.1 * tgt):
        say("plan: NOTE the story is %.1f s but target_secs is %g s: shorten or lengthen the lines, or change target_secs" % (tl["total_secs"], tgt))
    return tl


# ---------------------------------------------------------------- capture, encode
def step_page(pr):
    page = pr.p("page.html")
    if not os.path.isfile(page):
        say("page: waiting for %s (one render(t) function for the whole video; load the times with <script src='build/timeline.js'></script>), then run again" % page)
        sys.exit(4)
    with open(page, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    if "render" not in txt and "story.js" not in txt:
        die("page.html has no render(t) function (or Story.run from story.js)", 2)
    return page


def page_key(pr, tl):
    with open(pr.p("page.html"), "rb") as f:
        data = f.read()
    extra = b""
    for extra_file in (pr.b("story.js"), pr.b("fonts.css"), pr.b("assets.js")):
        if os.path.isfile(extra_file):
            with open(extra_file, "rb") as f:
                extra += hashlib.sha256(f.read()).digest()
    for d in ("characters", "backgrounds", "js", "css", "assets"):   # files the page loads: a change means capturing again
        root = pr.p(d)
        for dp, _, fs in sorted(os.walk(root)):
            for n in sorted(fs):
                with open(os.path.join(dp, n), "rb") as f:
                    extra += n.encode() + hashlib.sha256(f.read()).digest()
    return h([hashlib.sha256(data + extra).hexdigest(), tl["total_frames"], tl["width"], tl["height"], tl["fps"]])


def step_capture(pr, tl, page, budget, fmt):
    pk = page_key(pr, tl)
    import glob
    for sc in tl["scenes"]:
        out = pr.b("frames", sc["id"])
        key = h([pk, sc["start"], sc["frames"]])
        have = len(glob.glob(os.path.join(out, "f*.png")) + glob.glob(os.path.join(out, "f*.jpg")))
        if pr.state.get("capture:" + sc["id"]) == key and have == sc["frames"]:
            continue
        budget.check("capture %s" % sc["id"], need=sc["frames"] * 0.12)
        args = ["capture", page, out, "--start", "%.4f" % sc["start"], "--secs", "%.4f" % sc["secs"],
                "--fps", tl["fps"], "--size", "%dx%d" % (tl["width"], tl["height"])]
        if fmt == "jpg" and _reel_has("--format"):
            args += ["--format", "jpg"]
        reel(*args)
        pr.state["capture:" + sc["id"]] = key
        pr.save()
    # a scene folder that is no longer in the timeline must not be encoded
    for d in glob.glob(pr.b("frames", "s*")):
        if os.path.basename(d) not in {x["id"] for x in tl["scenes"]}:
            import shutil
            shutil.rmtree(d, ignore_errors=True)
    say("capture: all %d scenes ready" % len(tl["scenes"]))
    return pk


def _reel_has(flag):
    try:
        with open(REEL, encoding="utf-8") as f:
            return flag in f.read()
    except OSError:
        return False


def step_encode(pr, tl, pk, budget):
    key = h([pk, [pr.state.get("capture:" + x["id"]) for x in tl["scenes"]]])
    if pr.done("encode", key) and os.path.isfile(pr.b("scenes", "video.mp4")):
        return
    budget.check("encode", need=tl["total_frames"] * 0.02)
    reel("encode", pr.b("frames"), pr.b("scenes"), "--fps", tl["fps"])
    pr.mark("encode", key)


# ---------------------------------------------------------------- mix (voice + music with ducking + sound effects)
def _read48(path):
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    x, r = sf.read(path, always_2d=True)
    x = x.mean(axis=1)
    if r != 48000:
        g = np.gcd(int(r), 48000)
        x = resample_poly(x, 48000 // g, int(r) // g)
    return x.astype("float64")


def step_mix(pr, s, tl, budget):
    import numpy as np
    import soundfile as sf
    m = s.get("music") or {}
    key = h([tl, m, [pr.state.get(k) for k in sorted(pr.state) if k.startswith("voice:")]])
    out = pr.b("audio", "mix.wav")
    if pr.done("mix", key) and os.path.isfile(out):
        return
    budget.check("mix")
    SR = 48000
    n = int(round(tl["total_secs"] * SR))
    voice, speak = np.zeros(n), np.zeros(n)
    for sc in tl["scenes"]:
        for ln in sc["lines"]:
            x = _read48(pr.p(ln["wav"]))
            peak = np.abs(x).max() or 1.0
            x = x / peak * 0.5
            a = int(ln["start"] * SR)
            k = max(0, min(len(x), n - a))
            voice[a:a + k] += x[:k]
            speak[a:a + k] = 1.0
    mix = voice.copy()
    if m.get("file") and os.path.isfile(pr.p(m["file"])):
        fitted = pr.b("audio", "music.wav")
        os.makedirs(os.path.dirname(fitted), exist_ok=True)
        reel("music-fit", pr.p(m["file"]), "%.3f" % tl["total_secs"], fitted)
        mu = _read48(fitted)[:n]
        mu = np.pad(mu, (0, n - len(mu)))
        rms = np.sqrt(np.mean(mu ** 2)) or 1.0
        mu = mu / rms * 0.5 * 10 ** (float(m.get("volume_db", -16)) / 20)
        win = int(0.15 * SR)   # ducking: the music dips while anyone speaks, with a 150 ms smooth edge
        env = np.convolve(speak, np.ones(win) / win, "same")
        mu *= 10 ** (float(m.get("duck_db", -9)) * env / 20)
        mix += mu
    elif m.get("file"):
        say("mix: NOTE music file %s not found, so no music" % m["file"])
    for sc in tl["scenes"]:
        for fx in sc.get("sfx") or []:
            x = _read48(pr.p(fx["file"])) * 10 ** (float(fx.get("gain_db", -6)) / 20)
            a = int((sc["start"] + float(fx.get("at", 0))) * SR)
            k = max(0, min(len(x), n - a))
            mix[a:a + k] += x[:k]
    peak = np.abs(mix).max()
    if peak > 0.99:
        mix *= 0.99 / peak
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sf.write(out, np.stack([mix, mix], axis=1), SR, subtype="PCM_16")
    pr.mark("mix", key)
    say("mix: %s (%.2f s)" % (os.path.relpath(out, pr.root), tl["total_secs"]))


def step_loudnorm(pr, tl, budget):
    key = pr.state.get("mix")
    out = pr.b("audio", "mix_final.wav")
    if pr.done("loudnorm", key) and os.path.isfile(out):
        return
    budget.check("loudnorm")
    reel("loudnorm", pr.b("audio", "mix.wav"), out, "%.3f" % tl["total_secs"])
    pr.mark("loudnorm", key)


def step_mux(pr, tl, budget):
    key = h([pr.state.get("encode"), pr.state.get("loudnorm")])
    out = pr.p("out", tl["name"] + ".mp4")
    if pr.done("mux", key) and os.path.isfile(out):
        return out
    budget.check("mux")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    r = subprocess.run([FFMPEG, "-y", "-v", "error", "-nostdin", "-i", pr.b("scenes", "video.mp4"), "-i", pr.b("audio", "mix_final.wav"),
                        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-t", "%.4f" % tl["total_secs"], "-movflags", "+faststart", out])
    if r.returncode:
        die("mux: FFmpeg could not join the video and the sound")
    pr.mark("mux", key)
    say("mux: %s" % os.path.relpath(out, pr.root))
    return out


def step_check(pr, tl, out):
    reel("check", out, "--secs", "%.3f" % tl["total_secs"], "--size", "%dx%d" % (tl["width"], tl["height"]), "--fps", tl["fps"])
    pr.mark("check", pr.state.get("mux"))


# ---------------------------------------------------------------- time budget
class Budget:
    """Stops before a step that would not fit in the time left, so no command hits a tool's time limit."""
    def __init__(self, secs):
        self.t0, self.secs = time.time(), secs

    def check(self, what, need=5.0):
        if self.secs and time.time() - self.t0 + need > self.secs:
            say("STOPPED before %s to stay under %d s. Everything done so far is kept: run the same command again to continue." % (what, self.secs))
            sys.exit(3)


# ---------------------------------------------------------------- commands
def cmd_init(a):
    root = os.path.abspath(os.path.expanduser(a.project))
    f = os.path.join(root, "story.json")
    if os.path.exists(f) and not a.force:
        die("%s already exists (use --force to replace it)" % f, 2)
    for d in ("characters", "backgrounds", "audio/music", "sfx", "voice", "out"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    wjson(f, EXAMPLE)
    say("made %s: edit story.json, then run: storypm.py run %s" % (root, a.project))


def cmd_status(pr, a):
    s = pr.load()
    err = validate(s, pr.root)
    say("story.json: %s" % ("OK" if not err else "%d problem(s), run check" % len(err)))
    tl = rjson(pr.b("timeline.json"))
    n_lines = sum(len(sc.get("lines") or []) for sc in s.get("scenes") or [])
    n_voice = sum(1 for k in pr.state if k.startswith("voice:"))
    say("voice:    %d of %d lines" % (min(n_voice, n_lines), n_lines))
    say("plan:     %s" % ("done (%.2f s)" % tl["total_secs"] if tl and pr.state.get("plan") else "not yet"))
    say("page:     %s" % ("page.html found" if os.path.isfile(pr.p("page.html")) else "waiting for page.html"))
    if tl:
        n_cap = sum(1 for x in tl["scenes"] if pr.state.get("capture:" + x["id"]))
        say("capture:  %d of %d scenes" % (n_cap, len(tl["scenes"])))
    for st in ("encode", "mix", "loudnorm", "mux", "check"):
        say("%-9s %s" % (st + ":", "done" if pr.state.get(st) else "not yet"))


def cmd_plan(pr, a):
    s = cmd_check(pr, a)
    b = Budget(a.budget)
    step_voice(pr, s, b)
    step_plan(pr, s, b)


def cmd_run(pr, a):
    s = cmd_check(pr, a)
    b = Budget(a.budget)
    step_voice(pr, s, b)
    tl = step_plan(pr, s, b)
    page = step_page(pr)
    pk = step_capture(pr, tl, page, b, a.frames)
    step_encode(pr, tl, pk, b)
    step_mix(pr, s, tl, b)
    step_loudnorm(pr, tl, b)
    out = step_mux(pr, tl, b)
    step_check(pr, tl, out)
    say("DONE: %s" % out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="storypm.py", description="Project Manager for animated story videos (story.json -> MP4)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="make a new project folder with an example story.json")
    p.add_argument("project"); p.add_argument("--force", action="store_true")
    sub.add_parser("characters", help="list the characters in the asset library")
    for name in ("check", "status"):
        p = sub.add_parser(name); p.add_argument("project")
    for name in ("plan", "run"):
        p = sub.add_parser(name); p.add_argument("project")
        p.add_argument("--budget", type=int, default=420, help="stop before a step that would pass this many seconds (default 420; 0 = no limit)")
        if name == "run":
            p.add_argument("--frames", choices=("png", "jpg"), default="jpg", help="frame files, if reel.py supports --format (default jpg)")
    a = ap.parse_args(argv)
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "characters":
        for m in library_list():
            say("%-8s %-8s %-12s %-7s faces: %s" % (m.get("id"), m.get("name"), m.get("role"), m.get("gender"), ", ".join(m.get("faces", []))))
        if not library_list():
            say("no asset library found (%s)" % ", ".join([os.path.join(HERE, "..", "story-kit", "assets"), os.path.join(HERE, "assets")]))
        return
    pr = Project(a.project)
    {"check": cmd_check, "status": cmd_status, "plan": cmd_plan, "run": cmd_run}[a.cmd](pr, a)


if __name__ == "__main__":
    main()
