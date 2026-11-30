"""Remotion (React + SVG) scenes: detailed prompt + art library + auto-repair.
Copy examples/remotion/Illustrations.tsx AND People.tsx into your Remotion project's src/ folder first."""
from freellm import FreeLLM
from animation_kit import make_animation, build_animation_prompt, system_prompt

llm = FreeLLM(verbose=True)

# A) Whole pipeline (storyboard -> code -> checks -> repair). 6 s clip = 180 frames at 30 fps, 1280x720.
res = make_animation(
    llm, "Show handwashing: soap, scrubbing, rinsing, germs washed away", "remotion",
    audience="rural school students", duration_s=6, language="English",
    components="all",       # Person (boy/girl/man/woman) + Germ, Bubble, Faucet, Water, CheckBadge, Sparkle; or pass a list
    out_dir="animation_out", max_rounds=4,
)
open("src/DynamicScene.tsx", "w").write(res.code)
print("clean" if res.ok else res.feedback, res.models)

# B) Keep your own app.py flow and just swap in the better prompts:
SYSTEM = system_prompt("remotion")
PROMPT = build_animation_prompt("Show handwashing with germs", "remotion", duration_s=6,
                                audience="rural school students", components=["Germ", "Bubble", "Faucet", "Water"])
# text = llm.chat([{"role":"system","content":SYSTEM},{"role":"user","content":PROMPT}], task="animation", max_tokens=16000).text
