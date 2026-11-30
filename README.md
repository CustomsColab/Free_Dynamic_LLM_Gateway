# freellm: a free, self-healing LLM router backed by a GitHub-hosted registry

Club the free tiers of many OpenAI-compatible gateways (Groq, Cerebras, Gemini, OpenRouter `:free`,
Mistral, NVIDIA NIM, Together, Fireworks, Token Harbor, any custom URL) into one call.

```
GitHub Actions (every 6h)                      Your app(s)
  scripts/refresh_registry.py  -->  registry/models.json  -->  freellm.py
  asks each gateway /models        (size, context, caps,        picks model by TASK, tracks today's
  keeps free models, drops dead     categories, free flag)       rate limits, fails over, runs tools
```

## Two kinds of data (important)

| Data | Where it lives | Why |
|---|---|---|
| Model catalogue: size, context class, capabilities, categories, free flag | `registry/models.json` (public, shared, refreshed by Actions) | Same for everyone |
| **"Rate limit exhausted today: yes/no"** per gateway and per model | `.freellm_state.json` on the machine running your app (live ledger) | Limits are per API key. A public file refreshed every 6h cannot know your quota |

`router.gateway_status()` returns the yes/no flag per gateway; `router.live_registry()` returns the
registry with that overlay (`rate_limit_exhausted_today`, `usable_now`) merged in. Apps on one machine
share the ledger by pointing `FREELLM_STATE` at the same file.

## Reading the registry on GitHub (tables, not JSON)

Every refresh also writes two files that GitHub displays as tables:

* **`registry/MODELS.md`** - open it in the repo and GitHub renders it. It has: a guide to which context class
  (short / medium / long / ultra) you need, a gateway x context-class count, the best 3 picks per task, every free model
  grouped by context class with size, context, tools/JSON/vision/code/reasoning, quality and speed, and the health of the last refresh.
* **`registry/models.csv`** - the decision table. GitHub shows it as a table. Free + active models only; the same model offered by several
  gateways is **clubbed into one group** (adjacent rows, same `Rank`), groups ordered by **intelligence** (highest first), then context size.
  Labelled columns: `Intelligence` (Top / Strong / Good / Fair / Basic) and `Context class` (Ultra / Long / Medium / Short / Unknown), each with a
  colour marker emoji (CSV cannot hold real colours). **Vision-specialist** models (names like `-vl`, `vision`, `llava`) are listed in a separate
  block **below** the main table; general multimodal models (Gemini, Gemma 3...) stay on top with `Modality = Text + Vision`.
* **`registry/models.xlsx`** - the same table with **real cell colours**, frozen header, and filters (the filter covers the main table only).
  Download it from GitHub and open in Excel / Google Sheets. A second sheet, "How to read", explains every column and colour.

Colours: Intelligence = purple Top, green Strong, blue Good, yellow Fair, red Basic. Context = blue Ultra, green Long, yellow Medium, orange Short, grey Unknown.
Row order inside a group: largest context first, then fastest. "Same model" is matched by name (vendor prefix, `:free`, `instruct/versatile/instant/latest` ignored),
so check `Context (tokens)` per row: a gateway may serve a context-limited variant. Edit `VISION_SPECIALIST_TOKENS` in `scripts/render_tables.py` to change what counts as vision-only.

`models.json` stays the machine-readable source for your apps.

## Using a specific model by name

```python
llm.chat("hello", model="gemini flash")                 # loose name: the closest model
llm.chat("hello", model="gemini-2.5-flash")             # exact name
llm.chat("hello", model="llama 3.3 70b")                # same model, any gateway that serves it
llm.chat("hello", model="groq/llama-3.3-70b-versatile") # gateway/model id: pin ONE gateway
llm.chat("hello", model="gemini flash", fallback=True)  # if it is unusable today, use the best other free model
llm.run("...", [my_tool], model="gemini flash")         # works with function calling too
```

* Spaces, case, dots and dashes do not matter: `Gemini 2.5 Flash` = `gemini-2.5-flash`. Every word you type must appear in the model name.
* Several models match? The closest wins (fewest extra words), then the newer version. `gemini flash` picks `gemini-flash-latest` (Google's own
  alias for the newest Flash) if your registry has it, otherwise `gemini-2.5-flash`; `gemini flash lite` picks a Lite model.
  Type the full id when you need a specific version.
* The same model is sent to every gateway that serves it (each with its own id), skipping gateways that are rate-limited today.
* A named model is never silently swapped for a different one: if it is unusable you get a clear error (no API key / rate-limited on every gateway /
  needs tools or more context than it has / no such model, with "did you mean" suggestions), unless you pass `fallback=True`.
* See what a name matches: `python freellm.py find gemini flash`, or `llm.find_models("gemini flash")` (best match first, `match_rank` 1 is the one used).
  Try it from the CLI: `python freellm.py ask --model "gemini flash" "hello"`.
* Only free models are considered. To allow paid ones create `FreeLLM(allow_paid=True)`.

## Intelligence rating

Each model gets `intelligence_tier` (1-5) and `intelligence_label` from its size: Basic (~1-3B), Fair (~4-12B), Good (~13-30B),
Strong (~32-100B), Top (100B+ / frontier). Models that publish no size (Gemini, Mistral Large...) use a family estimate; reasoning models get a small bonus.
It is a rough proxy, not a benchmark. In an app: `llm.chat(..., min_intelligence=4)` only uses Strong or Top models
(for example for coding or reasoning), while `task="fast"` prefers smaller, quicker ones.

## Choosing long vs short context in your app

You do not have to decide by hand. `llm.chat(...)` estimates the prompt size (about 4 characters per token, plus tools
and the reply budget). If it is above ~6,000 tokens it only considers models whose context window fits it (+15% margin);
small prompts can use the fast short-context models. If nothing fits you get a clear error before any request is spent.
Override: `auto_context=False`, or force with `task="long_doc"` (64K+), `context="long"`, `min_context=100_000`.
Models whose gateway does not report context length show `?` and are skipped for big prompts.

## Registry fields (per model)

`uid, gateway, model_id, display_name, size_b, size_label ("70B"), size_class (tiny <4B | small 4-14B |
medium 15-40B | large 41-100B | xlarge >100B | unknown), context_length, context_class (short <=8k |
medium <=32k | long <=200k | ultra | unknown), long_context (>=64k), context_source (api|hint),
is_free, free_kind (zero_price|free_tier), capabilities {chat,json,tools,vision,coding,reasoning},
capability_source (declared|inferred), categories [general, coding, reasoning, vision, extraction, agent,
long_doc, fast], quality_hint, speed_hint, status (active|missing), first_seen, missing_since`

Gateway block: `base_url, key_env (name only), free_mode, daily_scope, limits {rpm, rpd, approximate}, speed_base`.

## Setup (10 minutes)

1. Create a GitHub repo, upload this folder.
2. Settings > Secrets and variables > Actions: add keys for the gateways you use
   (`GROQ_API_KEY`, `GEMINI_API_KEY`, `CEREBRAS_API_KEY`, `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`,
   `NVIDIA_API_KEY`, `TOGETHER_API_KEY`, `FIREWORKS_API_KEY`, `TOKEN_HARBOR_API_KEY`, `FASTROUTER_API_KEY`; optional `CUSTOM_LLM_BASE_URL` + `CUSTOM_LLM_API_KEY`).
3. Actions tab > "Refresh dynamic LLM registry" > Run workflow. It runs tests, refreshes, commits.
4. In each app: copy `freellm.py`, `pip install httpx`, set `FREELLM_REGISTRY_URL` and the same gateway keys, paste `examples/app_snippet.py`.

(The refresh also creates `registry/MODELS.md` and `registry/models.csv`.) `registry/models.json` ships as a **seed** (starter list) so the package works before the first refresh.

## How the router decides

1. Filter: chat models, free only, key present, gateway not exhausted, model not cooling, has the needed
   capability (tools/json/vision), meets `min_context` (set automatically from prompt size, see above).
2. Score: +100 if the model's categories match the task, + weighted quality/speed hints,
   + up to 30 for remaining daily quota (spreads load across free tiers), minus recent failures.
3. Call best; on failure update the ledger and try the next.

| Response | Ledger action |
|---|---|
| 429 + daily wording / Retry-After > 15 min / remaining=0 with long reset | exhausted until reset (model or whole gateway per `daily_scope`); 3+ models limited => gateway flagged |
| 429 per-minute | model cooldown (Retry-After or 30s); 3 in 60s => gateway cooldown |
| 200 but `x-ratelimit-remaining-requests: 0` | marked early, before the next call wastes a request |
| 404 | model disabled 24h (removed from catalogue) |
| 402 | gateway exhausted until 00:00 UTC |
| 401 | gateway parked 1h (bad key) |
| 400/422 | model 5 min |
| 5xx/timeout | exponential cooldown, max 15 min |

The ledger resets at 00:00 UTC. Some gateways reset on rolling windows; server `Retry-After` wins when present.

## Task presets

`chat | fast | coding | reasoning | extraction (JSON) | vision | long_doc | agent (tools)`.
Override with `need_tools, need_json, need_vision, min_context, context="long", min_size_b, max_size_b,
prefer="quality"|"speed", gateways=[...], exclude=[...]`.

## Refresh logs: which gateways worked, which failed

Every refresh records one line per gateway. You can read it in three places:

1. **GitHub run page:** Actions > the run > "Summary" shows a table (status, HTTP code, latency, models listed, free models, added, removed, error).
2. **`registry/refresh_log.jsonl`:** one JSON line per run, the last 200 runs kept (history).
3. **`registry/models.json` > `last_refresh`:** the latest run only (the app can read this too).

Status values: `ok` (free models found) | `no_free_models` (answered, nothing free) | `empty` | `error` (kept old entries) | `skipped` (no key).
`added` / `removed` list model ids that appeared or disappeared since the previous run (first 10 shown, plus counts).
The job prints a warning if no gateway returned any free models.

## CLI

```
python freellm.py status            # yes/no per gateway
python freellm.py pick --task coding
python freellm.py ask "hello"
python freellm.py find gemini flash      # what does this name match?
python freellm.py ask --model "gemini flash" "hello"
```

## Troubleshooting: the bot cannot push (403) / "Read and write permissions" is greyed out

That radio button is greyed when an organization or enterprise policy fixes the default to read-only.
First just run the workflow: it requests `contents: write` itself and usually succeeds. If the push step
still fails with 403, use a personal token instead:

1. GitHub > your profile picture > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.
2. Repository access: only this repo. Permissions > Repository permissions > **Contents: Read and write**. Generate and copy it.
3. In the repo: Settings > Secrets and variables > Actions > New repository secret, name `REGISTRY_PUSH_TOKEN`, paste the token.
4. Run the workflow again (the workflow already prefers this secret when present).

Simplest alternative: create the repo under your personal account instead of the organization.

## Limits to know

* `limits.rpd/rpm` in the registry are approximate published numbers, used only for load spreading; the server's 429 is the truth. Verify your own quotas.
* `capability_source: inferred` means the gateway does not declare tools/JSON support, so it is a heuristic. A model that rejects tools gets a 400 and is skipped for 5 min.
* Gateways that expose no pricing in `/models` (Groq, Gemini, Cerebras, Mistral, NVIDIA) are treated as `free_tier`: free within their rate limits, not unlimited. Together / Fireworks / FastRouter count as free only when the listed price is 0. Token Harbor's `/models` returns ids only (no prices), so none of its models can be detected as free; it is useful only as a paid fallback (`allow_paid=True`).
* Free routes may log or train on prompts. Do not send confidential data (GST/departmental material) to them without reading each gateway's terms.
* Not included: streaming, async tools, cross-machine shared ledger (swap `_load_state/_save` for Redis or a DB if you need one).
* GitHub disables scheduled workflows on public repos after 60 days without repo activity; the bot commit each run counts as activity.


## Better results for animations (and any code-heavy job)

Why the router used to pick `gpt-oss-120b` for everything: ratings came from model size only, and only
Codestral-type names counted as "coding". Now:

| Change | What it does |
|---|---|
| `MODEL_OVERRIDES` (in `freellm.py`) | Hand-written ratings for models that have no size in the name (Kimi, GLM, MiniMax, Gemini Pro/Flash, Mistral Medium/Large). Edit the list, pass `FreeLLM(overrides=[...])`, or set `FREELLM_OVERRIDES=overrides.json`. They are judgement calls, not benchmarks. |
| Non-text filter | Music, image/video generation, speech, safety classifiers, PII, realtime-audio and agent models are dropped from the registry and from old registry files on load. |
| `task="animation"` + `DEFAULT_TASK_ORDER` | Your preferred models are tried first (when usable today), then the normal ranking. Change with `FreeLLM(task_order={"animation": ["kimi", "gemini pro"]})` or per call `chat(..., prefer_models=[...])`. |
| `llm.compare(prompt, ["gemini 3.1 pro", "kimi", ...], out_dir=...)` | Runs one prompt on several named models, saves each reply/code file. CLI: `python freellm.py compare --models "..." --animation "topic"`. |
| `llm.build(prompt, check)` | Generate, run your checker, send the errors back, repeat. Switches model after 2 failures in a row. |
| `animation_kit.py` | The long professional animation brief, a bland-output detector, `make_animation()` (storyboard -> code -> check -> repair) for Manim, HTML canvas, moviepy and SVG. |

```python
from freellm import FreeLLM
from animation_kit import make_animation
res = make_animation(FreeLLM(), "How a transistor works", "manim", render="manim -ql {file}", out_dir="animation_out")
```

See `examples/animation_example.py`. Run `python freellm.py pick --task animation` to see the current order.
Commands: `python freellm.py compare ...`, `python freellm.py animate "topic" manim`.


### Remotion (React + SVG) apps

`make_animation(llm, topic, "remotion", duration_s=6, components=[...])` writes a Remotion prompt: `DynamicScene` component,
1280x720, frames = seconds x 30, 3 acts, 4+ SVG gradients, detailed bezier `<path>` art, constant micro-motion, deterministic
(no `Math.random`), imports limited to react / remotion / `./Illustrations`. `quality_report` rejects drafts that miss these.
`examples/remotion/Illustrations.tsx` is a starter art library (Germ, Bubble, Faucet, Water, CheckBadge, Sparkle: rendered and checked);
copy it to your project's `src/`. Add unDraw / Storyset / OpenMoji hands and people in the same pattern and list their names in `components=`.

`examples/remotion/People.tsx` is a poseable human rig (boy, girl, man, woman: face, hair, clothes, blinking, breathing, walking,
arm poses). LLMs cannot draw convincing people from scratch, so the prompt tells them to import `<Person>` and pose it
(`components="all"` documents every component to the model automatically). Both files type-check under `tsc --strict`.

### 6-30 second cartoon stories (Remotion)

New in `examples/remotion/` (copy all of it into your Remotion project; `Root.tsx`, `index.ts`, `People.tsx`, `World.tsx`, `Illustrations.tsx`):

| File | What it is |
|---|---|
| `People.tsx` | `<Person kind="boy\|girl\|man\|woman\|elder">` poseable characters; the elder has white hair, glasses, moustache and a walking stick, and a real walking cycle. |
| `World.tsx` | `<VillageWorld frame scroll>`: sky, sun, clouds, birds, hills, huts, trees, milestone, lamp post, road, in parallax layers (far = slow, near = fast). `<BanyanTree>` for a shady resting spot. |
| `Root.tsx` | The video length is a prop (`seconds`), so one project renders 6, 15 or 30 s. `useVideoConfig().durationInFrames` inside the scene is always the true length, so the 3 acts (0-33 %, 33-66 %, 66-100 %) land correctly. (Rendering a fixed 900-frame composition with `--frames=0-449` would NOT: the scene would still think it is 900 frames long.) |
| `SampleScene.tsx` | A hand-written reference answer: old man walks, slows down, rests under the banyan; captions per act. Copy to `src/DynamicScene.tsx` to test your setup. |
| `streamlit_snippet.py` | Duration slider (6-30 s), one-click generate + render + `st.video`. |

`make_animation(llm, topic, "remotion", duration_s=15, components="all", remotion_project="remotion-project")` also type-checks and renders still frames
(start / middle / end) of every draft inside your project, and sends real TypeScript / render errors back to the model.
Render the final video with `render_remotion_video(project, "out/video.mp4", seconds=15)`
(= `npx remotion render src/index.ts EducationalScene out/video.mp4 --props='{"seconds":15}'`).
Checked here: all `.tsx` files compile with `tsc --strict` against Remotion 4.0.547; the artwork was rendered with a separate SVG renderer.
NOT checked here: a render inside Remotion's own headless browser (this sandbox cannot download it), so run the sample scene once on your machine.

### From a short topic to a detailed, fact-checked step-by-step animation (the planner)

A one-line topic ("photosynthesis of a plant") gives a thin animation. `make_animation` now runs a small pipeline of LLM roles first:

1. **SCRIPTWRITER** (`task="planning"`, best reasoning model today) expands the topic into 4-10 *beats*: an ordered cause -> effect chain with
   concrete drawable visuals, motion, a caption, and the exact equation/label that must pop up in that beat.
2. **FACT-CHECKER** (a *different* model when one is available) corrects science/maths, order, timing gaps and vague visuals, and lists what it fixed
   (`plan.corrections`). Example it catches: "water + sunlight = food + carbon dioxide" -> "CO2 + H2O + light -> glucose + O2".
3. **Code writer** receives the beats with frame ranges, as a storyboard to implement.
4. **Coverage check**: every planned on-screen text must appear in the code; if a step was quietly dropped, the model is told which one and repairs it.

Your control points: `plan_animation(...)` returns a `Plan` you can print or edit (`plan.to_text()`), save (`plan.to_json()`), reload (`Plan.from_json`) and pass back
with `make_animation(plan=...)`, or pass your own text with `storyboard="..."`. `two_step=False` skips planning. `python animation_kit.py plan "photosynthesis" remotion 30`
prints just the plan. `examples/photosynthesis_plan.json` is a hand-written reference of what a good plan looks like.
This is a fixed pipeline of role-prompted calls (not an autonomous agent with tools), which keeps it predictable on free-tier quotas: 2 planning calls + the code rounds.
`examples/remotion/streamlit_snippet.py` shows the review-before-render screen.

### Gemini Pro and the free tier

Google's free tier does not include the Pro models (`gemini-3.1-pro-preview`: free tier "not available"; `gemini-2.5-pro` free limits were withdrawn),
yet `/models` lists them for every key. They therefore returned 429 (no quota, "limit: 0") or 404. Now: Gemini `-pro-` models are marked **not free**
(also fixed on old registry files at load time), the default model orders no longer start with them, and a 429 containing `limit: 0` blocks that model until the
next UTC midnight. Failure logs now include the gateway's own message, e.g. `failed gemini/x: HTTP 429: ...limit: 0...`.
Have billing enabled on your Google project? Use `FreeLLM(allow_paid=True)` and the Pro models come back (they sit last in the default order).

### "Why was model X never tried?" and slow models

- `python freellm.py blocked` (or `llm.blocked()`) lists every model/gateway the router is skipping right now, why, and until when (the ledger `.freellm_state.json` remembers earlier failures, e.g. a slow model that timed out an hour ago).
- Long code replies need more than 60 s: tasks `coding`, `planning` and `animation` now wait 180-300 s per model (override per call: `chat(..., timeout=400)`). A timeout is logged as `timed out after 300s ... model too slow`.
- HTTP 402 (payment required) now blocks only that model until midnight UTC, not the whole gateway (one paid-only Mistral model used to disable every Mistral model for the day).

## Live agent pipeline panel (VidyaChitra app)
`examples/vidyachitra/pipeline_ui.py` draws a mission-control panel at the bottom of the page: stages (Brief → Scriptwriter → Fact-checker → Teacher → Code-writer → Inspector → Render → Delivery), the active one glowing, per-model cards (shortlist, running with live timer, failed with the reason, selected), and a timeline of where the time went.
It is fed by `FreeLLM.listen(callback)` (thread-local events: `shortlist`, `try`, `ok`, `fail`) and by `plan_animation(..., on_stage=cb)`.
The script-writer output, fact-check, the storyboard the code-writer received (with a per-text coverage check) and code stats are shown in a "Mission report" under the panel.

## FastRouter credits (paid_gateways)
`FreeLLM(paid_gateways=["fastrouter"])` (default; env `FREELLM_PAID_GATEWAYS="a,b"`, empty = none) lets models of that gateway be used even though they are priced, because you hold free starting credits there. Credits are spent ONLY on models you list in the task order (`DEFAULT_TASK_ORDER` starts with Gemini 3.1 Pro / 2.5 Pro) or name with `model="..."`. Google's own free tier still skips its Pro models. When credits run out the gateway answers 402 and that model is skipped for the day.

### Where FastRouter credits are spent
Credits are used only by the code-writer (`animation` / `coding` tasks) and only for models matching `paid_models` (default `gemini`). The script-writer and fact-checker (`planning`) start with other models. Change with `FreeLLM(paid_tasks=[...], paid_models="regex")` or env `FREELLM_PAID_TASKS` / `FREELLM_PAID_MODELS`.
Instant failures (402/404/401...) no longer use up the `max_attempts` limit, so every other gateway still gets its turn; `max_seconds` (default 900) stops new models from starting after a long run of slow timeouts.

### Mistral, OpenRouter, attempts, script size
- Mistral Medium / Large / Magistral are treated as paid (they answer 402 "You need a subscription" on a free key); Mistral small / codestral stay available. `FREELLM_SKIP_GATEWAYS="mistral"` removes a gateway completely.
- Task orders now include OpenRouter free models (Nemotron Ultra, Gemma 4 31B, Nemotron 3 Nano, `openrouter/free`).
- `max_attempts` default is 10 (instant failures do not count); the script-writer prompt has word limits and `trim_plan()` enforces them.

### Timeouts
A model that times out is skipped for 3 hours (`FREELLM_TIMEOUT_COOLDOWN` seconds) instead of being retried on every request. Kimi sits late in the task orders. Test one model alone: `python freellm.py ask --model "kimi k3.1 pro" "Say hello"`.

### Fast fact-checker
The fact-checker uses its own task `factcheck` (fast 20B+ models first: gpt-oss-120b on Cerebras/Groq, Qwen 27-32B, Gemma 4 31B), a different model from the script-writer when possible, and falls back to the planning models. The Inspector is plain code (no LLM).
