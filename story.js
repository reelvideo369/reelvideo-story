/* story.js - the SVG Animation Engine and Scene Transition Engine for story videos (Reel Video setup).
 *
 * Plain JavaScript, no libraries, no network. Everything is a pure function of the time t (seconds),
 * so reel.py capture can film any frame in any order and get the same picture.
 *
 *   <script src="build/timeline.js"></script>   <!-- window.TIMELINE, made by storypm.py plan -->
 *   <script src="story.js"></script>
 *   <svg id="stage"> <g id="s1" class="scene">...</g> <g id="s2" class="scene">...</g> ... </svg>
 *   <script> Story.run((t, sc) => { ...animate the current scene with Story helpers... }); </script>
 *
 * Story.run() sets window.render(t) for reel.py capture, shows the right scene, plays each scene's
 * transition_in from the timeline, and calls your draw function for every scene that is on screen.
 *
 * Licence: MIT. Copyright (c) 2026 Reel Video setup.
 */
(function (global) {
  "use strict";
  var TL = global.TIMELINE || { width: 1080, height: 1920, fps: 30, total_secs: 10, scenes: [], characters: [] };
  var NS = "http://www.w3.org/2000/svg";
  var S = { TL: TL, W: TL.width, H: TL.height, fps: TL.fps || 30, t: 0, transitionSecs: 0.6 };

  /* ------------------------------------------------------------ maths and easing */
  var clamp = S.clamp = function (x, a, b) { return x < a ? a : x > b ? b : x; };
  var lerp = S.lerp = function (a, b, p) { return a + (b - a) * p; };
  S.progress = function (t, t0, t1) { return t1 <= t0 ? (t >= t1 ? 1 : 0) : clamp((t - t0) / (t1 - t0), 0, 1); };
  var E = S.ease = {
    linear: function (p) { return p; },
    inQuad: function (p) { return p * p; },
    outQuad: function (p) { return 1 - (1 - p) * (1 - p); },
    inOutQuad: function (p) { return p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2; },
    inCubic: function (p) { return p * p * p; },
    outCubic: function (p) { return 1 - Math.pow(1 - p, 3); },
    inOutCubic: function (p) { return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; },
    outExpo: function (p) { return p >= 1 ? 1 : 1 - Math.pow(2, -10 * p); },
    inOutSine: function (p) { return -(Math.cos(Math.PI * p) - 1) / 2; },
    outBack: function (p) { var c = 1.70158, c3 = c + 1; return 1 + c3 * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); },
    outElastic: function (p) { return p <= 0 ? 0 : p >= 1 ? 1 : Math.pow(2, -10 * p) * Math.sin((p * 10 - 0.75) * (2 * Math.PI / 3)) + 1; },
    outBounce: function (p) {
      var n = 7.5625, d = 2.75;
      if (p < 1 / d) return n * p * p;
      if (p < 2 / d) { p -= 1.5 / d; return n * p * p + 0.75; }
      if (p < 2.5 / d) { p -= 2.25 / d; return n * p * p + 0.9375; }
      p -= 2.625 / d; return n * p * p + 0.984375;
    }
  };
  function easeOf(e) { return typeof e === "function" ? e : (E[e] || E.inOutCubic); }

  /* A damped spring from 0 to 1, as a pure function of the time since it started (seconds). */
  S.spring = function (dt, o) {
    o = o || {};
    var m = o.mass || 1, k = o.stiffness || 170, c = o.damping || 18;
    if (dt <= 0) return 0;
    var w0 = Math.sqrt(k / m), z = c / (2 * Math.sqrt(k * m));
    if (z < 1) { var wd = w0 * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w0 * dt) * (Math.cos(wd * dt) + (z * w0 / wd) * Math.sin(wd * dt)); }
    return 1 - Math.exp(-w0 * dt) * (1 + w0 * dt);
  };

  /* Seeded random numbers: the same seed gives the same numbers on every frame. */
  S.rand = function (seed) {
    var s = (seed >>> 0) || 1;
    return function () { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
  };
  /* Smooth noise in -1..1 (for gentle hand-held camera, floating, breathing). */
  S.noise = function (x, seed) {
    var i = Math.floor(x), f = x - i, r = function (n) { var v = Math.sin((n + (seed || 0) * 57.13) * 127.1) * 43758.5453; return (v - Math.floor(v)) * 2 - 1; };
    var u = f * f * (3 - 2 * f); return lerp(r(i), r(i + 1), u);
  };

  /* ------------------------------------------------------------ keyframes and colours */
  function hex(c) {
    c = String(c).replace("#", "");
    if (c.length === 3) c = c.replace(/./g, "$&$&");
    return [parseInt(c.slice(0, 2), 16), parseInt(c.slice(2, 4), 16), parseInt(c.slice(4, 6), 16)];
  }
  S.mix = function (a, b, p) {   /* two colours "#rrggbb" -> the colour p of the way between */
    var x = hex(a), y = hex(b);
    return "rgb(" + Math.round(lerp(x[0], y[0], p)) + "," + Math.round(lerp(x[1], y[1], p)) + "," + Math.round(lerp(x[2], y[2], p)) + ")";
  };
  /* key(t, [[t0, v0], [t1, v1, "outBack"], ...]): numbers, arrays of numbers or "#colours"; the ease is for the move INTO that key. */
  S.key = function (t, keys) {
    if (!keys.length) return 0;
    if (t <= keys[0][0]) return keys[0][1];
    for (var i = 1; i < keys.length; i++) {
      if (t <= keys[i][0]) {
        var a = keys[i - 1], b = keys[i], p = easeOf(b[2])(S.progress(t, a[0], b[0]));
        if (typeof a[1] === "string") return S.mix(a[1], b[1], p);
        if (Array.isArray(a[1])) return a[1].map(function (v, j) { return lerp(v, b[1][j], p); });
        return lerp(a[1], b[1], p);
      }
    }
    return keys[keys.length - 1][1];
  };

  /* ------------------------------------------------------------ the timeline */
  S.scenes = TL.scenes || [];
  S.sceneAt = function (t) {
    var sc = S.scenes, i;
    for (i = sc.length - 1; i >= 0; i--) if (t >= sc[i].start - 1e-6) return sc[i];
    return sc[0];
  };
  S.indexOf = function (sc) { return S.scenes.indexOf(sc); };
  S.local = function (t, sc) { sc = sc || S.sceneAt(t); return t - sc.start; };
  S.sceneProgress = function (t, sc) { sc = sc || S.sceneAt(t); return S.progress(t, sc.start, sc.start + sc.secs); };
  S.lineAt = function (t, sc) {
    sc = sc || S.sceneAt(t);
    for (var i = 0; i < (sc.lines || []).length; i++) { var l = sc.lines[i]; if (t >= l.start && t <= l.end) return l; }
    return null;
  };
  S.lastLine = function (t, sc) {   /* the line that is playing or was played last in this scene */
    sc = sc || S.sceneAt(t); var got = null;
    (sc.lines || []).forEach(function (l) { if (t >= l.start) got = l; });
    return got;
  };
  S.speaking = function (who, t) { var l = S.lineAt(t); return !!(l && l.who === who); };
  S.emotion = function (who, t) {   /* the emotion of who's current or last line, for faces */
    var l = null, sc = S.sceneAt(t);
    (sc.lines || []).forEach(function (x) { if (x.who === who && t >= x.start - 0.15) l = x; });
    return l ? l.emotion : "neutral";
  };
  /* How open the mouth is (0..1). Uses lip-sync data if storypm added it (TIMELINE.lipsync[wav] = [[t, open], ...]),
     else a natural talking rhythm while the line plays. */
  S.mouth = function (who, t) {
    var l = S.lineAt(t);
    if (!l || l.who !== who) return 0;
    var ls = TL.lipsync && TL.lipsync[l.wav];
    if (ls && ls.length) return clamp(S.key(t - l.start, ls), 0, 1);
    var u = t - l.start, edge = Math.min(1, u / 0.08, (l.end - t) / 0.08);
    return clamp((0.55 + 0.45 * S.noise(u * 9, 3)) * (0.6 + 0.4 * Math.abs(Math.sin(u * 13))) * edge, 0, 1);
  };
  /* Words of the current line shown so far (for captions that build in with the voice). */
  S.words = function (t, sc) {
    var l = S.lastLine(t, sc); if (!l) return { line: null, shown: [], all: [] };
    var all = String(l.text).split(/\s+/).filter(Boolean), p = S.progress(t, l.start, l.end);
    return { line: l, all: all, shown: all.slice(0, Math.max(t >= l.start ? 1 : 0, Math.ceil(p * all.length))) };
  };

  /* ------------------------------------------------------------ SVG helpers */
  /* Write words into an SVG <text> as lines no wider than maxWidth (tspans); returns the number of lines.
     Never splits a word, so joined scripts (Hindi and others) stay correct. */
  S.wrap = function (textEl, words, maxWidth, lineHeight) {
    if (typeof textEl === "string") textEl = S.$(textEl);
    while (textEl.firstChild) textEl.removeChild(textEl.firstChild);
    var x = textEl.getAttribute("x") || 0, lh = lineHeight || 1.25, lines = [], cur = [];
    var probe = S.el("tspan", {}, textEl);
    (words || []).forEach(function (w) {
      probe.textContent = cur.concat([w]).join(" ");
      if (cur.length && probe.getComputedTextLength() > maxWidth) { lines.push(cur.join(" ")); cur = [w]; } else cur.push(w);
    });
    if (cur.length) lines.push(cur.join(" "));
    textEl.removeChild(probe);
    lines.forEach(function (l, i) { var ts = S.el("tspan", { x: x, dy: i ? lh + "em" : "0" }, textEl); ts.textContent = l; });
    return lines.length;
  };
  S.$ = function (sel, root) { return (root || document).querySelector(sel); };
  S.$$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  S.el = function (tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in (attrs || {})) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  };
  /* Put SVG markup (a character or a background) into a group: Story.mount("#s1 .bg", svgText). */
  S.mount = function (target, markup) {
    var g = typeof target === "string" ? S.$(target) : target;
    var doc = new DOMParser().parseFromString(markup, "image/svg+xml"), root = doc.documentElement;
    while (g.firstChild) g.removeChild(g.firstChild);
    Array.prototype.slice.call(root.childNodes).forEach(function (n) { g.appendChild(document.importNode(n, true)); });
    return g;
  };
  /* Move, turn, scale and fade a group. o: {x, y, scale, sx, sy, rot, ox, oy (pivot), opacity}. */
  S.set = function (e, o) {
    if (typeof e === "string") e = S.$(e);
    if (!e) return e;
    var ox = o.ox != null ? o.ox : +(e.getAttribute("data-ox") || 0), oy = o.oy != null ? o.oy : +(e.getAttribute("data-oy") || 0);
    var sx = o.sx != null ? o.sx : (o.scale != null ? o.scale : 1), sy = o.sy != null ? o.sy : (o.scale != null ? o.scale : 1);
    e.setAttribute("transform", "translate(" + ((o.x || 0) + ox) + " " + ((o.y || 0) + oy) + ") rotate(" + (o.rot || 0) + ") scale(" + sx + " " + sy + ") translate(" + (-ox) + " " + (-oy) + ")");
    if (o.opacity != null) e.setAttribute("opacity", clamp(o.opacity, 0, 1));
    return e;
  };
  /* A character rig: parts are groups with class names (head, body, arm-l, arm-r, leg-l, leg-r, eyes, mouth ...)
     and their pivot in data-ox / data-oy. pose(char, {"arm-l": 25, head: -5}) turns each part (degrees). */
  S.pose = function (root, angles) {
    if (typeof root === "string") root = S.$(root);
    for (var part in angles) {
      var p = root.querySelector("." + part);
      if (p) S.set(p, { rot: angles[part] });
    }
    return root;
  };
  /* Show the right mouth: groups .mouth-closed, .mouth-open (and optional .mouth-mid). */
  S.lips = function (root, open) {
    if (typeof root === "string") root = S.$(root);
    var hasMid = !!root.querySelector(".mouth-mid");
    var st = open > 0.6 ? "o" : open > 0.25 ? (hasMid ? "m" : "o") : "c";
    S.$$(".mouth-closed", root).forEach(function (e) { e.setAttribute("opacity", st === "c" ? 1 : 0); });
    S.$$(".mouth-mid", root).forEach(function (e) { e.setAttribute("opacity", st === "m" ? 1 : 0); });
    S.$$(".mouth-open", root).forEach(function (e) { e.setAttribute("opacity", st === "o" ? 1 : 0); });
  };
  /* Show one expression group (.face-happy, .face-sad ...) of a character; the others are hidden. */
  S.face = function (root, emotion) {
    if (typeof root === "string") root = S.$(root);
    var faces = S.$$("[class*='face-']", root).filter(function (f) { return !f.classList.contains("face-skin"); });
    var want = root.querySelector(".face-" + emotion) ? emotion : "neutral";
    faces.forEach(function (f) { f.setAttribute("opacity", f.classList.contains("face-" + want) ? 1 : 0); });
  };
  /* Blink: true for 0.12 s every few seconds (seeded per character so they do not blink together). */
  S.blinking = function (t, seed) {   /* never at the very start of a video; each seed blinks at its own moment */
    var period = 3.2 + 1.7 * Math.abs(S.noise(seed || 1, 9)), off = 0.6 + ((seed || 0) * 0.618 % 1) * (period - 0.8);
    return t > 0.3 && ((t + period - off) % period) < 0.12;
  };
  /* A point along a path (0..1) and the direction there, for things that follow a path. */
  S.along = function (path, p) {
    if (typeof path === "string") path = S.$(path);
    var L = path.getTotalLength(), a = path.getPointAtLength(clamp(p, 0, 1) * L), b = path.getPointAtLength(clamp(p + 0.001, 0, 1) * L);
    return { x: a.x, y: a.y, angle: Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI };
  };
  /* Draw a line on (0 = hidden, 1 = fully drawn). */
  S.drawOn = function (path, p) {
    if (typeof path === "string") path = S.$(path);
    var L = path.getTotalLength();
    path.style.strokeDasharray = L; path.style.strokeDashoffset = L * (1 - clamp(p, 0, 1));
  };
  /* Parallax: children with data-depth (0 = far and still, 1 = moves with the camera) shift with the camera x/y. */
  S.parallax = function (root, camX, camY) {
    S.$$("[data-depth]", root).forEach(function (e) { var d = +e.getAttribute("data-depth"); S.set(e, { x: -camX * d, y: -camY * d }); });
  };
  /* The camera of a scene: {zoom, x, y, rot, shake} on its .cam group (scales around the screen centre). */
  S.camera = function (sceneEl, o, t) {
    var cam = sceneEl.querySelector(".cam") || sceneEl; o = o || {};
    var sh = o.shake || 0, z = o.zoom || 1;
    var jx = sh ? S.noise(t * 6, 1) * sh : 0, jy = sh ? S.noise(t * 6, 2) * sh : 0;
    S.set(cam, { x: -(o.x || 0) + jx, y: -(o.y || 0) + jy, scale: z, rot: o.rot || 0, ox: S.W / 2, oy: S.H / 2 });
    return cam;
  };

  /* ------------------------------------------------------------ characters from the asset library (build/assets.js) */
  S.assets = global.ASSETS || { characters: {} };
  var EMO = { calm: "neutral", serious: "neutral", excited: "happy", whisper: "neutral" };
  /* Put a character of story.json into a group: Story.addCharacter("arjun", sceneGroup.querySelector(".cam")).
     Returns the character's group (class "char char-<id>"); place it with Story.animate. */
  S.addCharacter = function (id, parent, o) {
    var a = S.assets.characters[id];
    if (!a) throw new Error("character \"" + id + "\" is not in build/assets.js (check characters[].art in story.json)");
    if (typeof parent === "string") parent = S.$(parent);
    var g = S.el("g", { "class": "char char-" + id, "data-char": id }, parent);
    var inner = S.el("g", { "class": "char-art" }, g);
    S.mount(inner, a.svg);
    g._scale = (a.manifest && a.manifest.scale) || 1;
    g._map = Object.assign({}, EMO, (a.manifest && a.manifest.emotion_map) || {});
    g._seed = id.length * 7.3 + id.charCodeAt(0);
    if (o) S.animate(g, id, 0, o);
    return g;
  };
  /* Animate a character at time t. o: {x, y, scale, facing (1 right, -1 left), walk (true while walking), lookX,
     armL, armR, head, legL, legR (degrees, override the natural pose), wave (true), emotion (override)}.
     By default: breathing, blinking, talking gestures, the face for the line's emotion and the mouth for the voice. */
  S.animate = function (g, who, t, o) {
    o = o || {};
    var talk = S.speaking(who, t), sd = g._seed || 1, sc = (o.scale || 1) * (g._scale || 1);
    var breathe = Math.sin(t * 2.2 + sd) * 2.5;
    var walk = o.walk ? Math.sin(t * 9) : 0;
    S.set(g, { x: o.x || 0, y: (o.y || 0) + breathe - (o.walk ? Math.abs(walk) * 6 : 0), sx: sc * (o.facing === -1 ? -1 : 1), sy: sc, ox: 0, oy: 0 });
    var gest = talk ? S.noise(t * 2.5, sd) : 0;
    var armL = o.armL != null ? o.armL : (o.walk ? -22 * walk : talk ? 8 + 16 * gest : 3);
    var armR = o.armR != null ? o.armR : o.wave ? -150 + 14 * Math.sin(t * 9) : (o.walk ? 22 * walk : talk ? -10 - 18 * S.noise(t * 2.2, sd + 4) : -3);
    S.pose(g, { "arm-l": armL, "arm-r": armR, "leg-l": o.legL != null ? o.legL : 20 * walk, "leg-r": o.legR != null ? o.legR : -20 * walk,
                head: o.head != null ? o.head : (talk ? 4 * S.noise(t * 1.7, sd + 9) : 1.5 * Math.sin(t * 0.9 + sd)) });
    var emo = o.emotion || S.emotion(who, t);
    var head = g.querySelector(".head") || g;
    S.face(head, (g._map && g._map[emo]) || emo);
    S.lips(g, S.mouth(who, t));
    var blink = S.blinking(t, sd), e1 = g.querySelector(".eyes"), e2 = g.querySelector(".eyes-shut");
    if (e1) e1.setAttribute("opacity", blink ? 0 : 1);
    if (e2) e2.setAttribute("opacity", blink ? 1 : 0);
    return g;
  };

  /* ------------------------------------------------------------ the Scene Transition Engine */
  var defs, clipRect, clipCircle, veil, blurF;
  function ensureDefs(svg) {
    if (defs) return;
    defs = S.el("defs", {}, svg);
    var c1 = S.el("clipPath", { id: "st-clip-rect", clipPathUnits: "userSpaceOnUse" }, defs);
    clipRect = S.el("rect", { x: 0, y: 0, width: S.W, height: S.H }, c1);
    var c2 = S.el("clipPath", { id: "st-clip-circle", clipPathUnits: "userSpaceOnUse" }, defs);
    clipCircle = S.el("circle", { cx: S.W / 2, cy: S.H / 2, r: 0 }, c2);
    var f = S.el("filter", { id: "st-blur", x: "-20%", y: "0", width: "140%", height: "100%" }, defs);
    blurF = S.el("feGaussianBlur", { stdDeviation: "0 0" }, f);
    veil = S.el("rect", { x: 0, y: 0, width: S.W, height: S.H, fill: "#000", opacity: 0, "pointer-events": "none" }, svg);
  }
  function reset(e) { e.removeAttribute("clip-path"); e.removeAttribute("filter"); e.setAttribute("opacity", 1); e.setAttribute("transform", ""); }
  /* One transition, p from 0 to 1: prev = the scene going out (or null), cur = the scene coming in. */
  S.transitions = {
    "cut": function (p, prev, cur) { if (prev) prev.style.display = "none"; },
    "fade": function (p, prev, cur) { cur.setAttribute("opacity", E.inOutSine(p)); },
    "dip-black": function (p, prev, cur) { dip(p, prev, cur, "#000"); },
    "dip-white": function (p, prev, cur) { dip(p, prev, cur, "#fff"); },
    "wipe-left": function (p, prev, cur) { var w = S.W * E.inOutCubic(p); clipRect.setAttribute("x", S.W - w); clipRect.setAttribute("width", w); cur.setAttribute("clip-path", "url(#st-clip-rect)"); },
    "wipe-right": function (p, prev, cur) { clipRect.setAttribute("x", 0); clipRect.setAttribute("width", S.W * E.inOutCubic(p)); cur.setAttribute("clip-path", "url(#st-clip-rect)"); },
    "push-left": function (p, prev, cur) { var q = E.inOutCubic(p); if (prev) S.set(prev, { x: -S.W * q }); S.set(cur, { x: S.W * (1 - q) }); },
    "push-right": function (p, prev, cur) { var q = E.inOutCubic(p); if (prev) S.set(prev, { x: S.W * q }); S.set(cur, { x: -S.W * (1 - q) }); },
    "iris": function (p, prev, cur) { clipCircle.setAttribute("r", Math.hypot(S.W, S.H) / 2 * E.inOutCubic(p)); cur.setAttribute("clip-path", "url(#st-clip-circle)"); },
    "zoom": function (p, prev, cur) { var q = E.outCubic(p); S.set(cur, { scale: lerp(1.25, 1, q), ox: S.W / 2, oy: S.H / 2, opacity: q }); if (prev) S.set(prev, { scale: lerp(1, 0.85, q), ox: S.W / 2, oy: S.H / 2 }); },
    "whip": function (p, prev, cur) {
      var q = E.inOutQuad(p), b = Math.sin(Math.PI * p) * 40;
      blurF.setAttribute("stdDeviation", b.toFixed(1) + " 0");
      if (prev) { S.set(prev, { x: -S.W * q }); prev.setAttribute("filter", "url(#st-blur)"); }
      S.set(cur, { x: S.W * (1 - q) }); cur.setAttribute("filter", "url(#st-blur)");
    }
  };
  function dip(p, prev, cur, colour) {
    veil.setAttribute("fill", colour); veil.setAttribute("opacity", 1 - Math.abs(2 * p - 1));
    if (prev) prev.style.display = p < 0.5 ? "" : "none";
    cur.style.display = p >= 0.5 ? "" : "none";
  }

  /* ------------------------------------------------------------ run */
  S.svg = null;
  S.run = function (draw, opts) {
    opts = opts || {};
    var svg = S.svg = typeof opts.svg === "string" ? S.$(opts.svg) : (opts.svg || S.$("svg#stage") || S.$("svg"));
    svg.setAttribute("viewBox", "0 0 " + S.W + " " + S.H);
    svg.setAttribute("width", S.W); svg.setAttribute("height", S.H);
    svg.style.display = "block";
    ensureDefs(svg);
    if (opts.transitionSecs) S.transitionSecs = opts.transitionSecs;
    var groups = {};
    S.scenes.forEach(function (sc) { groups[sc.id] = svg.querySelector("#" + sc.id); });
    S.group = function (id) { return groups[id]; };
    global.render = function (t) {
      S.t = t;
      var cur = S.sceneAt(t), i = S.indexOf(cur), prev = i > 0 ? S.scenes[i - 1] : null;
      var D = Math.min(S.transitionSecs, cur.secs * 0.5, prev ? prev.secs * 0.5 : 9);
      var kind = cur.transition_in || "cut", inT = prev && kind !== "cut" && t < cur.start + D;
      S.scenes.forEach(function (sc) { var g = groups[sc.id]; if (g) { reset(g); g.style.display = "none"; } });
      veil.setAttribute("opacity", 0);
      var gc = groups[cur.id], gp = prev ? groups[prev.id] : null;
      if (inT && gp) {   /* the old scene stays on screen, frozen at its last moment, under the new one */
        gp.style.display = "";
        draw(prev.start + prev.secs - 1 / S.fps, prev, gp);
      }
      if (gc) { gc.style.display = ""; draw(t, cur, gc); }
      if (inT && gc) (S.transitions[kind] || S.transitions.fade)(S.progress(t, cur.start, cur.start + D), gp, gc);
      if (gc && gp && inT) gc.parentNode.appendChild(gc);   /* the new scene on top */
      if (veil.parentNode) veil.parentNode.appendChild(veil);
    };
    global.render(0);
    return S;
  };

  global.Story = S;
})(window);
