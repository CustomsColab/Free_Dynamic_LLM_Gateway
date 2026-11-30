"""Paste-ready: generate a lively, detailed teaching animation with the best free model available today.
Needs freellm.py + animation_kit.py next to this file."""
from freellm import FreeLLM
from animation_kit import make_animation

llm = FreeLLM(verbose=True)

# 1) One call: storyboard -> code -> check -> auto-repair. Files land in animation_out/ (scene.py, storyboard.md, build_log.txt)
result = make_animation(
    llm,
    topic="How a transistor works",          # <- your topic
    library="manim",                          # manim | canvas | moviepy | svg
    audience="Class 12 physics students",
    duration_s=90,
    language="English",
    extra="Use real-world analogies (water tap) and finish with a quiz question.",
    out_dir="animation_out",
    render="manim -ql {file}",                # OPTIONAL: really render each draft; real errors go back to the model
    max_rounds=4,
)
print("clean" if result.ok else "last draft still has issues:\n" + result.feedback)
print("models used:", result.models)
open("scene.py", "w").write(result.code)       # then:  manim -qh scene.py Main

# 2) Don't know which model is best? Run the SAME brief on several and watch each video:
#    python freellm.py compare --models "gemini 3.1 pro, kimi, mistral medium, nemotron ultra" --animation "How a transistor works"
#    -> compare_out/01_..py, 02_..py ... render each one and keep the winner, then put it first:
#    llm = FreeLLM(task_order={"animation": ["kimi", "gemini 3.1 pro"]})
