"""animation_kit.py - get LIVELY, DETAILED, COLOURFUL teaching animations out of free LLMs.

Sits next to freellm.py. Three parts:
  1. build_animation_prompt()  - a long professional brief (design system + motion rules + storyboard + hard rules)
  2. quality_report()          - rejects bland output (too few animations, too few colours, no background ...)
  3. make_animation()          - storyboard -> code -> check (syntax / render / quality) -> auto-repair loop

    from freellm import FreeLLM
    from animation_kit import make_animation, python_syntax_check
    llm = FreeLLM()
    r = make_animation(llm, "How a transistor works", library="manim", audience="Class 12 physics")
    open("scene.py", "w").write(r.code)          # then:  manim -qh scene.py Main

Libraries: "manim" (Python, Manim Community), "remotion" (React + TypeScript + inline SVG), "canvas" (one HTML file),
"moviepy" (Python), "svg" (one animated SVG).
Nothing here is verified against a real model from this sandbox: judge the output by rendering it, and use
llm.compare(...) to find which of your free models does best.
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Optional

from dataclasses import dataclass, field

from freellm import AllModelsFailed, FreeLLM, BuildResult, extract_code

LIBRARIES = ("manim", "canvas", "moviepy", "svg", "remotion")
LANG = {"manim": "python", "moviepy": "python", "canvas": "html", "svg": "svg", "remotion": "tsx"}
EXT = {"python": "py", "html": "html", "svg": "svg", "tsx": "tsx"}
SIZE = {"remotion": (1280, 720)}                 # everything else: 1920x1080

# --------------------------------------------------------------------------- #
# 1. The prompt
# --------------------------------------------------------------------------- #
SYSTEM_PROMPT = """You are a senior motion-graphics designer and educator at a top studio (think 3Blue1Brown, Kurzgesagt, \
Veritasium, Ted-Ed). You write production-quality animation code that students actually want to watch.

Your non-negotiables:
- LIVELY: something is always moving gently (breathing glows, drifting particles, pulsing highlights) while the main idea animates.
- COLOURFUL but disciplined: one coherent palette, colour carries meaning (the same idea always has the same colour).
- DETAILED: layered backgrounds, soft glows, shadows, rounded cards, icons drawn from primitives, labels, callouts, \
arrows, counters, progress bar. No empty screens, no walls of text.
- PEDAGOGICAL: one new idea at a time, build it step by step, show a concrete example with real numbers, end with a recap.
- COMPLETE: the file runs as-is, top to bottom. You never write placeholders, TODOs, '...', 'rest of the code', or \
pseudo-code. You never truncate. If the scene is long, make it long.
Reply with ONE code block containing the full file and nothing else (comments inside the code are welcome)."""

PALETTE = {
    "background_top": "#0B1026", "background_bottom": "#1B1446",
    "primary (main idea)": "#4CC9F0", "secondary (comparison)": "#F72585", "accent (highlight / result)": "#FFD166",
    "success / correct": "#06D6A0", "warning / error": "#FF6B6B", "violet (structure)": "#9B5DE5",
    "text": "#F8F9FA", "muted text": "#AAB2D5",
}

_DESIGN = """DESIGN SYSTEM (use exactly this, define each colour once as a named constant at the top):
{palette}
- Background: a vertical gradient from background_top to background_bottom (never flat black or flat white), plus a \
slow-moving layer of 40-80 tiny soft particles or a faint grid for depth.
- Shapes: rounded corners, thin bright outlines with a soft glow (draw each glowing shape twice: a wide translucent \
copy underneath and the crisp copy on top), subtle drop shadows under cards.
- Typography: one clean sans-serif; title large, body medium, labels small; strong contrast; max 2 lines of text on \
screen per idea; key words highlighted in the accent colour.
- Layout: respect a safe margin of 6% on every side; title top-left, a thin progress bar along the bottom; nothing overlaps \
unintentionally; everything is centred or aligned on a clear grid."""

_MOTION = """MOTION RULES (this is what separates professional from bland):
- Never pop things in. Every element enters with an ease (ease-out for arrivals, ease-in-out for moves) and leaves with a fade/shrink.
- Stagger groups: elements of a list or diagram appear one after another, 0.08-0.15 s apart, not all at once.
- Anticipation and follow-through: a tiny scale-up/overshoot when something important lands, a quick flash or ring pulse on the key moment.
- Draw lines, curves and arrows as they are being traced (stroke draw-on), not as finished pictures.
- Move the 'camera': slow push-in or pan across each scene, and cross-fade or wipe between scenes (0.6-0.8 s), never hard cuts.
- Guide the eye: highlight the thing being discussed (glow, scale 1.1, colour change), dim everything else to 35 % opacity.
- Numbers count up/down smoothly; graphs plot themselves; values on screen always match the maths.
- Idle life: when nothing important moves, still animate something subtle (floating, shimmering, rotating slowly).
- Pace: a new concept every 8-12 seconds; pause 0.5-1 s after each key reveal so students can absorb it."""

_STRUCTURE = """STRUCTURE (total about {duration} seconds, at {w}x{h}, 30 fps):
1. HOOK (0-8 s): a surprising question, a vivid image or a real-world example on screen. Animated title card with the topic name.
2. BUILD (about 55 % of the time): explain the idea in 3-5 small steps. Each step = one visual change + one short caption.
3. WORKED EXAMPLE (about 25 %): a concrete example with real numbers, shown step by step, results highlighted in the accent colour.
4. RECAP (about 10 %): 3 bullet points appearing one by one with icons, then a 'Can you answer this?' question teaser.
Captions: short, friendly, in {language}, shown as a lower-third banner; write them as if a teacher is talking."""

# Ready-made art the model may import (Remotion mode). name -> (module, how to use it)
COMPONENTS: dict[str, tuple[str, str]] = {
    "Person": ("./People", '<Person kind="boy|girl|man|woman|elder" x y scale pose={POSES.wave} mouth="smile|open|o|flat|sad" look={-1..1} '
               'walk={radians, optional} frame={frame} skin hair shirt pants shoes flip/> - a finished human with face, hair, clothes; feet at (x,y), '
               '~230px (kids) or ~300px (adults) tall at scale 1. Pose = {l:[upper,fore], r:[upper,fore]} degrees from straight down '
               '(180 = arm straight up). Presets: POSES.stand|wave|waveBoth|handsUp|point|scrub|hips|hold. To animate an arm, interpolate the numbers '
               'between two poses each frame (e.g. {l: [interpolate(...), interpolate(...)], r: ...}). Colour sets: SKIN.light|wheat|tan|brown|dark, '
               'HAIR.black|brown|auburn|blond|grey. For kind="elder" (white hair, glasses, moustache, walking stick are automatic; glasses/stick/moustache props can switch them off) the right hand holds the stick, so give him arm poses only on the left. While walking pass walk={frame*0.22}; to stop him, pass walk={undefined}. NEVER draw people yourself: always use Person."'),
    "POSES": ("./People", "pose presets for Person"), "SKIN": ("./People", "skin colours"), "HAIR": ("./People", "hair colours"),
    "VillageWorld": ("./World", '<VillageWorld frame scroll/> sky+sun+clouds+birds+hills+huts+trees+road in parallax layers; scroll = distance walked in px '
                    '(world moves with it; 0 = world stands still). Draw <Person> AFTER it, feet at y~655, x~420. 1280x720.'),
    "BanyanTree": ("./World", '<BanyanTree x y scale frame/> big shady tree (base of trunk at x,y, ~460px wide); animate x with interpolate so it scrolls into view'),
    "Sky": ("./World", '<Sky frame/> sky, sun, drifting clouds'), "Hills": ("./World", '<Hills scroll/> distant hills'),
    "Village": ("./World", '<Village scroll/> huts and trees'), "Trees": ("./World", '<Trees scroll/> foreground trees, milestone, lamp post'),
    "Road": ("./World", '<Road scroll/> dirt road with moving dashes'), "Birds": ("./World", '<Birds frame y/> flying birds'),
    "Germ": ("./Illustrations", '<Germ x y scale frame color/> spiky germ with eyes, ~120px; give each a different frame offset'),
    "Bubble": ("./Illustrations", '<Bubble x y scale frame/> glossy soap bubble ~100px'),
    "Faucet": ("./Illustrations", '<Faucet x y scale open={0..1}/> chrome tap; spout opening at (x+135*scale, y-33*scale): put <Water> there'),
    "Water": ("./Illustrations", '<Water x y length width frame/> flowing stream falling from (x,y)'),
    "CheckBadge": ("./Illustrations", '<CheckBadge x y scale progress={0..1} frame/> green done badge'),
    "Sparkle": ("./Illustrations", '<Sparkle x y frame color/> four-point sparkle'),
}
ALL_COMPONENTS = ["Person", "VillageWorld", "BanyanTree", "Germ", "Bubble", "Faucet", "Water", "CheckBadge", "Sparkle"]
ALLOWED_IMPORTS = ("react", "remotion", "./Illustrations", "./People", "./World")


_LIB_RULES = {
    "manim": """LIBRARY: Manim Community Edition (v0.18+). Start with `from manim import *` (plus `import numpy as np`, `import random` if needed).
- One class named `Main(Scene)` (use `ThreeDScene` only if 3D is essential). Set `self.camera.background_color` AND add a gradient \
backdrop (e.g. a full-screen Rectangle with `set_fill(color=[TOP, BOTTOM], opacity=1)` or an ImageMobject-free equivalent).
- Use only built-in Manim features and the standard library + numpy. No external image/audio/font files, no network, no LaTeX \
unless you wrap it so that the scene still runs when LaTeX is missing (prefer `Text`/`MarkupText` over `Tex`/`MathTex`; if you need maths, \
use `MathTex` only for short formulas).
- Use rich animation vocabulary: LaggedStart, LaggedStartMap, Succession, AnimationGroup, DrawBorderThenFill, Create, Write, \
GrowFromCenter, FadeIn(shift=...), Indicate, Flash, Circumscribe, ShowPassingFlash, ApplyWave, Transform/ReplacementTransform, \
ValueTracker + always_redraw + DecimalNumber for live values, TracedPath, `self.camera.frame` is NOT available in Scene: for camera moves use `MovingCameraScene`.
- Prefer `MovingCameraScene` for push-ins. Use `rate_func=smooth`, `there_and_back`, `ease_out_cubic` etc. deliberately.
- Add at least 25 `self.play(...)` calls with explicit `run_time`, and use `self.wait(...)` for pacing.
- Put reusable pieces in helper methods/functions (glow_circle(), card(), caption(), icon_*()) to keep the file organised.""",
    "canvas": """LIBRARY: a SINGLE self-contained HTML file using the 2D Canvas API (no libraries, no CDN, no external files).
- A 1920x1080 <canvas> scaled to fit the window (CSS), `requestAnimationFrame` loop driven by ONE global timeline `t` in seconds \
(so every frame is deterministic: draw(t)). Provide `window.seek(t)` and `window.duration` so a recorder can step frames, and auto-play + loop button.
- Build helpers: ease functions (easeOutCubic, easeInOutCubic, easeOutBack), lerp, clamp, `seg(t, start, end)` returning eased 0..1 progress, \
gradient backgrounds, glow via shadowBlur, rounded rectangles, arrows, text with word wrap, particles with fixed seeds.
- Scenes are functions of t; cross-fade between them; draw-on strokes using setLineDash; counters animate; parallax particle layers.
- No alert/prompt, no external requests, no libraries. Everything inside <script> in the same file.""",
    "moviepy": """LIBRARY: Python with moviepy (v1.0.3 or 2.x), numpy and Pillow (PIL) only.
- Render every frame yourself in `make_frame(t)` with PIL ImageDraw on a 1920x1080 RGB image (anti-alias by drawing at 2x and downscaling \
when quality matters), return a numpy array; compose scenes as functions of t with easing helpers.
- Gradient background via numpy, glow via GaussianBlur composite, rounded rectangles, arrows, particles with a fixed random seed.
- Use only the default PIL font fallback or `ImageFont.load_default()` unless a font path exists; no external assets, no network.
- End with `VideoClip(make_frame, duration=D).write_videofile("output.mp4", fps=30, codec="libx264")`.""",
    "svg": """LIBRARY: ONE animated SVG file (SMIL <animate>/<animateTransform>/<set> and CSS @keyframes only, no JavaScript, no external files).
- viewBox 0 0 1920 1080; define gradients, glow filters (feGaussianBlur + feMerge) and reusable <symbol>s in <defs>.
- Build a master timeline with `begin` offsets; ease via keySplines (calcMode="spline"); draw-on strokes via stroke-dasharray/dashoffset; loop at the end.
- Layered parallax background, stagger groups with incremental `begin`, text in <text> with tspan highlights.""",
}

_LIB_RULES["remotion"] = """LIBRARY: Remotion (React + TypeScript) with 100% inline SVG. Output ONLY the TypeScript React code for \
`export const DynamicScene: React.FC = () => { ... }` (raw code, no commentary).
- Imports allowed: React, `{ AbsoluteFill, useCurrentFrame, interpolate, spring, useVideoConfig, Easing, Sequence }` from 'remotion'@@COMP@@.
  No other imports, no external URLs, fonts, images or libraries.
- Root: `<AbsoluteFill><svg width="@@W@@" height="@@H@@" viewBox="0 0 @@W@@ @@H@@">...</svg></AbsoluteFill>`.
- Total length: `durationInFrames` (@@F@@ frames at 30 fps, @@D@@ s): read it from useVideoConfig(), never hard-code it. Split it into 3 acts by frame ranges (setup / process / resolution) and drive every motion
  with `interpolate(frame, [a, b], [x, y], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic) })` or `spring()`.
- ART DIRECTION: no stick figures, plain circles for hands, or rectangles for water. Draw multi-layered vector illustrations with smooth
  cubic-bezier `<path>` curves (proper forearms with cuffs, palms with five distinct fingers and a thumb, metallic taps with handles,
  germs with spikes, eyes and cilia, translucent bubbles with specular highlights). Group each object in a <g> with a transform you animate.
- DEPTH: a `<defs>` block with at least 4 `<linearGradient>`/`<radialGradient>`s (skin, metal, water, glow, background) and a blur/glow filter;
  layer background environment -> midground props -> animated subjects -> HUD/labels. Never a flat single-colour background.
- LIFE: nothing is ever static: `Math.sin(frame * 0.2)` floating, wiggling, rippling; 15+ particles or bubbles of different sizes using
  deterministic positions (no Math.random: renders must be repeatable); `spring()` entrances for callout cards.
- HUD: header bar with the lesson title and an animated step pill / progress bar that changes with the acts ("Step 1: ..." -> "Step 2: ..." -> ...).
- SIZE: keep the file COMPACT and finish it: at most about 400 lines, no comments, build repeated shapes with arrays + `.map()` and small helper
  components. A complete shorter file beats a long one that is cut off (a cut-off file is useless).
- Keep it one file, valid TSX, every tag closed, no `any` tricks that break compilation."""

_REQUIRED_FINISH = """BEFORE YOU ANSWER, silently check this list and fix the code until every item is true:
[ ] gradient background + moving ambient layer  [ ] one named palette, used consistently  [ ] every element eases in and out
[ ] staggered reveals  [ ] glow/highlight on the key idea  [ ] animated title + progress bar + captions
[ ] a worked example with real numbers  [ ] recap + teaser question  [ ] runs with no missing files or libraries
[ ] no placeholders, no '...', nothing truncated  [ ] total length about {duration} seconds."""


_SHORT_STRUCTURE = """STRUCTURE (a clip of about @@D@@ seconds = @@F@@ frames at 30 fps, @@W@@x@@H@@). Read the real length with \
`const { durationInFrames, fps } = useVideoConfig();` and derive EVERY act boundary from it (a1 = durationInFrames*0.33, a2 = durationInFrames*0.66): never hard-code frame numbers, because the video length can change.
Act 1 (0-33 %, frames 0-@@A1@@): establish the character, the place and the first action; title banner at the top.
Act 2 (33-66 %, frames @@A1@@-@@A2@@): the core event, lesson or change (a discovery, a problem, weather, a milestone). A NEW visual happens here: do not just repeat act 1.
Act 3 (66-100 %, frames @@A2@@-@@F@@): the resolution, the takeaway, a final badge or lesson banner that springs in and holds for the last second.
Tell a story with a beginning, middle and end; longer clips need more happening, not slower motion (one new visual event about every 4-5 seconds).
CAPTIONS: a rounded subtitle bar at the bottom whose text changes for each act (one short friendly sentence in @@LANG@@, spring() in when the act starts).
JOURNEY / WALKING SCENES: the character stays near x=420 and the WORLD scrolls (parallax: far layers slower, near layers faster).
`scroll` must be the SUM of the walking speed over frames (compute it with a loop up to the current frame or an integral), not frame*speed, so that when he slows down and stops the world glides to a stop instead of jumping.
Ease the stride to 0 at the end (interpolate) and let the character react (smile, wave, rest)."""

_SHORT_FINISH = """BEFORE YOU ANSWER, silently check this list and fix the code until every item is true:
[ ] gradient background + 4 or more gradients in <defs>  [ ] detailed bezier <path> artwork, no plain circles/rectangles for the main subjects
[ ] 3 acts derived from durationInFrames (never hard-coded), with clamped, eased interpolate()/spring()  [ ] caption bar that changes per act  [ ] constant micro-motion (Math.sin)  [ ] header bar + animated step pill
[ ] no Math.random, no external imports/URLs  [ ] valid TSX that compiles, nothing truncated, no placeholders."""


def system_prompt(library: str = "manim") -> str:
    """SYSTEM_PROMPT, adjusted for libraries whose host app wants raw code instead of a fenced block."""
    if library == "remotion":
        return SYSTEM_PROMPT.replace("Reply with ONE code block containing the full file and nothing else (comments inside the code are welcome).",
                                     "Reply with the full TypeScript file only: no explanations. (A single code block is also accepted.)")
    return SYSTEM_PROMPT


def build_animation_prompt(topic: str, library: str = "manim", *, audience: str = "school students (grades 8-12)",
                           duration_s: float = 90, language: str = "English", storyboard: Optional[str] = None,
                           extra: str = "", components: Optional[list | str] = None) -> str:
    """The long user prompt. `storyboard` (from make_storyboard) is injected when you use the two-step flow.
    components: names you may import from "./Illustrations" in Remotion mode, e.g. ["DetailedHands", "StudentCharacter"]."""
    if library not in LIBRARIES:
        raise ValueError(f"library must be one of {LIBRARIES}")
    w, h = SIZE.get(library, (1920, 1080))
    rule = _LIB_RULES[library]
    if library == "remotion":
        names = list(ALL_COMPONENTS) if components == "all" else list(components or [])
        # your own art (e.g. unDraw hands added to Illustrations.tsx): unknown names are imported from ./Illustrations
        if "Person" in names:
            names += [n for n in ("POSES", "SKIN", "HAIR") if n not in names]
        by_mod: dict[str, list] = {}
        for n in names:
            by_mod.setdefault(COMPONENTS.get(n, ("./Illustrations", ""))[0], []).append(n)
        comp = "".join(f", and `{{ {', '.join(ns)} }}` from '{mod}'" for mod, ns in by_mod.items())
        if names:
            comp += (" (READY-MADE ART: import it, position, scale and animate it instead of redrawing it; draw only the rest yourself.\n"
                     "  How to use it:\n" + "\n".join(f"  - {n}: {COMPONENTS[n][1]}" for n in names
                                                      if n in COMPONENTS and n not in ("POSES", "SKIN", "HAIR"))
                     + "\n  - (any other name: a custom component, import it exactly as named and pass x, y, scale props)" + ")")
        rule = (rule.replace("@@COMP@@", comp).replace("@@W@@", str(w)).replace("@@H@@", str(h))
                .replace("@@F@@", str(int(duration_s * 30))).replace("@@D@@", f"{duration_s:g}"))
    pal = "\n".join(f"  {k}: {v}" for k, v in PALETTE.items())
    short = library == "remotion" and duration_s <= 40
    frames = int(duration_s * 30)
    structure = (_SHORT_STRUCTURE.replace("@@F@@", str(frames)).replace("@@D@@", f"{duration_s:g}").replace("@@W@@", str(w))
                 .replace("@@H@@", str(h)).replace("@@A1@@", str(int(frames * .33))).replace("@@A2@@", str(int(frames * .66)))
                 .replace("@@LANG@@", language)) if short else _STRUCTURE.format(duration=duration_s, language=language, w=w, h=h)
    parts = [
        f"TOPIC: {topic}\nAUDIENCE: {audience}. They are easily bored, so be vivid, friendly and visual.\n"
        f"GOAL: a professional, richly detailed, lively and colourful explainer animation that makes this topic click.",
        (_DESIGN.format(palette=pal).replace("title top-left, a thin progress bar along the bottom",
                                             "header bar with the title at the top, step pill / progress indicator inside it")
         if short else _DESIGN.format(palette=pal)),
        "\n".join(l for l in _MOTION.splitlines() if not (short and l.startswith("- Pace:"))),
        structure,
        rule,
    ]
    if storyboard:
        parts.append("STORYBOARD TO IMPLEMENT (follow its scenes, timings, visuals and captions faithfully; you may add detail, "
                     "never remove it):\n" + storyboard.strip())
    if extra.strip():
        parts.append("EXTRA REQUIREMENTS FROM THE USER:\n" + extra.strip())
    parts.append(_SHORT_FINISH if short else _REQUIRED_FINISH.format(duration=duration_s))
    parts.append("Return the complete file now." if library == "remotion" else "Return the complete file in a single code block now.")
    return "\n\n".join(parts)


def build_storyboard_prompt(topic: str, *, audience: str = "school students (grades 8-12)", duration_s: float = 90,
                            language: str = "English", library: str = "manim") -> str:
    """Step 1 of the two-step flow: a shot list, written by a reasoning-strong model, before any code."""
    if library == "remotion" and duration_s <= 40:
        frames = int(duration_s * 30)
        return (f"Plan a lively cartoon story for school students about: {topic}\nLength {duration_s:g} s = {frames} frames at 30 fps. "
                f"Language of captions: {language}. Audience: {audience}.\n\n"
                "Write a STORYBOARD with exactly 3 acts (0-33 %, 33-66 %, 66-100 % of the frames), each with 2-3 beats. For every beat give: "
                "frame range, what the character does (walk, stop, wave, drink, point...), what the world does (scrolling, birds, weather, a new "
                "object arriving), the one-sentence caption, and the single idea the student takes away. Something NEW must happen every 4-5 seconds. "
                "End with a clear lesson. Output the storyboard only.")
    return (f"Plan a professional, lively, colourful explainer animation about: {topic}\nAudience: {audience}. "
            f"Length about {duration_s} seconds. Language: {language}.\n\n"
            "Write a STORYBOARD as a numbered list of 8-14 scenes. For EACH scene give exactly:\n"
            "  - time range (e.g. 0-8 s)\n  - what is on screen (shapes, icons, diagrams, graphs, numbers: be specific, with colours from this "
            f"palette: {', '.join(PALETTE.values())})\n  - the motion (what enters, how, in what order, camera move, transition to the next scene)\n"
            "  - the on-screen caption (one friendly sentence)\n  - the single idea the student should take away\n"
            "Include: a hook, a step-by-step build-up, ONE worked example with real numbers (give the actual numbers and "
            "results, double-check the maths), a recap, and a closing question. Make it visually rich, not text-heavy. "
            "Output the storyboard only.")


# --------------------------------------------------------------------------- #
# 2. Checks
# --------------------------------------------------------------------------- #
def python_syntax_check(code: str) -> tuple[bool, str]:
    """Cheap first gate: does it even parse? Also rejects truncated / placeholder code."""
    problems = []
    try:
        ast.parse(code)
    except SyntaxError as e:
        problems.append(f"SyntaxError line {e.lineno}: {e.msg}. The code may have been cut off: return the whole file.")
    problems += _placeholder_problems(code)
    return (not problems, "\n".join(problems))


def _placeholder_problems(code: str) -> list[str]:
    out = []
    if re.search(r"(rest of (the )?code|your code here|TODO|FIXME|implement (this|here)|\.\.\. *#|# *\.\.\.)", code, re.I):
        out.append("Placeholder/TODO text found. Write every part in full.")
    if re.search(r"^\s*\.\.\.\s*$", code, re.M):
        out.append("A line containing only '...' was found. Write the real code.")
    return out


def command_check(command: str, *, filename: str = "scene.py", timeout: int = 600,
                  cwd: Optional[str] = None) -> Callable[[str], tuple[bool, str]]:
    """A checker that writes the code to a temp file and runs a shell command ({file} is replaced). Exit code 0 = OK.
    Example: command_check("manim -ql {file}", timeout=900)   or   command_check("node --check {file}", filename="a.js")
    The command's last lines of output are sent back to the model as the problem report."""
    def check(code: str) -> tuple[bool, str]:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / filename
            p.write_text(code, "utf-8")
            try:
                r = subprocess.run(command.format(file=str(p)), shell=True, cwd=cwd or d, capture_output=True,
                                   text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                return False, f"The command timed out after {timeout}s. Make the scene lighter (fewer objects, shorter run_time)."
            if r.returncode == 0:
                return True, ""
            tail = (r.stderr or r.stdout or "").strip().splitlines()[-40:]
            return False, f"`{command}` failed (exit {r.returncode}). Last output:\n" + "\n".join(tail)
    return check


_HEX = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
_MANIM_FX = ("LaggedStart", "LaggedStartMap", "Succession", "AnimationGroup", "Indicate", "Flash", "Circumscribe",
             "ShowPassingFlash", "ApplyWave", "always_redraw", "ValueTracker", "TracedPath", "DrawBorderThenFill",
             "ReplacementTransform", "GrowFromCenter", "FadeIn", "Create")


def remotion_api_problems(code: str) -> list[str]:
    """Remotion API mistakes that only show up as a crash while rendering (and cost minutes): spring() called without
    `frame` / `fps` ("TypeError: Argument missing for parameter \"frame\""), or spring used without useVideoConfig."""
    problems: list[str] = []
    n = 0
    for m in re.finditer(r"\bspring\s*\(", code):
        n += 1
        i = m.end()
        while i < len(code) and code[i].isspace():
            i += 1
        if i >= len(code) or code[i] != "{":
            problems.append(f"spring() call #{n} must receive ONE object: spring({{ frame, fps, config: {{ damping: 12 }} }}).")
            continue
        depth, j = 0, i
        while j < len(code):
            depth += code[j] == "{"
            depth -= code[j] == "}"
            j += 1
            if depth == 0:
                break
        body = code[i:j]
        missing = [k for k in ("frame", "fps") if not re.search(rf"(^|[{{,\s]){k}\s*(:|,|}})", body)]
        if missing:
            problems.append(f"spring() call #{n} is missing {' and '.join('`' + k + '`' for k in missing)}: every call must be "
                            f"spring({{ frame, fps, config: {{ damping: 12 }} }}) (frame from useCurrentFrame(), fps from useVideoConfig()). "
                            f"Remotion throws 'Argument missing for parameter \"frame\"' otherwise.")
    if n and "useVideoConfig" not in code:
        problems.append("spring() needs `fps`: add `const { fps, durationInFrames } = useVideoConfig();` and import useVideoConfig from 'remotion'.")
    return problems[:4]


def quality_report(code: str, library: str = "manim", *, duration_s: float = 90) -> list[str]:
    """Plain-language list of what makes the animation bland. Empty list = looks rich enough.
    It is a static heuristic (counts things in the code), not a judge of how it looks."""
    n = len(code)
    colours = len(set(c.lower() for c in _HEX.findall(code)))
    issues: list[str] = []
    # Remotion scenes that import ready-made art (People / World / Illustrations) keep the detail in those files,
    # so the scene itself is legitimately shorter and needs no gradients/paths of its own.
    art = library == "remotion" and bool(re.search(r"from\s+['\"]\./(People|World|Illustrations)['\"]", code))
    if n < (1500 if art else 4500 if library == "remotion" else 3500):
        issues.append(f"The file is only {n} characters: far too short for a {duration_s}-second detailed animation. "
                      "Add more scenes, more visual detail and the worked example.")
    if colours < (6 if library != "remotion" else 8) and not art:
        issues.append(f"Only {colours} distinct hex colours are used. Use the full palette (>= 8) and colour-code ideas.")
    if library == "manim":
        plays = len(re.findall(r"self\.play\(", code))
        if plays < 25:
            issues.append(f"Only {plays} self.play() calls. A rich {duration_s}-second scene needs 25+ with run_time and easing.")
        fx = sum(1 for w in _MANIM_FX if w in code)
        if fx < 7:
            issues.append(f"Only {fx} different animation techniques used. Use staggered reveals (LaggedStart), highlights "
                          "(Indicate/Flash/Circumscribe), live values (ValueTracker+always_redraw) and Transforms.")
        if "background_color" not in code and "set_fill(color=[" not in code and "GradientImageFromArray" not in code:
            issues.append("No custom background. Set camera.background_color and add a gradient backdrop.")
        if not re.search(r"class\s+Main\s*\(", code):
            issues.append("There must be a class named Main(Scene) (or MovingCameraScene/ThreeDScene).")
        if not re.search(r"random|np\.random|Dot\(|Circle\(", code) or not re.search(r"always_redraw|updater|add_updater", code):
            issues.append("No ambient moving layer (particles / drifting dots with an updater). Add one so the screen is never static.")
    elif library == "canvas":
        if "requestAnimationFrame" not in code:
            issues.append("No requestAnimationFrame loop.")
        if "seek" not in code or "duration" not in code:
            issues.append("Missing window.seek(t) and window.duration for deterministic frame stepping.")
        if len(re.findall(r"ease", code, re.I)) < 4:
            issues.append("Use easing helpers (easeOutCubic, easeInOutCubic, easeOutBack ...) everywhere.")
        if "createLinearGradient" not in code and "createRadialGradient" not in code:
            issues.append("No gradients: add a gradient background and glows.")
    elif library == "remotion":
        if not re.search(r"export\s+const\s+DynamicScene", code):
            issues.append("Missing `export const DynamicScene: React.FC = () => {...}`.")
        if "```" in code:
            issues.append("Markdown fences inside the code: output raw TypeScript only.")
        grads = len(re.findall(r"<(linear|radial)Gradient", code))
        if grads < 4 and not art:
            issues.append(f"Only {grads} SVG gradients. Define 4+ (skin, metal, water, glow, background) in <defs>.")
        paths = len(re.findall(r"<path\b", code))
        if paths < 12 and not art:
            issues.append(f"Only {paths} <path> shapes. Draw detailed bezier artwork (fingers, cuffs, taps, germs) instead of circles and rectangles.")
        if len(re.findall(r"interpolate\(", code)) < (3 if art else 8) or "spring(" not in code:
            issues.append(f"Use at least {3 if art else 8} interpolate() calls (with clamp + easing) and spring() entrances.")
        if len(re.findall(r"Math\.sin", code)) < 2 and not art:
            issues.append("No continuous micro-motion: add Math.sin(frame * k) floating / wiggling.")
        if "Math.random" in code:
            issues.append("Math.random() makes renders non-repeatable: use deterministic positions.")
        bad = [i for i in re.findall(r"from\s+['\"]([^'\"]+)['\"]", code) if i not in ALLOWED_IMPORTS]
        if bad:
            issues.append(f"Imports not allowed: {', '.join(sorted(set(bad)))}. Use only react, remotion, ./Illustrations, ./People and ./World.")
        if re.search(r"https?://", code.replace("http://www.w3.org", "")):
            issues.append("External URLs are not allowed: everything must be inline.")
        if code.count("{") != code.count("}") or code.count("(") != code.count(")"):
            issues.append("Unbalanced braces or parentheses: the code looks cut off or malformed. Return the whole file.")
        if "<svg" not in code or "</svg>" not in code:
            issues.append("Missing the root <svg> ... </svg>.")
        if "useVideoConfig" not in code or "durationInFrames" not in code:
            issues.append("Read the length with `const { durationInFrames } = useVideoConfig();` and derive the 3 acts from it.")
        if len(re.findall(r"<text\b", code)) < 2:
            issues.append("Add a title banner and a bottom caption bar (<rect rx=...> + <text>) that changes for each act.")
    elif library == "moviepy":
        if "write_videofile" not in code:
            issues.append("The script never calls write_videofile().")
        if "make_frame" not in code:
            issues.append("No make_frame(t) function.")
    elif library == "svg":
        if "<animate" not in code and "@keyframes" not in code:
            issues.append("No animation found (<animate>, <animateTransform> or @keyframes).")
        if "linearGradient" not in code and "radialGradient" not in code:
            issues.append("No gradients defined.")
    issues += _placeholder_problems(code) if library in ("manim", "moviepy") else []
    return issues


def combined_check(library: str = "manim", *, duration_s: float = 90, render: Optional[str] = None,
                   render_timeout: int = 900, min_quality: bool = True, extra: Optional[Callable] = None) -> Callable[[str], tuple[bool, str]]:
    """syntax -> (optional) real render command -> quality report, as ONE checker for FreeLLM.build().
    render examples: "manim -ql {file}"  (Manim)   |   "python {file}"  (moviepy)   |   "node --check {file}" (JS).
    Remotion: render=... can be any command that compiles the file you drop in, e.g. a script that copies {file} into your
    project as DynamicScene.tsx and runs `npx tsc --noEmit`."""
    run = extra or (command_check(render, filename="DynamicScene.tsx" if library == "remotion" else "scene.py",
                                  timeout=render_timeout) if render else None)

    def check(code: str) -> tuple[bool, str]:
        if library in ("manim", "moviepy"):
            ok, fb = python_syntax_check(code)
            if not ok:
                return False, fb
        if run:
            ok, fb = run(code)
            if not ok:
                return False, fb
        if min_quality:
            issues = quality_report(code, library, duration_s=duration_s)
            if issues:
                return False, ("It runs, but it is too plain for a professional teaching animation. Improve it "
                               "(keep everything that already works):\n- " + "\n- ".join(issues))
        return True, ""
    return check


# --------------------------------------------------------------------------- #
# Remotion project helpers (render / compile check inside YOUR Remotion project folder)
# --------------------------------------------------------------------------- #
def _browser_args() -> list[str]:
    import shutil
    path = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
    return ["--browser-executable", path] if path else []


def _run(cmd: list[str], cwd: str, timeout: int) -> tuple[bool, str]:
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f"`{' '.join(cmd[:3])}` timed out after {timeout}s: the scene is too heavy (fewer SVG elements, no huge blur filters)."
    except FileNotFoundError as e:
        return False, f"Could not run {cmd[0]}: {e}"
    if r.returncode == 0:
        return True, ""
    return False, "\n".join((r.stderr or r.stdout or "").strip().splitlines()[-40:])


def remotion_check(project_dir: str, *, seconds: float = 15, composition: str = "EducationalScene",
                   entry: str = "src/index.ts", scene_file: str = "src/DynamicScene.tsx", typecheck: bool = True,
                   frames: Optional[list] = None, timeout: int = 300) -> Callable[[str], tuple[bool, str]]:
    """Checker for FreeLLM.build(): writes the draft into your Remotion project (OVERWRITES scene_file), runs `tsc --noEmit`
    (if the project has a tsconfig.json) and renders still frames (start / middle / end) with `npx remotion still`.
    A TypeScript or runtime error is returned as feedback so the model can fix it. Needs node + the project's dependencies."""
    root = Path(project_dir)
    total = max(30, int(seconds * 30))
    sample = frames or [1, total // 2, total - 2]

    def check(code: str) -> tuple[bool, str]:
        (root / scene_file).write_text(code, "utf-8")
        if typecheck and (root / "tsconfig.json").exists():
            ok, fb = _run(["npx", "--no-install", "tsc", "--noEmit", "-p", "."], str(root), timeout)
            if not ok:
                return False, "TypeScript errors (fix them all):\n" + fb
        for fr in sample:
            out = str(root / "out" / f"check_{fr}.png")
            (root / "out").mkdir(exist_ok=True)
            ok, fb = _run(["npx", "remotion", "still", entry, composition, out, f"--frame={fr}",
                           f"--props={json.dumps({'seconds': seconds})}", *_browser_args()], str(root), timeout)
            if not ok:
                return False, f"Remotion failed to render frame {fr} of {total}:\n" + fb
        return True, ""
    return check


def render_remotion_video(project_dir: str, out_mp4: str, *, seconds: float = 15, composition: str = "EducationalScene",
                          entry: str = "src/index.ts", timeout: int = 1800) -> tuple[bool, str]:
    """Render the whole video. Length is passed as a prop, so durationInFrames inside the scene is the real length."""
    cmd = ["npx", "remotion", "render", entry, composition, out_mp4, f"--props={json.dumps({'seconds': seconds})}", *_browser_args()]
    ok, fb = _run(cmd, project_dir, timeout)
    return ok, fb[-1500:]


# --------------------------------------------------------------------------- #
# 3. The pipeline
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# 3a. The planner: short topic -> detailed, fact-checked, step-by-step beats
#     role 1 SCRIPTWRITER (writes the beats)  ->  role 2 FACT-CHECKER (a DIFFERENT model if possible fixes science/order)
#     -> beats go into the code prompt -> coverage check proves every planned on-screen text reached the code.
# --------------------------------------------------------------------------- #
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁺⁻", "0123456789+-")


@dataclass
class Plan:
    topic: str
    beats: list = field(default_factory=list)       # [{"title","start_pct","end_pct","what_happens","visuals","motion","caption","on_screen_text","takeaway"}]
    title: str = ""
    lesson: str = ""
    facts: list = field(default_factory=list)       # the key facts the video relies on
    corrections: list = field(default_factory=list)  # what the fact-checker fixed
    models: list = field(default_factory=list)      # models that wrote / checked the plan
    raw: str = ""                                    # free text, only when the model did not return valid JSON

    @property
    def on_screen_texts(self) -> list:
        return [b["on_screen_text"].strip() for b in self.beats if isinstance(b, dict) and str(b.get("on_screen_text", "")).strip()]

    @classmethod
    def from_json(cls, text: str, topic: str = "") -> "Plan":
        """Load a plan saved with to_json() (or written/edited by hand, e.g. examples/photosynthesis_plan.json)."""
        data = _parse_json(text) or {}
        return cls(topic=topic or str(data.get("topic", data.get("title", ""))), title=str(data.get("title", "")),
                   beats=[b for b in data.get("beats", []) if isinstance(b, dict)], lesson=str(data.get("lesson", "")),
                   facts=[str(f) for f in data.get("facts", [])], corrections=[str(c) for c in data.get("corrections", [])])

    def to_json(self) -> str:
        return json.dumps({"topic": self.topic, "title": self.title, "lesson": self.lesson, "facts": self.facts,
                           "corrections": self.corrections, "beats": self.beats}, ensure_ascii=False, indent=2)

    def to_text(self, duration_s: float = 15) -> str:
        """Readable storyboard with frame ranges: this is what the code-writing model receives (and what a teacher can edit)."""
        if not self.beats:
            return self.raw
        total = int(duration_s * 30)
        out = [f"TITLE: {self.title or self.topic}", f"LESSON: {self.lesson}" if self.lesson else ""]
        if self.facts:
            out.append("KEY FACTS (must be shown correctly): " + " | ".join(self.facts))
        for i, b in enumerate(self.beats, 1):
            a, z = int(float(b.get("start_pct", 0)) / 100 * total), int(float(b.get("end_pct", 100)) / 100 * total)
            out.append(f"\nBEAT {i}: {b.get('title', '')}  (frames {a}-{z}, {a / 30:.1f}-{z / 30:.1f} s)")
            for key, label in (("what_happens", "Happens"), ("visuals", "Visuals"), ("motion", "Motion"),
                               ("caption", "Caption"), ("on_screen_text", "On-screen text (show EXACTLY)"), ("takeaway", "Student learns")):
                v = b.get(key)
                if v:
                    out.append(f"  {label}: " + (", ".join(map(str, v)) if isinstance(v, list) else str(v)))
        return "\n".join(x for x in out if x != "")


def _beat_count(duration_s: float) -> int:
    return max(4, min(10, round(duration_s / 4.5))) if duration_s <= 40 else max(8, min(14, round(duration_s / 8)))


def _parse_json(text: str):
    m = re.search(r"\{.*\}", extract_code(text, "json") if "```" in text else text, flags=re.S)
    if not m:
        return None
    raw = m.group(0)
    for cand in (raw, re.sub(r",\s*([}\]])", r"\1", raw)):          # tolerate trailing commas
        try:
            data = json.loads(cand)
            return data if isinstance(data, dict) else None
        except Exception:
            continue
    return None


_PLAN_SHAPE = """{
  "title": "short video title",
  "lesson": "the one sentence the student must remember",
  "facts": ["every scientific/mathematical fact the video states or shows, each as a short correct sentence"],
  "beats": [
    {"title": "...", "start_pct": 0, "end_pct": 14,
     "what_happens": "the cause-and-effect step in plain words",
     "visuals": ["concrete drawable things: shapes, objects, characters, arrows, labels, particles, colours"],
     "motion": "how things enter, move and interact, in order (paths, speeds, easing, camera)",
     "caption": "one friendly sentence for the subtitle bar",
     "on_screen_text": "an equation, label or number that pops up in this beat (exact text, max 40 characters), or empty",
     "takeaway": "what the student understands after this beat"}
  ]
}"""


def _words(text: str, n: int) -> str:
    w = str(text).split()
    return str(text).strip() if len(w) <= n else " ".join(w[:n]).rstrip(",;:") + "."


def trim_plan(plan: "Plan") -> "Plan":
    """Enforce the word limits even when a model ignores them (long plans make the code-writer slow and its code too long).
    on_screen_text is left alone: equations must stay exact."""
    plan.title, plan.lesson = _words(plan.title, 8), _words(plan.lesson, 18)
    plan.facts = [_words(f, 14) for f in plan.facts[:5]]
    for b in plan.beats:
        for key, n in (("what_happens", 20), ("motion", 20), ("caption", 12), ("takeaway", 10), ("title", 8)):
            if b.get(key):
                b[key] = _words(b[key], n)
        v = b.get("visuals")
        if isinstance(v, list):
            b["visuals"] = [_words(x, 10) for x in v[:3]]
        elif isinstance(v, str):
            b["visuals"] = _words(v, 30)
    return plan


def build_plan_prompt(topic: str, library: str = "manim", *, audience: str = "school students (grades 8-12)",
                      duration_s: float = 15, language: str = "English", components: Optional[list | str] = None) -> str:
    n = _beat_count(duration_s)
    names = ALL_COMPONENTS if components == "all" else list(components or [])
    avail = (f"\nReady-made art the animator can place: {', '.join(names)}. Everything else must be describable as simple SVG/vector shapes."
             if library == "remotion" and names else "")
    limits = (f"WORD LIMITS (strict: a short plan is quicker to animate and cannot be cut off): title <= 8 words; lesson <= 18 words; "
              f"at most 5 facts of <= 14 words; per beat: what_happens <= 20 words, at most 3 visuals of <= 10 words each, "
              f"motion <= 20 words, caption <= 12 words, takeaway <= 10 words. The WHOLE plan must stay under {60 + 55 * n} words.")
    return (f"ROLE: SCRIPTWRITER for a lively educational cartoon. You turn a SHORT topic into a detailed step-by-step animation plan.\n\n"
            f"TOPIC: {topic}\nAUDIENCE: {audience}\nLENGTH: {duration_s:g} seconds ({int(duration_s * 30)} frames at 30 fps)\nCAPTION LANGUAGE: {language}{avail}\n\n"
            f"Think like a teacher AND an animator:\n"
            f"1. List the real inputs, the process, and the outputs of the topic (for a process: what goes in, where, what changes, what comes out).\n"
            f"2. Tell it as an ordered CAUSE -> EFFECT chain: one visible event per beat, each beat leading to the next. Show, do not tell: "
            f"things travel (rays, water, bubbles, arrows), meet, change, and result in something visible.\n"
            f"3. Use exactly {n} beats covering 0-100 % of the video with no gaps (start_pct/end_pct are percentages of the length). "
            f"Give more time to the key moment. Open with a hook, close with the result and a recap of the lesson.\n"
            f"4. Where the topic has an equation, formula, label or number, make it POP UP at the moment the matching event happens "
            f"(put the exact text in on_screen_text, max 40 characters; use unicode subscripts like CO₂, H₂O).\n"
            f"5. Be scientifically/mathematically CORRECT. Double-check inputs vs outputs, directions of flow, units and orders of magnitude.\n"
            f"6. Visuals must be concrete and drawable (name shapes, colours, positions, sizes, counts: e.g. '12 yellow rays from the sun at top-right').\n"
            f"7. {limits}\n\n"
            f"Return ONLY valid JSON, no commentary, in exactly this shape:\n{_PLAN_SHAPE}")


def build_verify_prompt(plan_json: str, topic: str, *, audience: str) -> str:
    return (f"ROLE: FACT-CHECKER and animation director. Review this animation plan for the topic '{topic}' (audience: {audience}).\n\n"
            f"PLAN:\n{plan_json}\n\n"
            "Check, and FIX in place:\n"
            "- Scientific / mathematical accuracy of every fact, caption, equation and on_screen_text (inputs vs outputs, directions, formulas, units).\n"
            "- Causal order: each beat must follow logically from the previous one; nothing appears before its cause.\n"
            "- Coverage: the beats cover 0-100 % with no gaps or overlaps; the key moment gets enough time; a hook and a recap exist.\n"
            "- Drawability: every visual is concrete (shapes, colours, counts, positions); vague ones ('nice background') are made concrete.\n"
            "- Student-friendliness: captions short and simple; no jargon without a visual.\n"
            "- Keep the plan SHORT: never make any field longer than it is (title <= 8 words, what_happens/motion <= 20, caption <= 12, at most 3 visuals of <= 10 words); shorten wordy ones.\n"
            "Return ONLY valid JSON in the SAME shape as the plan, plus one extra key \"corrections\": a list of short strings, one per thing you changed "
            "(empty list if the plan was already correct).")


def plan_animation(llm: FreeLLM, topic: str, library: str = "manim", *, audience: str = "school students (grades 8-12)",
                   duration_s: float = 15, language: str = "English", components: Optional[list | str] = None,
                   model: Optional[str] = None, verify: bool = True,
                   on_stage: Optional[Callable[..., None]] = None, **kw) -> Plan:
    """SCRIPTWRITER -> (optional) FACT-CHECKER. The checker is a different model when one is available.
    Never raises because of parsing: if the model will not return JSON you get Plan.raw (free text) instead of beats."""
    def stage(name: str, state: str, **info) -> None:        # live progress for a UI: ("scriptwriter"|"factchecker", "start"|"end"|"skip")
        if on_stage:
            try:
                on_stage(name, state, **info)
            except Exception:
                pass

    prompt = build_plan_prompt(topic, library, audience=audience, duration_s=duration_s, language=language, components=components)
    stage("scriptwriter", "start")
    res = llm.chat(prompt, task="planning", model=model, fallback=bool(model), max_tokens=kw.pop("max_tokens", 3500), **kw)
    models = [f"{res.gateway}/{res.model_id}"]
    data = _parse_json(res.text)
    if data is None:                                               # one polite retry for valid JSON
        msgs = [{"role": "user", "content": prompt}, {"role": "assistant", "content": res.text},
                {"role": "user", "content": "That was not valid JSON. Return ONLY the JSON object, nothing else."}]
        try:
            res = llm.chat(msgs, task="planning", model=model, fallback=bool(model), max_tokens=6000)
            models.append(f"{res.gateway}/{res.model_id}")
            data = _parse_json(res.text)
        except AllModelsFailed:
            pass
    if data is None or not isinstance(data.get("beats"), list) or not data["beats"]:
        stage("scriptwriter", "end", ok=False, raw=res.text)
        stage("factchecker", "skip")
        return Plan(topic=topic, raw=res.text, models=models)
    plan = Plan(topic=topic, beats=[b for b in data["beats"] if isinstance(b, dict)], title=str(data.get("title", "")),
                lesson=str(data.get("lesson", "")), facts=[str(f) for f in data.get("facts", [])], models=models)
    trim_plan(plan)
    stage("scriptwriter", "end", ok=True, plan=plan)
    if not verify:
        stage("factchecker", "skip")
    if verify:
        vprompt = build_verify_prompt(plan.to_json(), topic, audience=audience)
        stage("factchecker", "start")
        try:
            # a second opinion from a FAST model (task "factcheck"); falls back to the planning models if none is usable
            vkw = dict(max_tokens=3500, min_size_b=20)
            try:
                vres = llm.chat(vprompt, task="factcheck", exclude=[models[0]], **vkw)
            except AllModelsFailed:
                try:
                    vres = llm.chat(vprompt, task="factcheck", **vkw)                                    # same model reviews itself
                except AllModelsFailed:
                    vres = llm.chat(vprompt, task="planning", max_tokens=3500)
            fixed = _parse_json(vres.text)
            plan.models.append(f"{vres.gateway}/{vres.model_id}")
            if fixed and isinstance(fixed.get("beats"), list) and fixed["beats"]:
                plan.beats = [b for b in fixed["beats"] if isinstance(b, dict)]
                plan.title = str(fixed.get("title", plan.title))
                plan.lesson = str(fixed.get("lesson", plan.lesson))
                plan.facts = [str(f) for f in fixed.get("facts", plan.facts)]
                plan.corrections = [str(c) for c in fixed.get("corrections", [])]
                trim_plan(plan)
        except Exception as e:                                      # the check is a bonus: keep the first plan
            llm._log(f"plan verification skipped: {e}")
            stage("factchecker", "end", ok=False, error=str(e))
        else:
            stage("factchecker", "end", ok=True, plan=plan)
    return plan


def _compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.translate(_SUB).lower())


def missing_texts(plan: Plan, code: str) -> list:
    """The planned on-screen texts (equations, labels) that do NOT appear in the code (same matching as coverage_check)."""
    flat = _compact(re.sub(r"<[^>]+>|\{[^{}]*\}", "", code.translate(_SUB)) + " " + code)
    return [t for t in plan.on_screen_texts if _compact(t) and _compact(t) not in flat]


def coverage_check(plan: Plan) -> Callable[[str], tuple[bool, str]]:
    """Checker: every planned on_screen_text (equation, label ...) must appear in the code (case, spaces, arrows and
    subscript styling are ignored: <tspan> markup is stripped first). Catches 'the model quietly dropped step 5'."""
    wanted = plan.on_screen_texts

    def check(code: str) -> tuple[bool, str]:
        flat = _compact(re.sub(r"<[^>]+>|\{[^{}]*\}", "", code.translate(_SUB)) + " " + code)
        missing = [t for t in wanted if _compact(t) and _compact(t) not in flat]
        if not missing:
            return True, ""
        return False, ("The plan says these texts must appear on screen, but they are missing from the code. Add each one "
                       "(exact wording), animated in at the right beat:\n- " + "\n- ".join(missing))
    return check


def make_storyboard(llm: FreeLLM, topic: str, *, audience: str = "school students (grades 8-12)",
                    duration_s: float = 90, language: str = "English", model: Optional[str] = None,
                    library: str = "manim", **kw) -> str:
    """Scene-by-scene plan, written by the best reasoning model available today."""
    res = llm.chat(build_storyboard_prompt(topic, audience=audience, duration_s=duration_s, language=language, library=library),
                   task="reasoning", model=model, fallback=bool(model), max_tokens=kw.pop("max_tokens", 3500), **kw)
    return res.text


def make_animation(llm: FreeLLM, topic: str, library: str = "manim", *, audience: str = "school students (grades 8-12)",
                   duration_s: float = 90, language: str = "English", extra: str = "", two_step: bool = True,
                   components: Optional[list | str] = None, remotion_project: Optional[str] = None,
                   plan: Optional[Plan] = None, storyboard: Optional[str] = None, verify_plan: bool = True,
                   check_coverage: bool = True,
                   render: Optional[str] = None, check: Optional[Callable] = None, max_rounds: int = 4,
                   model: Optional[str] = None, out_dir: Optional[str] = None, max_tokens: int = 16000,
                   **kw) -> BuildResult:
    """Plan -> fact-check -> code -> check -> auto-repair. Returns BuildResult (.code, .ok, .history, .feedback, .plan).
    A short topic is first expanded into detailed beats by plan_animation() (scriptwriter + fact-checker). Pass plan= (from
    plan_animation, possibly edited) or storyboard= (your own text) to skip that step; two_step=False skips planning entirely.
    model="kimi" pins a model for the code step (falls back to the router); default order comes from DEFAULT_TASK_ORDER['animation'].
    render="manim -ql {file}" actually renders each draft and feeds real errors back to the model.
    remotion_project="/path/to/your/remotion/project": for Remotion, type-checks and renders still frames of each draft inside that project."""
    board, plan_obj = None, plan
    if storyboard:
        board = storyboard
    elif plan_obj is None and two_step:
        try:
            plan_obj = plan_animation(llm, topic, library, audience=audience, duration_s=duration_s, language=language,
                                      components=components, verify=verify_plan)
        except Exception as e:                       # planning is a bonus: carry on without it
            llm._log(f"planning failed: {e}")
    if plan_obj is not None:
        board = plan_obj.to_text(duration_s)
    prompt = build_animation_prompt(topic, library, audience=audience, duration_s=duration_s, language=language,
                                    storyboard=board, extra=extra, components=components)
    lang = LANG[library]
    extra = remotion_check(remotion_project, seconds=duration_s) if (remotion_project and library == "remotion") else None
    base = check or combined_check(library, duration_s=duration_s, render=render, extra=extra)
    if plan_obj is not None and check_coverage and plan_obj.on_screen_texts:
        cover = coverage_check(plan_obj)

        def checker(code: str):
            out = base(code)                                    # run the (possibly slow) base check ONCE
            if isinstance(out, tuple):
                ok_, fb = bool(out[0]), str(out[1] or "")
            elif isinstance(out, str):
                ok_, fb = (not out.strip()), out
            else:
                ok_, fb = (out is None or bool(out)), ""
            return cover(code) if ok_ else (False, fb)
    else:
        checker = base
    result = llm.build(prompt, checker, system=system_prompt(library), task="animation", model=model, lang=lang,
                       max_rounds=max_rounds, max_tokens=max_tokens, **kw)
    result.plan = plan_obj
    if out_dir:
        d = Path(out_dir)
        d.mkdir(parents=True, exist_ok=True)
        ext = EXT[lang]
        if plan_obj is not None and plan_obj.beats:
            (d / "plan.json").write_text(plan_obj.to_json(), "utf-8")
        (d / f"scene.{ext}").write_text(result.code, "utf-8")
        if board:
            (d / "storyboard.md").write_text(board, "utf-8")
        (d / "build_log.txt").write_text("\n".join(
            f"round {h['round']} {h['model']} {'OK' if h['ok'] else 'PROBLEMS'}\n{h['feedback']}\n" for h in result.history), "utf-8")
    return result


if __name__ == "__main__":      # python animation_kit.py "How a transistor works" manim    |   python animation_kit.py plan "photosynthesis" remotion 30
    if len(sys.argv) > 2 and sys.argv[1] == "plan":              # just the planner: print the fact-checked steps
        _lib = sys.argv[3] if len(sys.argv) > 3 else "remotion"
        _sec = float(sys.argv[4]) if len(sys.argv) > 4 else 15
        _p = plan_animation(FreeLLM(verbose=True), sys.argv[2], _lib, duration_s=_sec, components="all" if _lib == "remotion" else None)
        print(_p.to_text(_sec))
        print("\nFact-checker corrections:", _p.corrections or "none", "| models:", _p.models)
        sys.exit(0)
    topic = sys.argv[1] if len(sys.argv) > 1 else "Pythagoras theorem"
    lib = sys.argv[2] if len(sys.argv) > 2 else "manim"
    r = make_animation(FreeLLM(verbose=True), topic, lib, out_dir="animation_out", render=os.getenv("ANIM_RENDER"))
    print("OK" if r.ok else "NOT FULLY CLEAN", "after", r.rounds, "round(s); files in animation_out/")
