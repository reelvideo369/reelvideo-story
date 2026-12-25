#!/usr/bin/env bash
# reelvideo-story: the story kit for the Reel Video setup: adds storypm.py (Project Manager) and story.js (animation engine)
# to ~/reel-video/tools, then makes a 12-second test story video. Run it AFTER the setup from
# https://github.com/reelvideo369/reelvideo-setup is installed.
#   bash install.sh          install + test
#   bash install.sh --no-test
set -u
KIT="$(cd "$(dirname "$0")" && pwd)"
RV="$HOME/reel-video"
PY="$RV/.venv/bin/python"
if [ ! -f "$RV/tools/reel.py" ] || [ ! -x "$PY" ]; then
  echo "FAIL: the Reel Video setup is not installed yet. Install it first: https://github.com/reelvideo369/reelvideo-setup"
  exit 1
fi
missing=$("$PY" - <<'PYEOF'
import importlib.util
need = {"numpy": "numpy", "scipy": "scipy", "soundfile": "soundfile", "playwright": "playwright", "PIL": "pillow"}
print(" ".join(pip for mod, pip in need.items() if importlib.util.find_spec(mod) is None))
PYEOF
)
if [ -n "$missing" ]; then
  echo "FAIL: these Python packages are missing in $RV/.venv: $missing"
  echo "Add them with: $PY -m pip install $missing   (the same list as the setup README, Step 2)"
  exit 1
fi
cp "$KIT/storypm.py" "$KIT/story.js" "$RV/tools/"
mkdir -p "$RV/story-kit" && rm -rf "$RV/story-kit/assets"; cp -r "$KIT/docs" "$KIT/example" "$KIT/assets" "$RV/story-kit/"
echo "installed: $RV/tools/storypm.py, $RV/tools/story.js, docs in $RV/story-kit"
[ "${1:-}" = "--no-test" ] && exit 0

P="$RV/projects/story-test"
if [ ! -f "$P/story.json" ]; then
  mkdir -p "$P"
  cp "$KIT/example/story.json" "$P/story.json"   # the test uses the shipped example itself
  "$PY" - "$P/story.json" <<'PYEOF'
import json, sys
p = sys.argv[1]; s = json.load(open(p))
s["size"] = "720x1280"; s["target_secs"] = 13; s["music"] = None   # small and quick for the test
json.dump(s, open(p, "w"), indent=2)
PYEOF
  cp "$KIT/example/page.html" "$P/page.html"
fi
echo "test: making $P/out/my-story.mp4 (if it prints STOPPED, run: bash install.sh again; it continues)"
"$PY" "$RV/tools/storypm.py" run "$P" --budget 400
code=$?
if [ $code -eq 0 ]; then echo "STORY KIT TEST: ALL PASS -> $P/out/my-story.mp4"; fi
exit $code
