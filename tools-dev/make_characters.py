#!/usr/bin/env python3
"""Makes the character library of reelvideo-story: assets/characters/<id>/character.svg + manifest.json.

Every character uses the same rig so story.js can animate any of them the same way:
  groups (class)  leg-l leg-r body arm-l arm-r head      (pivots in data-ox / data-oy)
  inside head     hair-back face-skin hair-front eyes eyes-shut
                  face-neutral face-happy face-sad face-angry face-surprised face-scared   (brows, cheeks, tears; each with its own .mouth-closed)
                  mouth-mid mouth-open
Origin (0, 0) is the hip; feet stand on y = 130; the top of the head is about y = -200 (child: smaller via manifest scale).
All artwork is original. Licence: MIT. Copyright (c) 2026 Reel Video setup.
"""
import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "characters")


def shade(hexc, f):
    """Darker (f < 1) or lighter (f > 1) version of a colour."""
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    if f < 1:
        r, g, b = (int(v * f) for v in (r, g, b))
    else:
        r, g, b = (int(v + (255 - v) * (f - 1)) for v in (r, g, b))
    return "#%02x%02x%02x" % (r, g, b)


def faces(c):
    """The 6 expressions: brows + extras + the closed mouth that fits the feeling."""
    br, lip = c["brow"], c["lip"]
    ey = c["eye_y"]
    by = ey - 17
    w = 4.5
    def brows(l, r):
        return ('<path d="%s" stroke="%s" stroke-width="%s" fill="none" stroke-linecap="round"/>'
                '<path d="%s" stroke="%s" stroke-width="%s" fill="none" stroke-linecap="round"/>') % (l, br, w, r, br, w)
    my = ey + 30
    def closed(d):
        return '<g class="mouth-closed"><path d="%s" stroke="%s" stroke-width="4" fill="none" stroke-linecap="round"/></g>' % (d, lip)
    cheeks = ('<ellipse cx="-30" cy="%d" rx="9" ry="5" fill="#ff7a7a" opacity=".35"/><ellipse cx="30" cy="%d" rx="9" ry="5" fill="#ff7a7a" opacity=".35"/>' % (ey + 16, ey + 16))
    out = {
        "neutral": brows("M-29 %d q10 -4 19 0" % by, "M10 %d q10 -4 19 0" % by) + closed("M-11 %d q11 5 22 0" % my),
        "happy": brows("M-29 %d q10 -8 19 0" % (by - 2), "M10 %d q10 -8 19 0" % (by - 2)) + cheeks + closed("M-14 %d q14 13 28 0" % (my - 2)),
        "sad": brows("M-29 %d q10 -2 19 -7" % (by + 2), "M10 %d q10 2 19 7" % (by - 5)) +
               '<path d="M-21 %d q-4 9 0 13 q4 -4 0 -13z" fill="#7cc7ff" opacity=".9"/>' % (ey + 8) + closed("M-11 %d q11 -8 22 0" % (my + 4)),
        "angry": brows("M-29 %d l19 7" % (by - 3), "M10 %d l19 -7" % (by + 4)) +
                 '<ellipse cx="0" cy="%d" rx="44" ry="16" fill="#ff3b3b" opacity=".10"/>' % (ey + 6) + closed("M-12 %d h24" % (my + 2)),
        "surprised": brows("M-29 %d q10 -12 19 -2" % (by - 6), "M10 %d q10 -12 19 2" % (by - 8)) +
                     '<g class="mouth-closed"><ellipse cx="0" cy="%d" rx="7" ry="8" fill="%s"/></g>' % (my + 2, lip),
        "scared": brows("M-29 %d q5 -9 10 -4 q5 -6 9 -1" % (by - 3), "M10 %d q5 -5 9 1 q5 -4 10 4" % (by - 4)) +
                  '<path d="M40 %d q-5 9 0 13 q5 -4 0 -13z" fill="#9fdcff" opacity=".9"/>' % (ey - 22) +
                  closed("M-12 %d q6 -4 12 0 q6 4 12 0" % (my + 2)),
    }
    return "".join('<g class="face-%s"%s>%s</g>' % (k, "" if k == "neutral" else ' opacity="0"', v) for k, v in out.items())


def head(c):
    s, sd = c["skin"], shade(c["skin"], .86)
    ey, hy = c["eye_y"], -130
    eye = ('<g class="eyes"><ellipse cx="-19" cy="{y}" rx="7" ry="8.5" fill="#fff"/><ellipse cx="19" cy="{y}" rx="7" ry="8.5" fill="#fff"/>'
           '<circle cx="-18" cy="{y1}" r="5" fill="#2a1a12"/><circle cx="20" cy="{y1}" r="5" fill="#2a1a12"/>'
           '<circle cx="-16.5" cy="{y2}" r="1.6" fill="#fff"/><circle cx="21.5" cy="{y2}" r="1.6" fill="#fff"/></g>').format(y=ey, y1=ey + 1, y2=ey - 1)
    shut = ('<g class="eyes-shut" opacity="0"><path d="M-26 {y} q7 5 14 0 M12 {y} q7 5 14 0" stroke="#2a1a12" stroke-width="3.5" fill="none" stroke-linecap="round"/></g>').format(y=ey + 1)
    extra = c.get("head_extra", "")
    nose = '<path d="M-2 %d q-5 9 2 10" stroke="%s" stroke-width="3" fill="none" stroke-linecap="round"/>' % (ey + 8, sd)
    ears = '<ellipse cx="-50" cy="%d" rx="8" ry="12" fill="%s"/><ellipse cx="50" cy="%d" rx="8" ry="12" fill="%s"/>' % (hy + 4, sd, hy + 4, sd)
    mouths = ('<g class="mouth-mid" opacity="0"><ellipse cx="0" cy="{my}" rx="10" ry="6" fill="#6b1f1f"/></g>'
              '<g class="mouth-open" opacity="0"><path d="M-13 {a} q13 -5 26 0 q-2 18 -13 18 q-11 0 -13 -18z" fill="#6b1f1f"/>'
              '<path d="M-7 {b} q7 4 14 0" stroke="#ff8f8f" stroke-width="4" fill="none" stroke-linecap="round"/></g>').format(
        my=ey + 31, a=ey + 27, b=ey + 40)
    return ('<g class="head" data-ox="0" data-oy="-82">'
            + c["hair_back"]
            + ears
            + '<path d="M-50 %d q0 -60 50 -60 q50 0 50 60 q0 52 -50 54 q-50 -2 -50 -54z" fill="%s"/>' % (hy, s)   # face
            + '<path d="M-18 %d q18 10 36 0 v14 h-36z" fill="%s" opacity=".0"/>' % (hy + 50, sd)
            + c["hair_front"] + extra + eye + shut + nose + faces(c) + mouths + c.get("head_top", "")
            + '</g>')


def arm(side, c):
    sx = -1 if side == "l" else 1
    x = c.get("arm_x", 52) * sx
    sleeve, skin = c["sleeve"], c["skin"]
    sl = c.get("sleeve_len", 44)
    bang = c.get("bangle", "")
    return ('<g class="arm-%s" data-ox="%d" data-oy="-52">' % (side, x)
            + '<rect x="%d" y="-60" width="18" height="%d" rx="9" fill="%s"/>' % (x - 9, sl + 8, sleeve)
            + '<rect x="%d" y="%d" width="14" height="%d" rx="7" fill="%s"/>' % (x - 7, -60 + sl, 92 - sl, skin)
            + (('<rect x="%d" y="22" width="16" height="5" rx="2.5" fill="%s"/>' % (x - 8, bang)) if bang else "")
            + '<circle cx="%d" cy="36" r="10" fill="%s"/>' % (x, skin)
            + '</g>')


def legs(c):
    out = []
    for side, x in (("l", -16), ("r", 16)):
        out.append('<g class="leg-%s" data-ox="%d" data-oy="40">' % (side, x)
                   + '<rect x="%d" y="36" width="18" height="92" rx="9" fill="%s"/>' % (x - 9, c["legs"])
                   + '<path d="M%d 122 h24 q6 0 6 6 v4 h-30z" fill="%s"/>' % (x - 12 if side == "l" else x - 12, c["shoe"])
                   + '</g>')
    return "".join(out)


def character(c):
    body = c["body"]
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-110 -230 220 370" data-character="%s">'
           '<g class="rig">' % c["id"]
           + legs(c) + '<g class="body">' + body + '</g>' + arm("l", c) + arm("r", c) + head(c)
           + '</g></svg>')
    return svg


SKIN = {"a": "#c98f63", "b": "#b9774e", "c": "#d8a47a", "d": "#9b6240"}

# ---------------------------------------------------------------- the 6 characters
def hair_short(col):
    return ("", '<path d="M-52 -134 q-2 -66 52 -64 q56 -2 52 64 q-8 -30 -30 -36 q-14 14 -40 10 q-26 0 -34 26z" fill="%s"/>' % col)


def chars():
    L = []
    # 1. Arjun: young man, kurta + pajama
    hb, hf = hair_short("#1d1410")
    L.append(dict(id="arjun", name="Arjun", role="young man", age="20s", gender="male", scale=1.0,
                  skin=SKIN["a"], brow="#1d1410", lip="#7a3b2e", eye_y=-136,
                  hair_back=hb, hair_front=hf, sleeve="#4f8fd8", legs="#e3dac6", shoe="#6b4a2f",
                  body='<path d="M-44 -66 q44 -14 88 0 l8 118 q-52 10 -104 0z" fill="#4f8fd8"/>'
                       '<path d="M0 -66 v40" stroke="#3a74b8" stroke-width="4"/><circle cx="0" cy="-50" r="2.5" fill="#fff"/><circle cx="0" cy="-38" r="2.5" fill="#fff"/>'
                       '<path d="M-52 52 q52 10 104 0" stroke="#3a74b8" stroke-width="3" fill="none"/>'))
    # 2. Priya: young woman, salwar kameez + dupatta, long braid, bindi
    L.append(dict(id="priya", name="Priya", role="young woman", age="20s", gender="female", scale=0.97,
                  skin=SKIN["c"], brow="#24160f", lip="#b0414d", eye_y=-134,
                  hair_back='<path d="M-54 -130 q-6 -74 54 -72 q60 -2 54 72 l-4 40 q-50 10 -100 0z" fill="#24160f"/>'
                            '<path d="M38 -96 q16 40 6 110" stroke="#24160f" stroke-width="16" fill="none" stroke-linecap="round"/>',
                  hair_front='<path d="M-52 -130 q0 -66 52 -66 q52 0 52 66 q-20 -34 -52 -40 q-32 6 -52 40z" fill="#24160f"/>',
                  head_extra='<circle cx="0" cy="-160" r="4" fill="#d1263b"/>',
                  sleeve="#d6457a", legs="#f4d2dc", shoe="#b5524f", bangle="#e8b931",
                  body='<path d="M-42 -66 q42 -14 84 0 l14 136 q-56 10 -112 0z" fill="#d6457a"/>'
                       '<path d="M-26 -64 q26 22 52 0" stroke="#e8b931" stroke-width="5" fill="none"/>'
                       '<path d="M-46 -60 q60 40 100 110" stroke="#ffd166" stroke-width="16" fill="none" opacity=".9" stroke-linecap="round"/>'))
    # 3. Papa: father, shirt + trousers, moustache, greying hair, a little heavier
    L.append(dict(id="papa", name="Papa", role="father", age="50s", gender="male", scale=1.03,
                  skin=SKIN["b"], brow="#3b3b3b", lip="#6e3426", eye_y=-136,
                  hair_back="",
                  hair_front='<path d="M-52 -136 q-2 -62 52 -60 q56 -2 52 62 q-10 -26 -28 -28 q-24 6 -48 0 q-20 4 -28 26z" fill="#4a4a4a"/>'
                             '<path d="M-50 -142 q4 -18 14 -24" stroke="#9a9a9a" stroke-width="5" fill="none"/><path d="M50 -142 q-4 -18 -14 -24" stroke="#9a9a9a" stroke-width="5" fill="none"/>',
                  head_top='<path d="M-20 -116 q10 -7 20 0 q10 -7 20 0 q-10 9 -20 3 q-10 6 -20 -3z" fill="#3b3b3b"/>',
                  sleeve="#f1efe9", legs="#5c5f66", shoe="#2f2a26",
                  body='<path d="M-48 -66 q48 -16 96 0 l6 112 q-54 14 -108 0z" fill="#f1efe9"/>'
                       '<path d="M-12 -68 l12 18 l12 -18" fill="#dcd8cf"/><path d="M0 -50 v94" stroke="#dcd8cf" stroke-width="3"/>'
                       '<rect x="-50" y="36" width="100" height="12" rx="3" fill="#3d3a36"/>'))
    # 4. Mummy: mother, saree with pallu, bun, bindi
    L.append(dict(id="mummy", name="Mummy", role="mother", age="40s", gender="female", scale=0.96,
                  skin=SKIN["a"], brow="#24160f", lip="#a63a44", eye_y=-134,
                  hair_back='<circle cx="0" cy="-196" r="24" fill="#24160f"/>',
                  hair_front='<path d="M-52 -128 q0 -68 52 -68 q52 0 52 68 q-12 -36 -52 -44 q-40 8 -52 44z" fill="#24160f"/>'
                             '',
                  head_extra='<circle cx="0" cy="-160" r="4.5" fill="#c81d3a"/>',
                  sleeve="#e0752f", legs="#e0752f", shoe="#8a4b2b", bangle="#e8b931",
                  body='<path d="M-42 -66 q42 -14 84 0 l22 196 q-64 10 -128 0z" fill="#e0752f"/>'
                       '<path d="M-64 128 q64 8 128 0" stroke="#e8b931" stroke-width="8" fill="none"/>'
                       '<path d="M-44 -62 q66 34 86 120 l14 0 q-16 -100 -74 -126z" fill="#c2522a"/>'
                       '<path d="M-36 -58 q60 32 80 116" stroke="#e8b931" stroke-width="4" fill="none"/>', sleeve_len=30))
    # 5. Dadi: grandmother, cream saree, grey bun, glasses, a little shorter
    L.append(dict(id="dadi", name="Dadi", role="grandmother", age="70s", gender="female", scale=0.92,
                  skin=SKIN["d"], brow="#cfcfcf", lip="#7d3b33", eye_y=-134,
                  hair_back='<circle cx="0" cy="-194" r="22" fill="#d9d9d9"/>',
                  hair_front='<path d="M-52 -128 q0 -68 52 -68 q52 0 52 68 q-12 -36 -52 -44 q-40 8 -52 44z" fill="#d9d9d9"/>',
                  head_top='<g fill="none" stroke="#6b4a2f" stroke-width="3"><circle cx="-19" cy="-134" r="12"/><circle cx="19" cy="-134" r="12"/><path d="M-7 -134 h14"/></g>',
                  sleeve="#f3ead4", legs="#f3ead4", shoe="#7a6a55",
                  body='<path d="M-42 -66 q42 -14 84 0 l22 196 q-64 10 -128 0z" fill="#f3ead4"/>'
                       '<path d="M-64 126 q64 8 128 0" stroke="#7b2d3b" stroke-width="8" fill="none"/>'
                       '<path d="M-44 -62 q66 34 86 120 l14 0 q-16 -100 -74 -126z" fill="#e5d8b8"/>'
                       '<path d="M-36 -58 q60 32 80 116" stroke="#7b2d3b" stroke-width="4" fill="none"/>', sleeve_len=36))
    # 6. Chotu: child, school uniform (white shirt, navy shorts, tie), drawn smaller via scale
    hb, hf = hair_short("#2a1a12")
    L.append(dict(id="chotu", name="Chotu", role="school boy", age="8", gender="male", scale=0.72,
                  skin=SKIN["c"], brow="#2a1a12", lip="#8a3c30", eye_y=-132,
                  hair_back=hb, hair_front=hf, sleeve="#ffffff", legs=SKIN["c"], shoe="#1f2937", sleeve_len=26,
                  body='<path d="M-42 -66 q42 -12 84 0 l4 76 q-46 8 -92 0z" fill="#ffffff"/>'
                       '<path d="M-6 -64 h12 l-2 10 l6 50 l-10 10 l-10 -10 l6 -50z" fill="#c0392b"/>'
                       '<path d="M-46 8 q46 8 92 0 l2 52 h-40 l-6 -20 l-6 20 h-44z" fill="#1e3a8a"/>'))
    return L


def main():
    for c in chars():
        d = os.path.join(OUT, c["id"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "character.svg"), "w", encoding="utf-8") as f:
            f.write(character(c))
        man = {"id": c["id"], "name": c["name"], "role": c["role"], "age": c["age"], "gender": c["gender"],
               "scale": c["scale"], "file": "character.svg", "origin": "hip at (0, 0); feet on y = 130",
               "parts": ["leg-l", "leg-r", "body", "arm-l", "arm-r", "head"],
               "faces": ["neutral", "happy", "sad", "angry", "surprised", "scared"],
               "emotion_map": {"calm": "neutral", "serious": "neutral", "excited": "happy", "whisper": "neutral"},
               "mouths": ["closed", "mid", "open"], "blink": True,
               "colors": {"skin": c["skin"], "top": c["sleeve"]}, "licence": "MIT, original artwork"}
        with open(os.path.join(d, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(man, f, indent=2)
        print("made", c["id"])


if __name__ == "__main__":
    main()
