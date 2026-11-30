"""Streamlit UI: short topic -> detailed fact-checked steps -> you review/edit -> video.
Put freellm.py and animation_kit.py next to app.py.
Remotion project layout (copy from examples/remotion/): src/Root.tsx, src/index.ts, src/People.tsx, src/World.tsx, src/Illustrations.tsx"""
import os
import streamlit as st
from freellm import FreeLLM
from animation_kit import plan_animation, make_animation, render_remotion_video

PROJECT = os.getenv("REMOTION_PROJECT", "remotion-project")      # folder that holds package.json + src/
llm = FreeLLM()

topic = st.text_area("What should the video teach? (a short sentence is enough)", "Photosynthesis of a plant")
seconds = st.slider("Video length (seconds)", min_value=6, max_value=30, value=15, step=3)

# ---- Step 1: the AI writes detailed steps (scriptwriter model) and a second model fact-checks them -----------------
if st.button("1) Plan the steps"):
    with st.spinner("Writing the step-by-step plan and fact-checking it..."):
        plan = plan_animation(llm, topic, "remotion", duration_s=seconds, audience="school students", components="all")
    st.session_state.plan = plan
    st.session_state.plan_text = plan.to_text(seconds)

# ---- Step 2: YOU can read and edit the steps before any code is written ---------------------------------------------
if "plan" in st.session_state:
    plan = st.session_state.plan
    if plan.corrections:
        st.info("Fact-checker fixed: " + "; ".join(plan.corrections))
    st.caption(f"Plan by: {', '.join(plan.models)}")
    edited = st.text_area("Review / edit the steps (each beat = one thing the student sees)",
                          value=st.session_state.plan_text, height=420)

    if st.button("2) Make the video from these steps"):
        same = edited == st.session_state.plan_text
        with st.spinner("Writing the animation code (each draft is checked and repaired)..."):
            res = make_animation(
                llm, topic, "remotion", duration_s=seconds, audience="school students", components="all",
                plan=plan if same else None,                     # unchanged plan: also verifies every planned text reached the code
                storyboard=None if same else edited,             # edited text is used as-is
                remotion_project=PROJECT, out_dir="animation_out", max_rounds=4,
            )
        os.makedirs(f"{PROJECT}/src", exist_ok=True)
        open(f"{PROJECT}/src/DynamicScene.tsx", "w").write(res.code)
        st.caption(f"Code by: {', '.join(dict.fromkeys(res.models))} | rounds: {res.rounds} | "
                   f"{'clean' if res.ok else 'last draft still has issues'}")
        if not res.ok:
            st.warning(res.feedback[-800:])
        with st.spinner(f"Rendering {seconds}s video..."):
            ok, msg = render_remotion_video(PROJECT, "out/video.mp4", seconds=seconds)
        st.video(f"{PROJECT}/out/video.mp4") if ok else st.error(msg)
