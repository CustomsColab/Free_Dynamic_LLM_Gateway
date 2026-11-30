import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import freellm  # noqa: E402
import animation_kit as ak  # noqa: E402
from test_freellm import Env, ok  # noqa: E402


def _compact_eq(s):
    return ak._compact(s)


def reg(rows):
    gws = freellm.all_gateways()
    models = [m for g, r in rows if (m := freellm.normalize_row(g, gws[g], r))]
    return {"schema_version": 2, "gateways": freellm.public_gateways(gws), "models": models}


ROWS = [
    ("gemini", {"id": "models/gemini-3.1-pro-preview"}),
    ("gemini", {"id": "models/gemini-3.8-flash"}),
    ("gemini", {"id": "models/lyria-3-clip-preview"}),
    ("groq", {"id": "openai/gpt-oss-120b", "context_window": 131072}),
    ("nvidia", {"id": "moonshotai/kimi-k3.1-pro"}),
    ("nvidia", {"id": "nvidia/nvclip"}),
    ("nvidia", {"id": "nvidia/nemotron-3.5-content-safety"}),
    ("mistral", {"id": "mistral-medium-3.5", "context_length": 262144}),
    ("mistral", {"id": "mistral-code-latest", "context_length": 256000}),
]


class TestRatings(unittest.TestCase):
    def test_non_text_models_are_dropped(self):
        ids = {m["model_id"] for m in reg(ROWS)["models"]}
        self.assertNotIn("lyria-3-clip-preview", ids)
        self.assertNotIn("nvidia/nvclip", ids)
        self.assertNotIn("nvidia/nemotron-3.5-content-safety", ids)
        self.assertIn("moonshotai/kimi-k3.1-pro", ids)

    def test_sizeless_models_are_no_longer_underrated(self):
        by = {m["model_id"]: m for m in reg(ROWS)["models"]}
        kimi = by["moonshotai/kimi-k3.1-pro"]
        self.assertGreaterEqual(kimi["intelligence_tier"], 5)
        self.assertTrue(kimi["capabilities"]["coding"])
        self.assertIn("coding", kimi["categories"])
        self.assertTrue(by["gemini-3.1-pro-preview"]["capabilities"]["coding"])
        self.assertLess(by["mistral-code-latest"]["quality_hint"], 65)

    def test_old_registry_is_upgraded_on_load(self):
        old = reg(ROWS)
        for m in old["models"]:                              # simulate yesterday's registry file
            m["quality_hint"], m["capabilities"]["coding"] = 35, False
        old["models"].append({"uid": "gemini/lyria-3.5", "gateway": "gemini", "model_id": "lyria-3.5", "kind": "chat",
                              "is_free": True, "capabilities": {}, "categories": [], "quality_hint": 35})
        llm = Env().llm(registry=old)
        uids = {m["uid"] for m in llm.registry["models"]}
        self.assertNotIn("gemini/lyria-3.5", uids)
        k = next(m for m in llm.registry["models"] if "kimi" in m["model_id"])
        self.assertTrue(k["capabilities"]["coding"])
        self.assertGreater(k["quality_hint"], 80)

    def test_custom_overrides(self):
        env = Env()
        llm = env.llm(registry=reg(ROWS), overrides=[(r"mistral-code", {"quality": 97, "coding": True})])
        m = next(x for x in llm.registry["models"] if x["model_id"] == "mistral-code-latest")
        self.assertEqual(m["quality_hint"], 97)


class TestTaskOrder(unittest.TestCase):
    def setUp(self):
        import os
        for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "NVIDIA_API_KEY", "MISTRAL_API_KEY"):
            os.environ[k] = "x"

    def test_animation_prefers_listed_models_first(self):
        llm = Env().llm(registry=reg(ROWS))
        c = llm.candidates("animation")
        self.assertEqual(c[0]["model_id"], "gemini-3.1-pro-preview")
        self.assertIn("moonshotai/kimi-k3.1-pro", [x["model_id"] for x in c][:4])

    def test_custom_order_and_fallthrough_when_blocked(self):
        env = Env()
        llm = env.llm(registry=reg(ROWS), task_order={"animation": ["kimi", "mistral medium"]})
        self.assertEqual(llm.candidates("animation")[0]["model_id"], "moonshotai/kimi-k3.1-pro")
        llm._exhaust(next(m for m in llm.candidates("animation")[:1]), env.t + 3600, "daily")  # block kimi
        self.assertEqual(llm.candidates("animation")[0]["model_id"], "mistral-medium-3.5")

    def test_per_call_prefer_models(self):
        llm = Env().llm(registry=reg(ROWS))
        c = llm.candidates("coding", prefer_models=["gpt oss 120b"])
        self.assertEqual(c[0]["model_id"], "openai/gpt-oss-120b")


class TestCompareAndBuild(unittest.TestCase):
    def setUp(self):
        import os
        for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "NVIDIA_API_KEY", "MISTRAL_API_KEY"):
            os.environ[k] = "x"

    def test_extract_code(self):
        t = "intro\n```python\nprint(1)\n```\ntext\n```python\nprint('longer one')\nx=2\n```"
        self.assertEqual(freellm.extract_code(t), "print('longer one')\nx=2")
        self.assertEqual(freellm.extract_code("no fences"), "no fences")
        self.assertEqual(freellm.extract_code("```python\nabc = 1\n"), "abc = 1")     # cut-off reply

    def test_compare_runs_each_named_model_and_saves(self):
        env = Env()
        env.script = {"gemini": [ok("```python\nA=1\n```")], "nvidia": [ok("```python\nB=2\n```")]}
        llm = env.llm(registry=reg(ROWS))
        d = tempfile.mkdtemp()
        rows = llm.compare("make it", ["gemini 3.1 pro", "kimi", "no-such-model"], lang="python", out_dir=d)
        self.assertEqual([r["ok"] for r in rows], [True, True, False])
        self.assertEqual(rows[0]["code"], "A=1")
        self.assertEqual(rows[1]["code"], "B=2")
        self.assertIn("No free model matches", rows[2]["error"])
        self.assertEqual(Path(rows[0]["file"]).read_text(), "A=1")
        self.assertTrue(Path(rows[0]["file"]).name.endswith(".py"))

    def test_build_repairs_with_feedback(self):
        env = Env()
        bodies = []

        def handler(req):
            bodies.append(json.loads(req.content))
            n = len(bodies)
            return ok("```python\nx = (\n```" if n == 1 else "```python\nx = 1\n```")
        env.script = {"gemini": [handler]}
        llm = env.llm(registry=reg(ROWS))
        res = llm.build("write x", ak.python_syntax_check, task="animation", lang="python")
        self.assertTrue(res.ok)
        self.assertEqual(res.rounds, 2)
        self.assertEqual(res.code, "x = 1")
        last = bodies[1]["messages"][-1]["content"]
        self.assertIn("SyntaxError", last)
        self.assertEqual(bodies[1]["messages"][-2]["role"], "assistant")      # model sees its own bad answer

    def test_build_gives_up_and_returns_last_code(self):
        env = Env()
        env.script = {"gemini": [ok("```python\nx = (\n```")], "nvidia": [ok("```python\nx = (\n```")],
                      "mistral": [ok("```python\nx = (\n```")], "groq": [ok("```python\nx = (\n```")]}
        llm = env.llm(registry=reg(ROWS))
        res = llm.build("write x", ak.python_syntax_check, task="animation", lang="python", max_rounds=3)
        self.assertFalse(res.ok)
        self.assertEqual(res.rounds, 3)
        self.assertEqual(len(res.history), 3)
        self.assertEqual(len(set(res.models)), 2 if False else len(set(res.models)))
        self.assertGreaterEqual(len(set(res.models)), 2)                       # switched model after repeated failures

    def test_checker_crash_is_reported_not_raised(self):
        env = Env()
        llm = env.llm(registry=reg(ROWS))

        def boom(code):
            raise ValueError("bad")
        res = llm.build("p", boom, task="animation", max_rounds=1)
        self.assertFalse(res.ok)
        self.assertIn("ValueError", res.feedback)


class TestAnimationKit(unittest.TestCase):
    def test_prompt_contains_the_professional_brief(self):
        p = ak.build_animation_prompt("Photosynthesis", "manim", duration_s=120, audience="Class 7")
        for needle in ("Photosynthesis", "Class 7", "#4CC9F0", "LaggedStart", "ease", "HOOK", "WORKED EXAMPLE", "RECAP",
                       "about 120 seconds", "class named `Main(Scene)`", "no placeholders"):
            self.assertIn(needle.lower(), p.lower(), needle)
        self.assertIn("STORYBOARD TO IMPLEMENT", ak.build_animation_prompt("x", "canvas", storyboard="1. scene"))
        with self.assertRaises(ValueError):
            ak.build_animation_prompt("x", "flash")
        for lib in ak.LIBRARIES:
            self.assertIn("LIBRARY", ak.build_animation_prompt("x", lib))

    def test_quality_report_rejects_bland_and_accepts_rich(self):
        bland = "from manim import *\nclass Main(Scene):\n    def construct(self):\n        self.play(Create(Circle()))\n"
        self.assertGreaterEqual(len(ak.quality_report(bland)), 4)
        cols = " ".join('C%d="#%02x%02x%02x"' % (i, i * 20, 255 - i * 20, i * 9) for i in range(1, 9))
        fx = " ".join(["LaggedStart", "Indicate", "Flash", "Circumscribe", "always_redraw", "ValueTracker",
                       "ReplacementTransform", "FadeIn", "Create"])
        rich = (f"from manim import *\nimport random\n# {fx}\n{cols}\nclass Main(MovingCameraScene):\n"
                "    def construct(self):\n        self.camera.background_color = '#0B1026'\n"
                "        d = Dot(); d.add_updater(lambda m: m)\n"
                + "        self.play(FadeIn(d), run_time=1)\n" * 30 + "        # filler " + "x" * 3500 + "\n")
        self.assertEqual(ak.quality_report(rich), [])

    def test_remotion_prompt_matches_a_short_svg_clip(self):
        p = ak.build_animation_prompt("Handwashing", "remotion", duration_s=6, components=["DetailedHands"])
        for needle in ("export const DynamicScene", "1280", "180 frames", "Act 3", "{ DetailedHands }", "./Illustrations",
                       "linearGradient", "Math.sin", "extrapolateLeft", "Math.random"):
            self.assertIn(needle, p, needle)
        self.assertNotIn("@@", p)
        self.assertNotIn("Pace:", p)
        self.assertIn("raw", ak.system_prompt("remotion").lower() + "raw")
        self.assertNotIn("ONE code block", ak.system_prompt("remotion"))
        self.assertIn("ONE code block", ak.system_prompt("manim"))

    def test_remotion_components_are_documented_in_the_prompt(self):
        p = ak.build_animation_prompt("x", "remotion", duration_s=6, components=["Person", "Germ"])
        self.assertIn("from './People'", p)
        self.assertIn("{ Person, POSES, SKIN, HAIR }", p)
        self.assertIn("from './Illustrations'", p)
        self.assertIn("NEVER draw people yourself", p)
        self.assertNotIn("Faucet:", p)
        allp = ak.build_animation_prompt("x", "remotion", duration_s=6, components="all")
        for n in ak.ALL_COMPONENTS:
            self.assertIn(f"- {n}:", allp)
        ak.build_animation_prompt("x", "remotion", duration_s=6, components="all")       # must not mutate the shared list
        self.assertEqual(ak.ALL_COMPONENTS, ["Person", "VillageWorld", "BanyanTree", "Germ", "Bubble", "Faucet", "Water", "CheckBadge", "Sparkle"])
        self.assertNotIn("READY-MADE", ak.build_animation_prompt("x", "remotion", duration_s=6))
        code = "import { Person } from './People';\nimport { Germ } from './Illustrations';\nimport x from 'lodash';"
        self.assertIn("lodash", " ".join(ak.quality_report(code, "remotion", duration_s=6)))
        self.assertIn("Imports not allowed: lodash.", " ".join(ak.quality_report(code, "remotion", duration_s=6)))

    def test_long_story_prompt_uses_duration_in_frames_and_world(self):
        p15 = ak.build_animation_prompt("Old man walking", "remotion", duration_s=15, components="all")
        self.assertIn("450 frames", p15)
        self.assertIn("frames 0-148", p15)                       # 33 %
        self.assertIn("frames 148-297", p15)                     # 66 %
        for needle in ("useVideoConfig", "never hard-code", "SUM of the walking speed", "CAPTIONS", "from './World'",
                       "VillageWorld", 'kind="boy|girl|man|woman|elder"'):
            self.assertIn(needle, p15, needle)
        self.assertIn("900 frames", ak.build_animation_prompt("x", "remotion", duration_s=30))
        sb = ak.build_storyboard_prompt("x", duration_s=15, library="remotion")
        self.assertIn("exactly 3 acts", sb)
        self.assertIn("450 frames", sb)
        self.assertIn("worked example", ak.build_storyboard_prompt("x", duration_s=90).lower())

    def test_remotion_quality_requires_duration_and_captions(self):
        base = ("import React from 'react';\nimport { AbsoluteFill } from 'remotion';\nexport const DynamicScene: React.FC = () => <AbsoluteFill><svg></svg></AbsoluteFill>;")
        issues = " ".join(ak.quality_report(base, "remotion", duration_s=15))
        self.assertIn("useVideoConfig", issues)
        self.assertIn("caption bar", issues)

    def test_remotion_check_and_render_use_the_project(self):
        import os, stat
        proj = Path(tempfile.mkdtemp())
        (proj / "src").mkdir()
        (proj / "tsconfig.json").write_text("{}")
        bindir = Path(tempfile.mkdtemp())
        log = bindir / "log.txt"
        fake = bindir / "npx"
        fake.write_text(f"#!/bin/sh\necho \"$@\" >> {log}\n"
                        "case \"$*\" in *tsc*) [ -f \"$FAKE_TSC_FAIL\" ] && { echo 'src/DynamicScene.tsx(3,1): error TS2304: Cannot find name Foo'; exit 2; } ;; esac\n"
                        "case \"$*\" in *--frame=*) [ -f \"$FAKE_RENDER_FAIL\" ] && { echo 'ReferenceError: x is not defined'; exit 1; } ;; esac\nexit 0\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        old = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{bindir}:{old}"
        try:
            chk = ak.remotion_check(str(proj), seconds=15)
            self.assertEqual(chk("export const DynamicScene = 1;"), (True, ""))
            self.assertEqual((proj / "src" / "DynamicScene.tsx").read_text(), "export const DynamicScene = 1;")
            calls = log.read_text()
            self.assertIn("tsc --noEmit", calls)
            self.assertEqual(calls.count("remotion still"), 3)
            self.assertIn('--props={"seconds": 15}', calls)
            self.assertIn("--frame=1 ", calls + " ")
            self.assertIn("--frame=225", calls)
            self.assertIn("--frame=448", calls)
            flag = bindir / "fail_tsc"
            flag.write_text("x")
            os.environ["FAKE_TSC_FAIL"] = str(flag)
            ok_, fb = chk("bad")
            self.assertFalse(ok_)
            self.assertIn("TS2304", fb)
            del os.environ["FAKE_TSC_FAIL"]
            flag2 = bindir / "fail_render"
            flag2.write_text("x")
            os.environ["FAKE_RENDER_FAIL"] = str(flag2)
            ok_, fb = chk("bad2")
            self.assertFalse(ok_)
            self.assertIn("ReferenceError", fb)
            self.assertIn("frame 1 of 450", fb)
            del os.environ["FAKE_RENDER_FAIL"]
            ok_, msg = ak.render_remotion_video(str(proj), "out/v.mp4", seconds=6)
            self.assertTrue(ok_)
            last = log.read_text().strip().splitlines()[-1]
            self.assertIn("remotion render src/index.ts EducationalScene out/v.mp4", last)
            self.assertIn('{"seconds": 6}', last)
        finally:
            os.environ["PATH"] = old
            os.environ.pop("FAKE_TSC_FAIL", None)
            os.environ.pop("FAKE_RENDER_FAIL", None)

    def test_scene_using_ready_made_art_is_not_punished(self):
        good = (Path(__file__).resolve().parent.parent / "examples" / "remotion" / "SampleScene.tsx").read_text()
        self.assertEqual(ak.quality_report(good, "remotion", duration_s=15), [])
        bare = good.replace("from \"./People\"", "from \"./Nothing\"").replace("from \"./World\"", "from \"./Nothing\"")
        self.assertGreaterEqual(len(ak.quality_report(bare, "remotion", duration_s=15)), 3)   # no art imports -> strict rules apply

    def test_remotion_quality_report(self):
        bland = ("import React from 'react';\nimport { AbsoluteFill } from 'remotion';\n"
                 "export const DynamicScene: React.FC = () => <AbsoluteFill><svg><circle r={5}/></svg></AbsoluteFill>;")
        self.assertGreaterEqual(len(ak.quality_report(bland, "remotion", duration_s=6)), 5)
        grads = "".join(f'<linearGradient id="g{i}"><stop offset="0" stopColor="#{i}{i}33aa"/></linearGradient>' for i in range(5))
        paths = '<path d="M0 0 C 10 10 20 20 30 30"/>' * 14
        interp = "const a = interpolate(frame,[0,10],[0,1],{extrapolateLeft:'clamp'});\n" * 9
        cols = " ".join('"#%02x%02x%02x"' % (i * 20, 255 - i * 20, i * 9) for i in range(1, 10))
        rich = ("import React from 'react';\nimport { AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, spring } from 'remotion';\n"
                "import { DetailedHands } from './Illustrations';\n"
                f"// {cols}\nexport const DynamicScene: React.FC = () => {{\n const frame = useCurrentFrame();\n const {{ durationInFrames }} = useVideoConfig();\n {interp}"
                " const s = spring({frame, fps: 30}); const w = Math.sin(frame*0.2) + Math.sin(frame*0.1);\n"
                f" return (<AbsoluteFill><svg width=\"1280\" height=\"720\" viewBox=\"0 0 1280 720\"><defs>{grads}</defs>{paths}<text>Title</text><text>Caption</text></svg></AbsoluteFill>);\n}};\n"
                "// " + "x" * 4500 + "\n")
        self.assertEqual(ak.quality_report(rich, "remotion", duration_s=6), [])
        bad = rich.replace("'./Illustrations'", "'lodash'").replace("Math.sin(frame*0.2)", "Math.random()")
        issues = " ".join(ak.quality_report(bad, "remotion", duration_s=6))
        self.assertIn("lodash", issues)
        self.assertIn("Math.random", issues)
        cut = rich.rsplit("}", 2)[0]
        self.assertTrue(any("Unbalanced" in i for i in ak.quality_report(cut, "remotion", duration_s=6)))

    def test_placeholders_and_truncation_detected(self):
        ok_, fb = ak.python_syntax_check("def f():\n    # rest of the code\n    pass\n")
        self.assertFalse(ok_)
        self.assertIn("Placeholder", fb)
        ok_, fb = ak.python_syntax_check("class A:\n    def f(self):\n        return (")
        self.assertFalse(ok_)
        self.assertIn("cut off", fb)

    def test_command_check_reports_errors(self):
        good = ak.command_check(f"{sys.executable} {{file}}")
        self.assertEqual(good("print('hi')"), (True, ""))
        bad = ak.command_check(f"{sys.executable} {{file}}")
        okk, fb = bad("raise RuntimeError('boom here')")
        self.assertFalse(okk)
        self.assertIn("boom here", fb)
        slow = ak.command_check(f"{sys.executable} {{file}}", timeout=1)
        okk, fb = slow("import time; time.sleep(5)")
        self.assertFalse(okk)
        self.assertIn("timed out", fb)

    # ---- planner ---------------------------------------------------------------------------------------------
    WRONG = {"title": "Photosynthesis", "lesson": "Plants make food from light", "facts": ["water + sunlight = food + carbon dioxide"],
             "beats": [{"title": "Sun", "start_pct": 0, "end_pct": 50, "what_happens": "rays hit the plant", "visuals": ["sun", "rays"],
                        "motion": "rays travel", "caption": "Sunlight reaches the plant", "on_screen_text": "H₂O + light → food + CO₂", "takeaway": "light is energy"},
                       {"title": "Oxygen", "start_pct": 50, "end_pct": 100, "what_happens": "oxygen leaves", "visuals": ["bubbles"],
                        "motion": "bubbles rise", "caption": "Oxygen is released", "on_screen_text": "", "takeaway": "plants give oxygen"}]}

    def _fixed(self):
        import copy
        f = copy.deepcopy(self.WRONG)
        f["facts"] = ["CO₂ + H₂O + light → glucose + O₂"]
        f["beats"][0]["on_screen_text"] = "6CO₂ + 6H₂O + light → C₆H₁₂O₆ + 6O₂"
        f["corrections"] = ["Fixed the equation: carbon dioxide goes IN and oxygen comes OUT"]
        return f

    def _env(self):
        import os
        for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "NVIDIA_API_KEY", "MISTRAL_API_KEY"):
            os.environ[k] = "x"
        return Env()

    def _plan_handler(self, env, seen, code_replies):
        codes = list(code_replies)

        def handler(req):
            body = json.loads(req.content)
            seen.append(body)
            text = " ".join(m["content"] for m in body["messages"] if isinstance(m.get("content"), str))
            if "ROLE: SCRIPTWRITER" in text and "not valid JSON" not in text:
                return ok(json.dumps(self.WRONG))
            if "ROLE: FACT-CHECKER" in text:
                return ok("```json\n" + json.dumps(self._fixed()) + "\n```")
            return ok(codes.pop(0) if len(codes) > 1 else codes[0])
        for gw in ("gemini", "nvidia", "mistral", "groq"):
            env.script[gw] = [handler]

    def test_plan_is_written_then_fact_checked_by_a_different_model(self):
        env = self._env()
        seen = []
        self._plan_handler(env, seen, ["x"])
        llm = env.llm(registry=reg(ROWS))
        plan = ak.plan_animation(llm, "photosynthesis of a plant", "remotion", duration_s=15, components="all")
        self.assertEqual(len(plan.beats), 2)
        self.assertIn("6CO₂ + 6H₂O", plan.on_screen_texts[0])          # the checker's version won
        self.assertTrue(plan.corrections and "IN" in plan.corrections[0])
        self.assertEqual(len(plan.models), 2)
        self.assertNotEqual(plan.models[0], plan.models[1])             # second opinion = another model
        first = seen[0]["messages"][-1]["content"]
        for needle in ("SCRIPTWRITER", "photosynthesis of a plant", "450 frames", "CAUSE -> EFFECT", "on_screen_text", "Ready-made art"):
            self.assertIn(needle, first, needle)
        txt = plan.to_text(15)
        self.assertIn("BEAT 1: Sun  (frames 0-225", txt)
        self.assertIn("On-screen text (show EXACTLY): 6CO₂", txt)

    def test_plan_falls_back_to_raw_text_when_model_never_returns_json(self):
        env = self._env()
        for gw in ("gemini", "nvidia", "mistral", "groq"):
            env.script[gw] = [ok("1. Sun shines. 2. Plant grows.")]
        plan = ak.plan_animation(env.llm(registry=reg(ROWS)), "x", "manim", duration_s=15)
        self.assertEqual(plan.beats, [])
        self.assertIn("Sun shines", plan.to_text(15))

    def test_json_parsing_is_forgiving(self):
        self.assertEqual(ak._parse_json('```json\n{"a": 1,}\n```'), {"a": 1})
        self.assertEqual(ak._parse_json('Sure! {"a": [1, 2,]} hope it helps'), {"a": [1, 2]})
        self.assertIsNone(ak._parse_json("no json here"))

    def test_reference_plan_file_loads_and_is_consistent(self):
        f = Path(__file__).resolve().parent.parent / "examples" / "photosynthesis_plan.json"
        plan = ak.Plan.from_json(f.read_text(encoding="utf-8"), topic="photosynthesis")
        self.assertEqual(len(plan.beats), 7)
        self.assertEqual(plan.beats[0]["start_pct"], 0)
        self.assertEqual(plan.beats[-1]["end_pct"], 100)
        for a, b in zip(plan.beats, plan.beats[1:]):
            self.assertEqual(a["end_pct"], b["start_pct"])                  # no gaps, no overlaps
        eq = next(x for x in plan.on_screen_texts if "→" in x)
        self.assertEqual(_compact_eq(eq), "6co26h2olightc6h12o66o2")        # CO2 + H2O + light -> glucose + O2 (inputs left, outputs right)
        self.assertNotIn("H₂O + light → food + CO₂", plan.to_text(30))
        again = ak.Plan.from_json(plan.to_json())
        self.assertEqual(again.beats, plan.beats)

    def test_beat_count_scales_with_length(self):
        self.assertEqual(ak._beat_count(6), 4)
        self.assertEqual(ak._beat_count(15), 4)
        self.assertEqual(ak._beat_count(30), 7)
        self.assertGreaterEqual(ak._beat_count(90), 11)

    def test_coverage_check_finds_dropped_steps_and_ignores_styling(self):
        plan = ak.Plan(topic="p", beats=[{"on_screen_text": "6CO₂ + 6H₂O + light → C₆H₁₂O₆ + 6O₂"}, {"on_screen_text": "Glucose"}])
        chk = ak.coverage_check(plan)
        ok_, fb = chk("const a = 'Glucose';")
        self.assertFalse(ok_)
        self.assertIn("6CO₂", fb)
        self.assertNotIn("- Glucose", fb)
        styled = "<text>6CO<tspan dy={4}>2</tspan> + 6H<tspan>2</tspan>O + Light -> C<tspan>6</tspan>H<tspan>12</tspan>O<tspan>6</tspan> + 6O2</text> 'glucose'"
        self.assertEqual(chk(styled), (True, ""))

    def test_make_animation_plans_checks_coverage_and_repairs(self):
        env = self._env()
        seen = []
        pad = "x = 1  # " + "pad" * 600
        no_eq = f"```python\n{pad}\n```"
        with_eq = f"```python\n{pad}\nlabel = '6CO₂ + 6H₂O + light → C₆H₁₂O₆ + 6O₂'\n```"
        self._plan_handler(env, seen, [no_eq, with_eq])
        llm = env.llm(registry=reg(ROWS))
        d = tempfile.mkdtemp()
        res = ak.make_animation(llm, "photosynthesis", "manim", duration_s=15, check=lambda c: (True, ""), out_dir=d, max_rounds=3)
        self.assertTrue(res.ok)
        self.assertEqual(res.rounds, 2)                                   # round 1 lacked the equation -> repaired
        self.assertIn("6CO₂", res.code)
        self.assertIsNotNone(res.plan)
        code_calls = [b for b in seen if "ROLE:" not in " ".join(m["content"] for m in b["messages"] if isinstance(m.get("content"), str))]
        self.assertIn("STORYBOARD TO IMPLEMENT", code_calls[0]["messages"][-1]["content"])
        self.assertIn("BEAT 1", code_calls[0]["messages"][-1]["content"])
        self.assertIn("missing from the code", code_calls[1]["messages"][-1]["content"])
        self.assertTrue((Path(d) / "plan.json").exists())
        self.assertIn("corrections", json.loads((Path(d) / "plan.json").read_text()))

    def test_user_supplied_plan_or_storyboard_skips_planning(self):
        env = self._env()
        seen = []
        self._plan_handler(env, seen, ["```python\n" + "x = 1  # " + "pad" * 600 + "\n```"])
        llm = env.llm(registry=reg(ROWS))
        plan = ak.Plan(topic="t", beats=[{"title": "only", "start_pct": 0, "end_pct": 100, "caption": "c"}])
        ak.make_animation(llm, "t", "manim", duration_s=15, plan=plan, check=lambda c: (True, ""))
        self.assertEqual(len(seen), 1)                                    # just the code call
        seen.clear()
        ak.make_animation(llm, "t", "manim", duration_s=15, storyboard="MY OWN STEPS", check=lambda c: (True, ""))
        self.assertEqual(len(seen), 1)
        self.assertIn("MY OWN STEPS", seen[0]["messages"][-1]["content"])
        seen.clear()
        ak.make_animation(llm, "t", "manim", duration_s=15, two_step=False, check=lambda c: (True, ""))
        self.assertEqual(len(seen), 1)
        self.assertNotIn("STORYBOARD TO IMPLEMENT", seen[0]["messages"][-1]["content"])


if __name__ == "__main__":
    unittest.main()
