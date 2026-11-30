"""
VidyaChitra AI (विद्याचित्र — "Knowledge in Motion")
Educational vector-video generator for rural classrooms.

Short topic -> script-writer LLM (detailed steps) -> fact-checker LLM -> teacher reviews/edits the steps
-> code-writer LLM (Remotion TSX scene) -> checks + auto-repair -> 6-30 second 720p MP4.

Developed by K M Ramyasri, TGT — Suthukeny High School.
"""

import contextlib
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import streamlit as st
import animation_kit as ak
from pipeline_ui import Pipeline
from freellm import GATEWAYS, AllModelsFailed, FreeLLM, all_gateways, normalize_row

APP_DIR = Path(__file__).parent.resolve()
JOBS_DIR = APP_DIR / "jobs"          # per-request Remotion projects (inside APP_DIR so node_modules resolves)
TEMPLATE_SRC = APP_DIR / "src"
RENDER_TIMEOUT_SEC = 300             # minimum; longer videos get more (see render_timeout)
MAX_REPAIR_ATTEMPTS = 3
CODE_MAX_TOKENS = 12000              # a detailed 15-30 s scene is long
# Ready-made art the code-writer may import (copied into every job folder). Put these files in src/ next to Root.tsx.
ART_MAP = {
    "People.tsx": ["Person"],
    "World.tsx": ["VillageWorld", "BanyanTree"],
    "Illustrations.tsx": ["Germ", "Bubble", "Faucet", "Water", "CheckBadge", "Sparkle"],
}
ART_FILES = [f for f in ART_MAP if (TEMPLATE_SRC / f).exists()]
ART_COMPONENTS = [c for f in ART_FILES for c in ART_MAP[f]]
JOB_MAX_AGE_SEC = 60 * 60            # clean job folders older than 1 hour

# --- PAGE CONFIGURATION ---
st.set_page_config(
    page_title="VidyaChitra AI | Educational Video Generator",
    page_icon="🎬",
    layout="wide",
)

st.markdown(
    """
    <style>
    .main-banner {
        background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
        padding: 1.6rem 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.2rem;
        border-left: 6px solid #38bdf8;
    }
    .main-banner h1 { margin: 0; font-size: 2rem; color: #f8fafc; }
    .main-banner p { margin: 0.4rem 0 0 0; color: #cbd5e1; font-size: 1rem; }
    .credit-badge {
        display: inline-block;
        background: rgba(56, 189, 248, 0.2);
        border: 1px solid #38bdf8;
        color: #e0f2fe;
        padding: 0.25rem 0.75rem;
        border-radius: 20px;
        font-size: 0.85rem;
        margin-top: 0.6rem;
        font-weight: 600;
    }
    </style>
    <div class="main-banner">
        <h1>🎬 VidyaChitra AI — Rural Classroom Video Studio</h1>
        <p>विद्याचित्र · Knowledge in Motion — turn Science, Math &amp; Awareness concepts into lightweight animated lessons using React + Remotion</p>
        <div class="credit-badge">Developed by K M Ramyasri, TGT — Suthukeny High School</div>
    </div>
    """,
    unsafe_allow_html=True,
)


# --- CONFIG HELPERS ---
def get_setting(name: str, default: str) -> str:
    """Read from env vars first, then Streamlit secrets, then default."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        return str(st.secrets[name])
    except Exception:
        return default


def find_browser() -> str | None:
    custom = os.environ.get("REMOTION_BROWSER_EXECUTABLE")
    if custom and Path(custom).exists():
        return custom
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        path = shutil.which(name)
        if path:
            return path
    return None  # Remotion will download its own headless shell


# --- ENSURE NODE / REMOTION DEPENDENCIES ARE INSTALLED ---
@st.cache_resource(show_spinner=False)
def setup_remotion_environment() -> str:
    if shutil.which("npm") is None:
        raise RuntimeError("Node.js / npm not found. Install Node.js 18+ (see packages.txt).")
    if not (APP_DIR / "node_modules" / "@remotion" / "cli").exists():
        subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=APP_DIR, check=True)
    JOBS_DIR.mkdir(exist_ok=True)
    return "ok"


def cleanup_old_jobs() -> None:
    if not JOBS_DIR.exists():
        return
    now = time.time()
    for job in JOBS_DIR.iterdir():
        try:
            if job.is_dir() and now - job.stat().st_mtime > JOB_MAX_AGE_SEC:
                shutil.rmtree(job, ignore_errors=True)
        except OSError:
            pass


with st.spinner("Initializing Remotion rendering engine (first boot can take a few minutes)..."):
    try:
        setup_remotion_environment()
    except Exception as e:
        st.error(f"Could not set up Remotion: {e}")
        st.stop()
cleanup_old_jobs()


# --- FREE LLM ROUTER (freellm.py) ---
# Keys/settings from Streamlit secrets are copied into env vars, which is where freellm.py reads them.
ROUTER_ENV_VARS = [cfg["key_env"] for cfg in GATEWAYS.values()] + [
    "FREELLM_REGISTRY_URL", "FREELLM_REGISTRY_PATH", "FREELLM_STATE",
    "CUSTOM_LLM_BASE_URL", "CUSTOM_LLM_API_KEY", "CUSTOM_LLM_MODELS",
]
for _name in ROUTER_ENV_VARS:
    if not os.environ.get(_name):
        _val = get_setting(_name, "")
        if _val:
            os.environ[_name] = _val


class VidyaLLM(FreeLLM):
    """FreeLLM plus the models of an optional custom gateway (e.g. Free_Dynamic_LLM_Gateway).

    freellm.py's seed registry has no entries for the 'custom' gateway, so the model ids listed in
    CUSTOM_LLM_MODELS (comma-separated, e.g. "auto,qwen3-coder") are added here.
    """

    @property
    def registry(self) -> dict:
        reg = super().registry
        base = os.environ.get("CUSTOM_LLM_BASE_URL")
        model_ids = [m.strip() for m in os.environ.get("CUSTOM_LLM_MODELS", "auto").split(",") if m.strip()]
        if base and model_ids:
            cfg = all_gateways()["custom"]
            have = {m["uid"] for m in reg.get("models", [])}
            for mid in model_ids:
                row = normalize_row("custom", cfg, {"id": mid})
                if row and row["uid"] not in have:
                    row["categories"].append("coding")   # trust the admin's choice for this task
                    reg.setdefault("models", []).append(row)
            # A custom gateway like Free_Dynamic_LLM_Gateway proxies each model to a different provider,
            # so one model's daily limit must not block the others ("model" scope, not "gateway").
            reg.setdefault("gateways", {})["custom"] = {**cfg, "daily_scope": "model"}
        return reg


APP_BUILD = "2026-12-01-a"           # shown in the sidebar: tells you which app.py is really running


@st.cache_resource(show_spinner=False)
def get_router(freellm_stamp: float = 0.0) -> VidyaLLM:
    # freellm_stamp = freellm.py's modification time: a NEW freellm.py makes a NEW router instead of the stale cached one.
    # One shared router per server: its ledger of today's rate limits is shared by all teachers.
    return VidyaLLM(
        state_path=str(APP_DIR / ".freellm_state.json"),
        cache_path=str(APP_DIR / "freellm_registry_cache.json"),
        timeout=180.0,
        verbose=True,
    )


router = get_router((APP_DIR / "freellm.py").stat().st_mtime)


def listening(callback):
    """router.listen(callback) for the live pipeline panel; with an OLD freellm.py (no listen) the app still works, just
    without the per-model cards."""
    return router.listen(callback) if hasattr(router, "listen") else contextlib.nullcontext()


if not hasattr(router, "listen"):
    st.warning("⚠️ Your **freellm.py is an old version** (the live model cards, Gemini Pro fix and timeouts are missing). "
               "Replace freellm.py with the one from the update package, then reboot the app.")

TASK_MODES = {
    "Best coder (recommended)": dict(task="animation", prefer="quality"),
    "Strongest reasoning": dict(task="reasoning", prefer="quality"),
    "Fastest": dict(task="coding", prefer="speed"),
}

# --- SIDEBAR ---
with st.sidebar:
    st.header("🧠 Free AI Models")
    st.caption(f"App build `{APP_BUILD}` · router: {'new ✅' if hasattr(router, 'listen') else 'OLD ❌ (reboot the app / replace freellm.py)'}")
    st.caption("Routed by `freellm.py` — picks the best free model and skips any that hit today's limit.")
    mode_label = st.selectbox("Model choice", list(TASK_MODES.keys()))
    min_size = st.select_slider(
        "Minimum model size",
        options=[0, 14, 30, 70, 100],
        value=0,
        format_func=lambda v: "Any" if v == 0 else f"{v}B+",
        help="Bigger models usually draw better scenes. Models with unknown size are skipped when this is set.",
    )
    route_filters = dict(TASK_MODES[mode_label])
    if min_size:
        route_filters["min_size_b"] = float(min_size)

    with st.expander("Gateway status today", expanded=False):
        try:
            status_rows = router.gateway_status()
            configured = {g: v for g, v in status_rows.items() if v["configured"]}
            if not configured:
                st.warning("No API keys found. Add at least one key (e.g. GROQ_API_KEY) in Secrets.")
            for g, v in configured.items():
                icon = "🔴" if v["rate_limit_exhausted_today"] == "yes" else "🟢"
                st.markdown(
                    f"{icon} **{g}** — {v['usable_now']}/{v['free_models']} models usable, "
                    f"{v['requests_today']} requests today"
                    + (f"  \n<small>{v['reason']}</small>" if v["reason"] else ""),
                    unsafe_allow_html=True,
                )
            top = router.candidates(**route_filters)[:3]
            if top:
                st.caption("Next picks: " + ", ".join(f"`{m['uid']}`" for m in top))
            skipped = router.blocked()
            if skipped:
                st.caption("Skipped right now: " + "; ".join(f"`{b['what']}` ({b['reason'][:40]})" for b in skipped[:6]))
        except Exception as e:
            st.caption(f"Status unavailable: {e}")

    st.divider()
    st.subheader("🏫 Rural Classroom Presets")
    subject = st.selectbox(
        "Subject Category",
        ["General Science", "Mathematics", "Agriculture & Environment", "Health & Hygiene", "Social Awareness"],
    )
    language_note = st.selectbox(
        "Label Language Style",
        ["Simple English", "English + Tamil Terms", "English + Hindi Terms"],
    )
    class_level = st.selectbox("Class Level", ["Class 3–5", "Class 6–8", "Class 9–10"], index=1)
    if not ART_FILES:
        st.caption("ℹ️ Optional art library not found in src/ (People.tsx, World.tsx, Illustrations.tsx): scenes are drawn from scratch.")
    st.info(
        "**Why Remotion for Rural Schools?**\n"
        "- Renders crisp 720p vector animations on cloud servers\n"
        "- Output MP4s are usually under 2 MB — easy to share via WhatsApp\n"
        "- Clean, diagram-style visuals built from code, not image generation"
    )


# --- PROMPT TEMPLATES ---
SAMPLE_PROMPTS = {
    "Select a sample lesson or type your own below...": "",
    "🌱 Photosynthesis in a Green Leaf": "Show sunlight rays hitting a green leaf, water rising from roots, CO2 entering, and oxygen bubbles rising with clear labels.",
    "☀️ Solar Panel powering a Village Home": "Show sun rays striking a rooftop solar panel, electrons flowing through wires to an inverter, and lighting up a bulb inside a rural house.",
    "💧 Rainwater Harvesting System": "Animate rain falling on a school roof, flowing through a gutter pipe into a sand-gravel filter tank, and recharging an underground well.",
    "📐 Pythagoras Theorem Visual Proof": "Draw a right-angled triangle with sides a=3, b=4, c=5, and animate squares growing on all three sides showing a² + b² = c².",
    "🌧️ The Water Cycle": "Show water evaporating from a pond under the sun, forming clouds, and falling as rain back onto fields, with labels Evaporation, Condensation, Precipitation.",
    "🧼 Handwashing Stops Germs": "Show germs on two hands, soap foam appearing, hands rubbing, germs disappearing under running water, with a 20-second timer.",
    "🤖 Impact of AI on Office Jobs": "Show a worker typing at a computer desk, a red 'AI Automation Active' alert appearing on screen, and the worker sadly walking out the exit door.",
}

def build_user_prompt(topic: str, seconds: int, board: str | None) -> str:
    """The long professional brief (design system, motion rules, acts, ready-made art) + the reviewed steps."""
    return ak.build_animation_prompt(
        f"{subject}: {topic}", "remotion", duration_s=seconds, audience=f"{class_level} students in a rural Indian school",
        language=language_note, storyboard=board, components=ART_COMPONENTS,
    )


# --- CODE HELPERS ---
def extract_code(text: str) -> str:
    """Pull TSX out of an LLM reply, tolerating fences and stray prose."""
    text = (text or "").strip()
    # Reasoning models (DeepSeek R1, Qwen3, Nemotron...) may prepend their thinking.
    text = re.sub(r"<think(?:ing)?>.*?</think(?:ing)?>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
    fenced = re.findall(r"```(?:tsx|typescript|ts|jsx|javascript|js)?\s*\n(.*?)```", text, re.DOTALL)
    if fenced:
        text = max(fenced, key=len).strip()
    else:
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        start = text.find("import ")
        if start > 0:
            text = text[start:]
    return text.strip()


def validate_code(code: str) -> str | None:
    """Hard static checks before spending time on a render. Returns an error message or None."""
    if not code:
        return "The model returned empty code."
    if code.count("{") != code.count("}") or code.count("(") != code.count(")"):
        return "Unbalanced braces/parentheses: the code looks cut off. Return the COMPLETE file."
    if "export const DynamicScene" not in code and "export function DynamicScene" not in code:
        return "Code must contain `export const DynamicScene: React.FC = () => { ... }`."
    if re.search(r"https?://", code):
        return "Code must not reference external URLs; use pure inline SVG."
    for mod in re.findall(r"from\s+['\"]([^'\"]+)['\"]", code):
        allowed = ("react", "remotion") + tuple(f"./{f[:-4]}" for f in ART_FILES)
        if mod not in allowed:
            return f"Import from '{mod}' is not allowed; only {', '.join(repr(a) for a in allowed)} exist."
    return None


def inspect_code(code: str, plan, seconds: int) -> tuple[str | None, str, list]:
    """The inspector. Returns (hard_error, quality_feedback, checklist) - the checklist is what the pipeline panel shows.
    hard_error: unusable code (bad import, cut off). quality_feedback: renders, but too plain / a planned text is missing."""
    hard = validate_code(code)
    if hard is None:
        api = ak.remotion_api_problems(code)          # mistakes that would only show up as a render crash minutes later
        if api:
            hard = "Remotion API problems (found before rendering):\n- " + "\n- ".join(api)
    items = [(hard is None, "Imports allowed, code complete, Remotion calls valid" if hard is None else hard.splitlines()[-1][:170])]
    if hard is not None:
        return hard, "", items
    problems = ak.quality_report(code, "remotion", duration_s=seconds)
    items.append((not problems, "Visually rich enough (motion, colour, detail)" if not problems else problems[0][:150]))
    items += [(False, p[:150]) for p in problems[1:4]]
    missing = ak.missing_texts(plan, code) if plan is not None else []
    if plan is not None and plan.on_screen_texts:
        n = len(plan.on_screen_texts)
        items.append((not missing, f"All {n} planned on-screen texts are in the code" if not missing
                      else f"{len(missing)} of {n} planned texts missing: " + "; ".join(missing)[:140]))
        if missing:
            problems.append("The plan says these texts must appear on screen, but they are missing from the code. "
                            "Add each one (exact wording), animated in at the right beat:\n- " + "\n- ".join(missing))
    feedback = "" if not problems else "It renders, but needs improving:\n- " + "\n- ".join(problems)
    return None, feedback, items


def summarize_render_error(raw: str) -> str:
    """Keep the most useful part of a Remotion/webpack error for the user and the LLM."""
    raw = re.sub(r"\x1b\[[0-9;]*m", "", raw or "")  # strip ANSI colors
    lines = [l for l in raw.splitlines() if l.strip() and not l.startswith(("Rendered ", "Stitched ", "Bundling"))]
    key = [l for l in lines if re.search(r"error|Error|ERROR|Unexpected|expected|not defined|Cannot", l)]
    picked = "\n".join((key[:12] or lines[-25:]))
    hints = []
    if re.search(r'Argument missing for parameter "(frame|fps)"', raw):
        hints.append("HINT: every spring() call must be spring({ frame, fps, config: { damping: 12 } }) with `frame` from useCurrentFrame() "
                     "and `fps` from useVideoConfig(). Check EVERY spring() call, and that nothing passed as `frame` is undefined "
                     "(for example a property that does not exist on an object).")
    if re.search(r"frame must be an integer|Argument for frame", raw):
        hints.append("HINT: spring() needs an INTEGER frame: wrap it, e.g. spring({ frame: Math.round(frame - delay), fps }).")
    if "is not defined" in raw:
        hints.append("HINT: a variable or component is used but never declared/imported: declare it or remove it.")
    if re.search(r"inputRange|must be strictly monotonically", raw):
        hints.append("HINT: interpolate() input ranges must be strictly increasing, e.g. [0, 30], never [30, 30] or [60, 30].")
    return (picked[-1700:] + ("\n" + "\n".join(hints) if hints else ""))


def call_llm_for_tsx(user_prompt: str, previous_code: str = "", feedback: str = "",
                     exclude: list | None = None, pin: str | None = None,
                     max_tokens: int = CODE_MAX_TOKENS) -> tuple[str, str, bool]:
    """Ask the free-model router for scene code. Returns (code, 'gateway/model' that answered, was_cut_off).
    pin = a model name the teacher chose ("kimi k3"); if it is unavailable the router falls back to the best other model."""
    messages = [{"role": "system", "content": ak.system_prompt("remotion")}, {"role": "user", "content": user_prompt}]
    if feedback:
        messages.append({"role": "assistant", "content": previous_code or "(no code)"})
        messages.append({"role": "user", "content": (
            "Your code has these problems. Fix ALL of them and return the COMPLETE corrected component as raw TSX only "
            "(keep everything that already works, no explanations, nothing omitted):\n\n" + feedback[-3500:])})
    filters = dict(route_filters)
    if exclude:
        filters["exclude"] = exclude
    elif pin:
        filters.update(model=pin, fallback=True)
    # auto_context is off: prompts are < 15K tokens, and with it on, models whose context the gateway does not report would be skipped.
    res = router.chat(messages, temperature=0.2, max_tokens=max_tokens, auto_context=False, **filters)
    return extract_code(res.text), f"{res.gateway}/{res.model_id}", bool(getattr(res, "truncated", False))


def make_plan(topic: str, seconds: int, pipe: Pipeline, pin: str | None = None):
    """Script-writer model expands the short topic into detailed beats; a second model fact-checks them.
    The pipeline panel follows along through the on_stage callback and the router's live events."""
    def on_stage(name: str, state: str, **info) -> None:
        key = "script" if name == "scriptwriter" else "check"
        if state == "start":
            pipe.begin(key)
        elif state == "skip":
            pipe.skip(key, "not needed")
        elif key == "script":
            if info.get("ok"):
                p = info["plan"]
                pipe.end(key, note=f"{len(p.beats)} steps written: {p.title or 'untitled'}")
            else:
                pipe.end(key, ok=False, note="Model did not return structured steps; its free text will be used instead.")
        else:
            if info.get("ok"):
                fixes = info["plan"].corrections
                pipe.end(key, note=("Corrected: " + "; ".join(fixes)) if fixes else "Checked: no changes needed.")
            else:
                pipe.end(key, ok=False, note="Fact-check unavailable; keeping the first plan.")

    with listening(pipe.on_llm_event):
        return ak.plan_animation(
            router, f"{subject}: {topic}", "remotion", audience=f"{class_level} students in a rural Indian school",
            duration_s=seconds, language=language_note, components=ART_COMPONENTS, verify=True,
            model=pin, on_stage=on_stage,
        )


# --- RENDERING (isolated per job, so concurrent users never overwrite each other) ---
def make_job_dir() -> Path:
    job = JOBS_DIR / uuid.uuid4().hex[:12]
    job.mkdir(parents=True)
    shutil.copy(TEMPLATE_SRC / "index.ts", job / "index.ts")
    shutil.copy(TEMPLATE_SRC / "Root.tsx", job / "Root.tsx")
    for art in ART_FILES:
        shutil.copy(TEMPLATE_SRC / art, job / art)
    return job


def render_timeout(seconds: int) -> int:
    return max(RENDER_TIMEOUT_SEC, int(seconds * 25))


def render_remotion_video(job: Path, tsx_code: str, seconds: int) -> tuple[bool, str, Path]:
    (job / "DynamicScene.tsx").write_text(tsx_code, encoding="utf-8")
    output_mp4 = job / "lesson.mp4"
    cmd = [
        "npx", "--no-install", "remotion", "render",
        str(job / "index.ts"), "EducationalScene", str(output_mp4),
        "--crf", "28", "--log", "error", f"--props={json.dumps({'seconds': seconds})}",
    ]
    browser = find_browser()
    if browser:
        cmd += ["--browser-executable", browser]
    limit = render_timeout(seconds)
    try:
        result = subprocess.run(cmd, cwd=APP_DIR, capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired:
        return False, f"Render timed out after {limit} seconds. Use a shorter video or a simpler scene.", output_mp4
    if result.returncode == 0 and output_mp4.exists():
        return True, "", output_mp4
    return False, summarize_render_error((result.stderr or "") + "\n" + (result.stdout or "")), output_mp4


def generate_and_render(topic: str, seconds: int, pipe: Pipeline, plan=None, storyboard: str | None = None,
                        initial_code: str | None = None, pin: str | None = None) -> dict:
    """Write code from the reviewed steps (or take `initial_code`), inspect, render, and auto-repair.
    Every step is reported to `pipe` (the live pipeline panel).

    Problems fed back to the model, in order: hard errors (bad imports, cut-off code), then quality problems
    (too plain, a planned equation/label missing), then real Remotion compile/render errors.
    The last repair excludes every model that already failed, so a fresh free model gets a turn.
    """
    use_llm = initial_code is None
    job = make_job_dir()
    models_used: list[str] = []
    board = storyboard or (plan.to_text(seconds) if plan is not None else None)
    user_prompt = build_user_prompt(topic, seconds, board) if use_llm else ""

    cut_off = {"last": False}

    def write(label: str, previous: str = "", feedback: str = "", exclude=None) -> str:
        pipe.begin("code", note=label)
        tokens = CODE_MAX_TOKENS
        if cut_off["last"]:
            # The last reply hit the output-token limit (thinking models spend part of that budget on reasoning).
            tokens = CODE_MAX_TOKENS * 2
            feedback = (feedback + "\n\n" if feedback else "") + (
                "IMPORTANT: your previous reply was CUT OFF by the output limit. Write a COMPACT but complete file: "
                "no comments, no blank lines, short helper functions, at most ~350 lines, and finish with the closing braces.")
        try:
            with listening(pipe.on_llm_event):
                code, model, cut = call_llm_for_tsx(user_prompt, previous_code=previous, feedback=feedback, exclude=exclude,
                                                    pin=pin, max_tokens=tokens)
        except BaseException:
            pipe.end("code", ok=False)
            raise
        cut_off["last"] = cut
        if cut:
            pipe.note("code", "The model's reply was cut off by the output limit; the repair asks for a more compact file.", bad=True)
        models_used.append(model)
        pipe.end("code", note=f"{code.count(chr(10)) + 1} lines of code written by {model}")
        return code

    if use_llm:
        steps = f" from {len(plan.beats)} reviewed steps" if plan is not None and plan.beats else (" from your edited steps" if storyboard else "")
        code = write(f"Draft{steps}")
    else:
        pipe.skip("code", "Using the code you edited")
        code = initial_code

    attempts = 0
    while True:
        pipe.begin("inspect")
        err, soft, items = inspect_code(code, plan, seconds) if use_llm else (validate_code(code), "", [])
        if not use_llm:
            items = [(err is None, "Imports allowed and code complete" if err is None else err)]
        pipe.check("inspect", items)
        pipe.end("inspect", ok=(err is None and not soft), note=None)
        if err is None and (not soft or attempts >= MAX_REPAIR_ATTEMPTS):
            if soft:
                pipe.note("inspect", "Still a little plain after the improvement rounds, rendering it as it is.")
            pipe.begin("render", note=f"Remotion renders {seconds}s · 1280×720 · 30 fps (can take a few minutes)")
            ok, rerr, out = render_remotion_video(job, code, seconds)
            if ok:
                pipe.end("render", note=f"MP4 ready ({out.stat().st_size / 1e6:.2f} MB)")
                return {"ok": True, "code": code, "video": out.read_bytes(), "attempts": attempts, "models": models_used,
                        "seconds": seconds, "plan_text": board or "", "corrections": list(getattr(plan, "corrections", []) or [])}
            pipe.end("render", ok=False, note=rerr[:300])
            err = rerr
        elif err is None:
            err = soft
        if not use_llm or attempts >= MAX_REPAIR_ATTEMPTS:
            return {"ok": False, "code": code, "error": err, "attempts": attempts, "models": models_used, "seconds": seconds}
        attempts += 1
        first = err.strip().splitlines()[0][:110] if err.strip() else "problems found"
        try:
            code = write(f"Repair {attempts}/{MAX_REPAIR_ATTEMPTS}: {first}", previous=code, feedback=err,
                         exclude=models_used if attempts >= MAX_REPAIR_ATTEMPTS else None)
        except AllModelsFailed as e:
            return {"ok": False, "code": code, "error": f"{err}\n\nAuto-repair unavailable: {e}",
                    "attempts": attempts, "models": models_used, "seconds": seconds}


def show_result(result: dict, topic: str) -> None:
    vid_col, code_col = st.columns([1.2, 1])
    with vid_col:
        st.subheader("🎥 Generated Lesson Video")
        st.video(result["video"])
        size_mb = len(result["video"]) / (1024 * 1024)
        made_by = " → ".join(result.get("models") or []) or "edited by hand"
        st.caption(f"File size: {size_mb:.2f} MB · 1280×720 · {result.get('seconds', 6)} seconds · Model: {made_by}")
        safe = re.sub(r"[^a-zA-Z0-9]+", "_", topic)[:40].strip("_") or "lesson"
        st.download_button(
            label="⬇️ Download MP4 for Classroom / WhatsApp",
            data=result["video"],
            file_name=f"vidyachitra_{safe}.mp4",
            mime="video/mp4",
            use_container_width=True,
        )
    with code_col:
        if result.get("plan_text"):
            with st.expander("📝 Steps this video follows (teacher: please verify the facts)", expanded=False):
                if result.get("corrections"):
                    st.info("Fact-checker fixed: " + "; ".join(result["corrections"]))
                st.text(result["plan_text"])
        st.subheader("💻 Generated React + SVG Code")
        st.code(result["code"], language="typescript")


# --- SESSION STATE ---
st.session_state.setdefault("last_result", None)
st.session_state.setdefault("last_topic", "")
st.session_state.setdefault("history", [])
st.session_state.setdefault("plan_state", None)      # {"plan", "text", "topic", "seconds", "id"} while the teacher reviews the steps
st.session_state.setdefault("pipe", None)            # the live pipeline panel's data (survives reruns)
st.session_state.setdefault("last_plan", None)       # the script-writer's plan, shown in the mission report
st.session_state.setdefault("job", None)             # work requested by a button; it runs at the BOTTOM of the page, under the pipeline panel

MODEL_PRESETS = ["Auto (best available)", "kimi k3", "nemotron ultra", "mistral medium 3.5", "gemini 3.8 flash",
                 "gemini 2.5 flash", "glm 5.3 flash", "nemotron 3 nano 30b", "gemma 4 26b", "nemotron 3.5 lightning", "qwen3.8 27b", "gpt oss 120b", "codestral", "Type a model name..."]


def model_picker(label: str, key: str, help_text: str) -> str | None:
    """Teacher's choice of model for one agent. None = let the router pick the best free one."""
    choice = st.selectbox(label, MODEL_PRESETS, key=f"{key}_sel", help=help_text)
    if choice.startswith("Type"):
        typed = st.text_input("Model name (part of the name is enough)", key=f"{key}_txt", placeholder="e.g. llama 3.3 70b").strip()
        return typed or None
    return None if choice.startswith("Auto") else choice


# --- MAIN WORKSPACE ---
tab_create, tab_edit, tab_history, tab_help = st.tabs(
    ["🚀 Create Lesson", "🛠️ Edit & Re-render Code", "🗂️ This Session's Videos", "❓ Help"]
)

with tab_create:
    selected_sample = st.selectbox("📚 Quick Classroom Examples:", list(SAMPLE_PROMPTS.keys()))
    user_topic = st.text_area(
        "✍️ Describe the Concept or Story to Animate:",
        value=SAMPLE_PROMPTS[selected_sample],
        height=110,
        placeholder="One short sentence is enough, e.g. 'Photosynthesis of a plant'. The AI will break it into detailed steps.",
    )
    opt1, opt2 = st.columns([2, 3])
    with opt1:
        seconds = st.slider("⏱️ Video length / timeline (seconds)", min_value=6, max_value=30, value=15, step=3,
                            help="Longer videos tell a fuller story (3 acts) and take longer to render.")
    with opt2:
        review_first = st.checkbox(
            "📝 Show me the steps first, so I can check and edit them (recommended)", value=True,
            help="An AI script-writer expands your sentence into step-by-step scenes and a second AI fact-checks them. "
                 "You can read and change the steps before any video is made.",
        )
    with st.expander("⚙️ Advanced: animation engine and AI models"):
        st.selectbox("🎬 Animation engine", ["Remotion — React + SVG, 720p MP4"], help="This server renders with Remotion only. "
                     "The scenes are drawn as SVG inside Remotion.")
        m1, m2 = st.columns(2)
        with m1:
            pin_script = model_picker("📝 Script-writer model", "pin_script", "Writes and fact-checks the steps. Auto is best.")
        with m2:
            pin_code = model_picker("💻 Code-writer model", "pin_code", "Writes the animation code. If your choice is busy or "
                                    "out of quota today, the app falls back to the best other free model.")

    col1, _ = st.columns([1, 4])
    with col1:
        generate_btn = st.button("🚀 Generate Video", type="primary", use_container_width=True)

    if generate_btn:
        if not user_topic.strip():
            st.warning("Please enter a science, math, or story prompt first.")
        else:
            st.session_state.plan_state = None
            st.session_state.job = dict(kind="plan", topic=user_topic.strip(), seconds=seconds, review=review_first,
                                        pin_script=pin_script, pin_code=pin_code)

    pstate = st.session_state.plan_state
    if pstate:
        st.divider()
        st.subheader("📝 Step 1 of 2 — Check the steps")
        st.caption("Each step is one thing the students will see. Fix anything that is scientifically wrong, add or delete steps, "
                   "then press the button below. Keep the on-screen texts (equations, labels) exactly as you want them shown.")
        plan = pstate["plan"]
        if plan.corrections:
            st.info("🔎 The fact-checker already fixed: " + "; ".join(plan.corrections))
        if not plan.beats:
            st.warning("The model did not return structured steps; its text plan is shown below and will still be used.")
        st.caption("Plan written by: " + " → ".join(f"`{m}`" for m in plan.models))
        edited_plan = st.text_area("Steps (editable)", value=pstate["text"], height=380, key=f"plan_edit_{pstate['id']}")
        b1, b2, _ = st.columns([2, 1, 3])
        with b1:
            make_btn = st.button("🎬 Make the video from these steps", type="primary", use_container_width=True)
        with b2:
            cancel_btn = st.button("Cancel", use_container_width=True)
        if cancel_btn:
            st.session_state.plan_state = None
            st.rerun()
        if make_btn:
            unchanged = edited_plan == pstate["text"]
            st.session_state.job = dict(kind="video", topic=pstate["topic"], seconds=pstate["seconds"],
                                        plan=plan if unchanged else None, storyboard=None if unchanged else edited_plan,
                                        edited=not unchanged, pin_code=pin_code)

    last = st.session_state.last_result
    if last and last.get("ok"):
        show_result(last, st.session_state.last_topic)

with tab_edit:
    st.markdown("Adjust the generated code (labels, colours, timing) and render again — no LLM call needed.")
    starter = (st.session_state.last_result or {}).get("code") or (TEMPLATE_SRC / "DynamicScene.tsx").read_text()
    edited_code = st.text_area("DynamicScene.tsx", value=starter, height=420, key=f"editor_{hash(starter)}")
    edit_seconds = int((st.session_state.last_result or {}).get("seconds") or 6)
    st.caption(f"Renders as a {edit_seconds}-second video (the length chosen when it was generated). Watch the pipeline at the bottom of the page; "
               "the new video appears in the Create Lesson tab and in This Session's Videos.")
    if st.button("🎞️ Re-render Edited Code", type="primary"):
        st.session_state.job = dict(kind="rerender", topic=st.session_state.last_topic or "edited_lesson",
                                    seconds=edit_seconds, code=edited_code)

with tab_history:
    if not st.session_state.history:
        st.caption("Videos you generate in this session will appear here (last 5).")
    for i, item in enumerate(st.session_state.history):
        with st.expander(f"{i + 1}. {item['topic'][:90]}", expanded=(i == 0)):
            st.video(item["video"])
            st.download_button(
                "⬇️ Download MP4", data=item["video"], file_name=f"vidyachitra_lesson_{i + 1}.mp4",
                mime="video/mp4", key=f"dl_hist_{i}",
            )

with tab_help:
    st.markdown(
        """
**How to use**
1. Pick a sample lesson or describe your own topic in one simple sentence.
2. Choose the video length (6–30 seconds), the subject, class level and label language.
3. Click **Generate Video**. An AI script-writer breaks the topic into detailed steps and a second AI fact-checks them.
4. **Read the steps and fix anything wrong**, then press **Make the video from these steps**. An AI writes the animation in code; Remotion renders it into an MP4.
5. Download the MP4 and share it on WhatsApp or play it on the classroom projector.

**Tips for good results**
- A short sentence is enough: the steps are written for you. Add your own ideas or exact numbers ("a=3, b=4, c=5") in the steps box.
- Longer videos (15–30 s) tell a fuller story; they take longer to render.
- If a label is wrong, fix it in **Edit & Re-render Code** — no need to regenerate.

**Always check the video before class.** The animation is written by an AI model, so a teacher should
verify every label and fact before showing it to students.
"""
    )

# --- AGENT PIPELINE (bottom of the page): live while a job runs, frozen afterwards ---
st.divider()
st.subheader("🛰️ Agent Pipeline — live mission control")
pipe_slot = st.empty()
report_area = st.container()


def run_job(job: dict) -> None:
    """Runs the requested work; the pipeline panel above updates live. Ends with a rerun so the page shows the result."""
    kind, topic, seconds = job["kind"], job["topic"], job["seconds"]
    prior = st.session_state.pipe
    pipe = prior if (kind == "video" and prior is not None) else Pipeline(topic, seconds)
    pipe.attach(pipe_slot)
    st.session_state.pipe = pipe
    pin_code = job.get("pin_code")
    plan = job.get("plan")
    storyboard = job.get("storyboard")
    stop_for_review = False
    try:
        if kind == "plan":
            pins = ", ".join(f"{k}: {v}" for k, v in (("script-writer", job.get("pin_script")), ("code-writer", pin_code)) if v)
            pipe.begin("brief", note=f"Topic: {topic}")
            pipe.note("brief", f"Length {seconds}s · models: " + (pins or "automatic, best free model for each agent"))
            pipe.end("brief")
            try:
                plan = make_plan(topic, seconds, pipe, job.get("pin_script"))
            except AllModelsFailed as e:
                pipe.end(pipe.cur or "script", ok=False, note=f"No planning model available: {str(e)[:200]}")
                pipe.skip("check", "no plan to check")
                plan = None
            st.session_state.last_plan = plan
            if plan is not None and job["review"]:
                stop_for_review = True
                pipe.hold("review", "Waiting for the teacher to read and approve the steps.")
                st.session_state.plan_state = {"plan": plan, "text": plan.to_text(seconds), "topic": topic,
                                               "seconds": seconds, "id": uuid.uuid4().hex[:8]}
            else:
                pipe.skip("review", "Review skipped" if plan is not None else "No plan, so nothing to review")
        elif kind == "video":
            pipe.end("review", note="Teacher approved the steps" + (" (edited them)" if job.get("edited") else ""))
        else:   # rerender
            for k in ("brief", "script", "check", "review"):
                pipe.skip(k, None)
            pipe.note("brief", f"Re-render of hand-edited code · {seconds}s")

        if not stop_for_review:
            if kind != "rerender" and plan is not None:
                st.session_state.last_plan = plan
            result = generate_and_render(topic, seconds, pipe, plan=plan, storyboard=storyboard,
                                         initial_code=job.get("code") if kind == "rerender" else None, pin=pin_code)
            if result["ok"]:
                label = topic if kind != "rerender" else f"{topic} (edited)"
                st.session_state.last_result = result
                st.session_state.last_topic = topic
                st.session_state.history.insert(0, {"topic": label, **result})
                st.session_state.history = st.session_state.history[:5]
                st.session_state.plan_state = None
                pipe.finish(True, "Video delivered. Teacher: please verify every label and fact before class.")
            else:
                if pipe.stages["render"]["status"] == "wait":
                    pipe.finish(False, "Nothing was rendered: the code stayed incomplete and no model could repair it "
                                       "(see the code-writer card for each model's reason). Try again later, or pick another "
                                       "code-writer under Advanced.")
                else:
                    pipe.finish(False, "Render failed after the repair attempts. Open Edit & Re-render Code to fix by hand.")
                st.session_state.last_result = {"ok": False, "code": result["code"], "seconds": seconds}
                st.session_state.last_failure = result["error"]
    except AllModelsFailed as e:
        pipe.finish(False, f"No free model available: {str(e)[:240]}")
        st.session_state.last_failure = ("Every free model is busy or has used today's limit, or no API keys are set. "
                                         f"Details: {e}")
    except Exception as e:
        pipe.finish(False, f"Unexpected error: {type(e).__name__}: {str(e)[:240]}")
        st.session_state.last_failure = f"Something went wrong: {e}"
    st.rerun()


def mission_report() -> None:
    """What the agents produced, in plain view: script -> fact-check -> the storyboard the coder received -> the code."""
    plan, res = st.session_state.last_plan, st.session_state.last_result
    if plan is None and not res:
        return
    st.markdown("#### 🧾 Mission report — what each agent produced")
    t_script, t_check, t_story, t_code = st.tabs(["📝 Scriptwriter output", "🔎 Fact-check", "🔁 Script → code", "💻 Code stats"])
    with t_script:
        if plan is None:
            st.caption("No script was written for this video.")
        elif not plan.beats:
            st.warning("The model did not return structured steps. Its text:")
            st.text(plan.raw)
        else:
            st.markdown(f"**{plan.title or plan.topic}**")
            if plan.lesson:
                st.caption("🎯 " + plan.lesson)
            if plan.facts:
                st.markdown("**Key facts the video must show correctly**\n" + "\n".join(f"- {f}" for f in plan.facts))
            total = float(st.session_state.pipe.seconds if st.session_state.pipe else 15)
            rows = []
            for i, b in enumerate(plan.beats, 1):
                a, z = float(b.get("start_pct", 0)) / 100 * total, float(b.get("end_pct", 100)) / 100 * total
                vis = b.get("visuals")
                rows.append({"Step": i, "Time": f"{a:.1f}–{z:.1f} s", "Scene": b.get("title", ""),
                             "What happens": b.get("what_happens", ""),
                             "Visuals": "; ".join(vis) if isinstance(vis, list) else (vis or ""),
                             "Motion": b.get("motion", ""), "Caption": b.get("caption", ""),
                             "On-screen text": b.get("on_screen_text", ""), "Students learn": b.get("takeaway", "")})
            st.dataframe(rows, hide_index=True, use_container_width=True)
            st.caption("Written by: " + " → ".join(f"`{m}`" for m in plan.models))
    with t_check:
        if plan is None or not plan.beats:
            st.caption("No fact-check ran.")
        elif plan.corrections:
            st.markdown("**The fact-checker changed:**\n" + "\n".join(f"- {c}" for c in plan.corrections))
        else:
            st.success("The fact-checker found nothing to correct.")
    with t_story:
        story = (res or {}).get("plan_text") or (plan.to_text(st.session_state.pipe.seconds) if plan is not None and st.session_state.pipe else "")
        st.caption("This is exactly what the code-writer received: every step with its frame range (30 frames = 1 second).")
        st.text(story or "(nothing yet)")
        if plan is not None and plan.on_screen_texts and res and res.get("code"):
            missing = set(ak.missing_texts(plan, res["code"]))
            st.markdown("**Did each planned on-screen text make it into the code?**")
            for t in plan.on_screen_texts:
                st.write(("❌ " if t in missing else "✅ ") + t)
    with t_code:
        if not res or not res.get("code"):
            st.caption("No code yet.")
        else:
            code = res["code"]
            used = [c for c in ART_COMPONENTS if re.search(rf"<{c}\b", code)]
            st.write(f"**{code.count(chr(10)) + 1} lines** · ready-made art used: {', '.join(used) or 'none (all drawn from scratch)'}")
            st.write("Models: " + " → ".join(f"`{m}`" for m in res.get("models", [])) + f" · {res.get('attempts', 0)} repair round(s)")


job = st.session_state.job
if job:
    st.session_state.job = None
    st.session_state.pop("last_failure", None)
    run_job(job)                       # ends with st.rerun()
else:
    if st.session_state.pipe is not None:
        st.session_state.pipe.attach(pipe_slot).refresh()
    else:
        pipe_slot.info("The agents are standing by. Press **Generate Video** and watch the mission run here.")
    if st.session_state.get("last_failure"):
        st.error(st.session_state.last_failure)
    with report_area:
        mission_report()

# --- FOOTER ---
st.divider()
st.caption(
    "VidyaChitra AI • Open Educational Tool for Rural Schools | "
    "Developed by **K M Ramyasri, TGT, Suthukeny High School** | "
    "Powered by Remotion React & free AI models (freellm)"
)
