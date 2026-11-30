# 🎬 VidyaChitra AI — विद्याचित्र · "Knowledge in Motion"

An educational vector-video generator for rural classrooms. A teacher types a science, maths or awareness topic in plain language. The best available **free** AI model (picked by `freellm.py` across Groq, Cerebras, Gemini, OpenRouter, NVIDIA, Mistral and others) writes a React + SVG animation, and [Remotion](https://www.remotion.dev/) renders it into a small 720p MP4 that you can share on WhatsApp.

*Developed by K M Ramyasri, TGT — Suthukeny High School.*

## Features
- **Short topic → detailed steps → MP4**: one line like "Photosynthesis of a plant" is expanded by an AI **script-writer** into step-by-step scenes, **fact-checked by a second AI**, shown to the teacher to edit, then turned into code. 1280×720, 30 fps, **6–30 second** lessons.
- **Live agent pipeline** (bottom of the page, spy-thriller look): shows each stage, which free model is shortlisted / running / failed (and why) / selected, live timers, a timeline, and the script-writer output, the storyboard sent to the code-writer and a coverage check.
- **Ready-made art**: human characters (boy, girl, man, woman, elder), a village world and science illustrations the AI can reuse.
- **Choose the models**: Advanced expander lets the teacher pin a model for the script-writer and for the code-writer (falls back automatically).
- **Classroom presets**: subject, class level (3–5 / 6–8 / 9–10), and label language (English, English + Tamil, English + Hindi).
- **Free models only, with automatic failover**: `freellm.py` ranks free models for coding, records which gateways or models have used today's limit, and moves on to the next one. The sidebar shows each gateway's status today.
- **Self-repairing generation**: if the AI's code fails to compile or render, the error goes back to the AI (up to 3 repairs), and plain drafts or missing planned labels get an improvement round. The last repair goes to a *different* free model.
- **Reasoning-model friendly**: `<think>` blocks and stray text are removed before the code is used.
- **Edit & Re-render**: teachers can fix a label, colour or timing in the code and re-render without calling the AI again.
- **Session gallery**: the last 5 videos stay available to download.
- **Safe for multiple users**: each request renders in its own job folder, so two teachers generating at once never overwrite each other. Old job folders are removed after an hour.

## Project structure
```
vidyachitra-ai/
├── app.py                     # Streamlit UI, validation, Remotion runner
├── freellm.py                 # Quota-aware router over many free LLM gateways
├── animation_kit.py           # Prompts, script-writer/fact-checker planner, quality checks
├── pipeline_ui.py             # Live agent-pipeline panel
├── requirements.txt           # Python deps
├── packages.txt               # apt packages for Streamlit Cloud (Node, FFmpeg, Chromium)
├── package.json               # Remotion + React (pinned versions)
├── remotion.config.ts         # Remotion CLI config
├── tsconfig.json
├── Dockerfile                 # Hugging Face Spaces (Docker) / Render / lab server
├── .streamlit/
│   ├── config.toml            # dark theme
│   └── secrets.toml.example
└── src/
    ├── index.ts               # Remotion entry
    ├── Root.tsx               # Composition: EducationalScene, 1280x720, 30fps, length from the `seconds` prop
    ├── People.tsx             # Person: boy / girl / man / woman / elder, poses, walking
    ├── World.tsx              # Village world: sky, hills, banyan tree, road
    ├── Illustrations.tsx      # Germ, Bubble, Faucet, Water, CheckBadge, Sparkle
    └── DynamicScene.tsx       # Starter scene (template; generated scenes go to jobs/<id>/)
```

## Run locally (school lab computer)
Requirements: Python 3.10+, Node.js 18+, and Chrome or Chromium. FFmpeg is bundled with Remotion.
```bash
npm install
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # then edit the values
streamlit run app.py
```
To preview the starter scene in Remotion Studio: `npm run studio`.

## Deploy
### Streamlit Community Cloud
1. Push this folder to a GitHub repo, for example `vidyachitra-ai`.
2. On share.streamlit.io, choose **New app**, pick the repo, and set the main file to `app.py`.
3. Under **App settings → Secrets**, paste the free API keys you have (see `.streamlit/secrets.toml.example`). At least one is needed, for example:
   ```toml
   GROQ_API_KEY = "gsk_..."
   CEREBRAS_API_KEY = "csk-..."
   GEMINI_API_KEY = "AIza..."
   OPENROUTER_API_KEY = "sk-or-..."
   ```
4. `packages.txt` installs Node, FFmpeg and Chromium. The first boot runs `npm install`, which takes a few minutes.

> Streamlit Cloud's Debian `nodejs` package is Node 18, which Remotion 4 supports. The free tier has about 1 GB of RAM, so renders take roughly 30–60 seconds. For heavier use, deploy with Docker.

### Hugging Face Spaces (Docker SDK), Render, or Railway
Create a **Docker** Space and push this repo. The `Dockerfile` serves on port 7860. Add your free gateway keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, ...) as Space secrets.

## Configuration
| Variable | Purpose |
|---|---|
| `GROQ_API_KEY`, `CEREBRAS_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `NVIDIA_API_KEY`, `MISTRAL_API_KEY`, `TOGETHER_API_KEY`, `FIREWORKS_API_KEY` | One key per free gateway. Each extra key adds more free videos per day. |
| `FREELLM_REGISTRY_URL` | Optional raw GitHub URL of a live `registry/models.json`. Without it, the router uses its built-in seed list. |
| `CUSTOM_LLM_BASE_URL`, `CUSTOM_LLM_API_KEY`, `CUSTOM_LLM_MODELS` | Optional: add your own Free_Dynamic_LLM_Gateway (or any OpenAI-compatible endpoint) to the pool. |
| `REMOTION_BROWSER_EXECUTABLE` | Path to Chrome/Chromium (auto-detected) |

In the sidebar, teachers can choose **Best coder** (the default), **Strongest reasoning** or **Fastest**, and set a minimum model size.

Check the router from a terminal: `python freellm.py status` or `python freellm.py pick --task coding`.

## Notes for teachers
- The animation is written by an AI model. **Check every label and fact before showing it in class**, and use the Edit tab to fix mistakes.
- Generated code runs only inside the headless browser that renders the video. The app rejects scenes that import anything other than `react`, `remotion` and the local art files (`./People`, `./World`, `./Illustrations`), or that load external URLs.

## License
Open educational tool, free for schools to use and adapt.

## Using the app
1. Type one short sentence, pick the video length (6–30 s).
2. **Generate Video** → the script-writer and fact-checker run (watch the pipeline at the bottom).
3. Read and edit the steps, then **Make the video from these steps**.
4. Check every fact, then download the MP4.
## FastRouter credits (paid_gateways)
`FreeLLM(paid_gateways=["fastrouter"])` (default; env `FREELLM_PAID_GATEWAYS="a,b"`, empty = none) lets models of that gateway be used even though they are priced, because you hold free starting credits there. Credits are spent ONLY on models you list in the task order (`DEFAULT_TASK_ORDER` starts with Gemini 3.1 Pro / 2.5 Pro) or name with `model="..."`. Google's own free tier still skips its Pro models. When credits run out the gateway answers 402 and that model is skipped for the day.
