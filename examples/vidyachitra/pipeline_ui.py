"""pipeline_ui.py - the live "agent pipeline" panel of VidyaChitra AI (spy-thriller look).

It shows, while the app works: which stage is running (glowing), how long each stage took, which free LLM was
shortlisted / is running / failed (and why) / was selected, and a timeline of where the time went.

Usage (app.py):
    pipe = Pipeline(topic, seconds)
    pipe.attach(st.empty())          # where to draw; call refresh() whenever something changes
    pipe.begin("script"); ...; pipe.end("script")
    with router.listen(pipe.on_llm_event): router.chat(...)     # model try/ok/fail events fill the cards
The object is a plain Python object, so it can live in st.session_state and be re-drawn (frozen) on later reruns.
Drawing uses an HTML iframe (st.components.v1.html) because it must tick every 200 ms without Streamlit reruns.
"""
from __future__ import annotations

import html
import time

STAGES = [
    ("brief", "🎯", "BRIEF", "Mission accepted"),
    ("script", "📝", "SCRIPTWRITER", "Turns your topic into detailed steps"),
    ("check", "🔎", "FACT-CHECKER", "A second AI verifies the science"),
    ("review", "🧑‍🏫", "TEACHER", "You approve or edit the steps"),
    ("code", "💻", "CODE-WRITER", "Writes the animation code"),
    ("inspect", "🛡️", "INSPECTOR", "Checks quality, asks for repairs"),
    ("render", "🎞️", "RENDER", "Remotion makes the MP4"),
    ("done", "🏁", "DELIVERY", "Video ready"),
]
LABEL = {"wait": "STANDING BY", "run": "RUNNING", "ok": "COMPLETE", "fail": "FAILED", "skip": "SKIPPED", "hold": "AWAITING YOU"}


def _e(x) -> str:
    return html.escape(str(x), quote=True)


def _fmt(sec: float) -> str:
    sec = max(0.0, float(sec))
    return f"{int(sec // 60)}m {sec % 60:04.1f}s" if sec >= 60 else f"{sec:.1f}s"


class Pipeline:
    def __init__(self, topic: str = "", seconds: int = 15, engine: str = "Remotion"):
        self.topic, self.seconds, self.engine = topic, seconds, engine
        self.stages = {k: dict(status="wait", acc=0.0, t0=None, rows=[]) for k, *_ in STAGES}
        self.cur: str | None = None
        self.t0 = time.time()
        self.t_end: float | None = None
        self.outcome = "run"                # run | hold | ok | fail
        self._slot = None

    # ---- drawing --------------------------------------------------------------------------------------------
    def attach(self, slot) -> "Pipeline":
        self._slot = slot
        return self

    def refresh(self) -> None:
        if self._slot is None:
            return
        import streamlit as st
        doc, height = self.to_html()
        with self._slot.container():
            if hasattr(st, "iframe"):                           # newer Streamlit
                st.iframe(doc, height=height)
            else:
                import streamlit.components.v1 as components
                components.html(doc, height=height, scrolling=True)

    # ---- stage control --------------------------------------------------------------------------------------
    def begin(self, key: str, note: str | None = None) -> None:
        if self.cur and self.cur != key and self.stages[self.cur]["status"] == "run":
            self._pause(self.cur)
        s = self.stages[key]
        s["status"], s["t0"] = "run", time.time()
        self.cur = key
        self.outcome = "run"
        if note:
            self.note(key, note)
        self.refresh()

    def _pause(self, key: str) -> None:
        s = self.stages[key]
        if s["t0"]:
            s["acc"] += time.time() - s["t0"]
            s["t0"] = None

    def end(self, key: str, ok: bool = True, note: str | None = None, status: str | None = None) -> None:
        s = self.stages[key]
        self._pause(key)
        s["status"] = status or ("ok" if ok else "fail")
        if note:
            self.note(key, note, bad=not ok)
        if self.cur == key:
            self.cur = None
        self.refresh()

    def skip(self, key: str, note: str | None = None) -> None:
        self.end(key, status="skip", note=note)

    def hold(self, key: str = "review", note: str | None = None) -> None:
        self.stages[key]["status"] = "hold"
        self.outcome = "hold"
        if note:
            self.note(key, note)
        self.refresh()

    def finish(self, ok: bool, note: str | None = None) -> None:
        for k, s in self.stages.items():
            if s["status"] == "run":
                self._pause(k)
                s["status"] = "ok" if ok else "fail"
        self.t_end = time.time()
        self.outcome = "ok" if ok else "fail"
        self.stages["done"]["status"] = "ok" if ok else "fail"
        if note:
            self.note("done", note, bad=not ok)
        self.cur = None
        self.refresh()

    # ---- rows (what the cards list) -------------------------------------------------------------------------
    def note(self, key: str, text: str, bad: bool = False) -> None:
        self.stages[key]["rows"].append(dict(kind="note", text=str(text), bad=bad))

    def check(self, key: str, items: list[tuple[bool, str]]) -> None:
        self.stages[key]["rows"].append(dict(kind="check", items=[(bool(ok), str(t)) for ok, t in items]))
        self.refresh()

    def on_llm_event(self, ev: dict) -> None:
        """Callback for FreeLLM.listen(): fills the card of the stage that is running right now."""
        key = self.cur or "script"
        rows = self.stages[key]["rows"]
        kind = ev.get("kind")
        if kind == "shortlist":
            rows.append(dict(kind="note", text="Shortlist → " + ("  ›  ".join(ev.get("models", [])[:4]) or "(none)")))
        elif kind == "try":
            rows.append(dict(kind="model", uid=ev["uid"], status="run", t0=ev["t"], t1=None, detail="working..."))
        elif kind in ("ok", "fail"):
            for r in reversed(rows):
                if r.get("kind") == "model" and r["uid"] == ev["uid"] and r["status"] == "run":
                    r["status"], r["t1"] = kind, ev["t"]
                    cut = ev.get("finish_reason") in ("length", "max_tokens", "MAX_TOKENS")
                    r["detail"] = ((f"{ev.get('chars', 0):,} characters returned" + (" · CUT OFF by the output limit" if cut else ""))
                                   if kind == "ok" else str(ev.get("error", "failed"))[:160])
                    r["cut"] = cut
                    break
        self.refresh()

    # ---- HTML -----------------------------------------------------------------------------------------------
    def total_elapsed(self) -> float:
        return (self.t_end or time.time()) - self.t0

    def selected_models(self) -> dict:
        """{stage: model that finally answered} - for captions."""
        out = {}
        for k, s in self.stages.items():
            oks = [r["uid"] for r in s["rows"] if r.get("kind") == "model" and r["status"] == "ok"]
            if oks:
                out[k] = oks[-1]
        return out

    def to_html(self) -> tuple[str, int]:
        now = time.time()
        running = self.outcome == "run"
        badge = {"run": ("MISSION IN PROGRESS", "run"), "hold": ("AWAITING YOUR APPROVAL", "hold"),
                 "ok": ("MISSION ACCOMPLISHED", "ok"), "fail": ("MISSION FAILED", "fail")}[self.outcome]
        nodes = []
        for i, (key, icon, name, sub) in enumerate(STAGES):
            s = self.stages[key]
            st = s["status"]
            tick = (f'<span class="tick" data-acc="{s["acc"] * 1000:.0f}" data-start="{s["t0"] * 1000:.0f}">{_fmt(s["acc"] + now - s["t0"])}</span>'
                    if s["t0"] else f'<span>{_fmt(s["acc"]) if s["acc"] else "—"}</span>')
            nodes.append(f'''<div class="node {st}"><div class="ring"><div class="ico">{icon}</div>
<div class="mark">{"✓" if st == "ok" else "✕" if st == "fail" else ""}</div></div>
<div class="nm">{name}</div><div class="stt">{LABEL[st]}</div><div class="tm">{tick}</div><div class="sb">{_e(sub)}</div></div>''')
            if i < len(STAGES) - 1:
                nxt = STAGES[i + 1][0]
                live = st == "ok" and self.stages[nxt]["status"] in ("run", "hold")
                lit = st in ("ok", "skip")
                nodes.append(f'<div class="wire {"lit" if lit else ""} {"live" if live else ""}"><i></i></div>')

        total = sum(s["acc"] + ((now - s["t0"]) if s["t0"] else 0) for s in self.stages.values()) or 1
        segs = []
        for key, icon, name, _ in STAGES:
            s = self.stages[key]
            d = s["acc"] + ((now - s["t0"]) if s["t0"] else 0)
            if d >= 0.05:
                segs.append(f'<div class="seg {s["status"]}" style="flex:{max(d / total, 0.04):.3f}" title="{name} {_fmt(d)}">{icon} {name.title()} · {_fmt(d)}</div>')
        timeline = "".join(segs) or '<div class="seg wait" style="flex:1">timeline starts when the first agent starts</div>'

        cards, nrows = [], 0
        for key, icon, name, sub in reversed(STAGES):
            s = self.stages[key]
            if not s["rows"]:
                continue
            rows = []
            for r in s["rows"]:
                nrows += 1
                if r["kind"] == "note":
                    rows.append(f'<div class="row note {"bad" if r.get("bad") else ""}">▸ {_e(r["text"])}</div>')
                elif r["kind"] == "check":
                    rows.append("".join(f'<div class="row chk {"good" if ok else "bad"}">{"✔" if ok else "✘"} {_e(t)}</div>' for ok, t in r["items"]))
                    nrows += len(r["items"])
                else:
                    if r["status"] == "run":
                        t = f'<span class="tick" data-acc="0" data-start="{r["t0"] * 1000:.0f}">{_fmt(now - r["t0"])}</span>'
                    else:
                        t = _fmt(r["t1"] - r["t0"])
                    icon_m = {"run": '<b class="spin"></b>', "ok": "✔ SELECTED", "fail": "✘ FAILED"}[r["status"]]
                    rows.append(f'<div class="row mdl {r["status"]}{" cut" if r.get("cut") else ""}"><span class="who">{_e(r["uid"])}</span>'
                                f'<span class="st">{icon_m}</span><span class="tt">{t}</span><span class="dt">{_e(r["detail"])}</span></div>')
            cards.append(f'<div class="card {s["status"]}"><div class="ct">{icon} {name} <em>{LABEL[s["status"]]}</em></div>{"".join(rows)}</div>')
        dossier = "".join(cards) or '<div class="card"><div class="row note">▸ No agent has been deployed yet.</div></div>'

        tot = (f'<span class="tick" data-acc="{(now - self.t0) * 1000:.0f}" data-start="{now * 1000:.0f}">{_fmt(now - self.t0)}</span>'
               if running else f"<span>{_fmt(self.total_elapsed())}</span>")
        topic = _e(self.topic[:140]) or "—"
        doc = f"""<!doctype html><html><head><meta charset="utf-8"><style>{_CSS}</style></head><body>
<div class="hud"><div class="top"><div><div class="k">MISSION BRIEFING · CLASSIFIED</div>
<div class="m">{topic}</div><div class="k">TARGET: {self.seconds}s lesson video · ENGINE: {_e(self.engine)} · Your mission, should you choose to accept it…</div></div>
<div class="right"><div class="badge {badge[1]}">{badge[0]}</div><div class="clock">⏱ {tot}</div></div></div>
<div class="pipe">{"".join(nodes)}</div>
<div class="k tl">TIMELINE · where the time went</div><div class="timeline">{timeline}</div>
<div class="k tl">AGENT DOSSIERS · latest first</div>{dossier}</div>
<script>const OFF=Date.now()-{now * 1000:.0f};
const f=s=>s>=60?Math.floor(s/60)+'m '+(s%60).toFixed(1).padStart(4,'0')+'s':s.toFixed(1)+'s';
setInterval(()=>document.querySelectorAll('.tick').forEach(e=>{{const st=+e.dataset.start,a=+e.dataset.acc||0;
if(st)e.textContent=f((a+(Date.now()-OFF-st))/1000);}}),200);</script></body></html>"""
        return doc, int(min(980, 390 + 78 * len(cards) + 25 * nrows))


_CSS = """
*{box-sizing:border-box}body{margin:0;background:#07080c;color:#d7dbe6;font-family:'Courier New',ui-monospace,monospace;font-size:13px}
.hud{padding:14px;border:1px solid #2a0d10;border-radius:10px;background:
 repeating-linear-gradient(0deg,rgba(255,255,255,.025) 0 1px,transparent 1px 3px),radial-gradient(1200px 300px at 10% -20%,#2a0a0e,#07080c 60%)}
.top{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}.k{color:#7b8194;font-size:11px;letter-spacing:.14em;text-transform:uppercase}
.m{font-size:19px;font-weight:700;color:#fff;margin:3px 0;letter-spacing:.02em}.right{text-align:right}
.badge{display:inline-block;padding:4px 10px;border:1px solid;border-radius:4px;font-weight:700;letter-spacing:.12em;font-size:12px}
.badge.run{color:#ffb020;border-color:#ffb020;animation:blink 1.2s infinite}.badge.hold{color:#ffb020;border-color:#ffb020;animation:blink .8s infinite}
.badge.ok{color:#3dff7a;border-color:#3dff7a;box-shadow:0 0 12px #3dff7a55}.badge.fail{color:#ff2b2b;border-color:#ff2b2b;box-shadow:0 0 12px #ff2b2b55}
.clock{font-size:24px;color:#ff4a4a;font-weight:700;margin-top:6px;text-shadow:0 0 10px #ff2b2b66}
.pipe{display:flex;align-items:flex-start;margin:16px 0 8px;overflow-x:auto;padding:4px 0 8px}
.node{flex:0 0 96px;text-align:center}.ring{position:relative;width:58px;height:58px;margin:0 auto;border-radius:50%;border:2px solid #333846;display:flex;align-items:center;justify-content:center;background:#0d0f15}
.ico{font-size:24px;filter:grayscale(1) opacity(.55)}.mark{position:absolute;right:-4px;bottom:-4px;width:20px;height:20px;border-radius:50%;font-size:12px;line-height:20px;font-weight:700;color:#000}
.nm{margin-top:6px;font-size:11px;font-weight:700;letter-spacing:.08em;color:#aab0c0}.stt{font-size:9px;letter-spacing:.1em;color:#5b6070;margin-top:1px}
.tm{font-size:12px;color:#d7dbe6;margin-top:2px}.sb{font-size:9px;color:#5b6070;margin-top:2px;line-height:1.25;padding:0 4px}
.node.run .ring{border-color:#ff2b2b;box-shadow:0 0 0 4px #ff2b2b22,0 0 22px #ff2b2b;animation:pulse 1.1s infinite}.node.run .ico{filter:none}.node.run .nm,.node.run .stt{color:#ff6b6b}
.node.hold .ring{border-color:#ffb020;box-shadow:0 0 22px #ffb02088;animation:pulse 1.6s infinite}.node.hold .ico{filter:none}.node.hold .nm,.node.hold .stt{color:#ffb020}
.node.ok .ring{border-color:#3dff7a;box-shadow:0 0 12px #3dff7a44}.node.ok .ico{filter:none}.node.ok .mark{background:#3dff7a}.node.ok .stt{color:#3dff7a}
.node.fail .ring{border-color:#ff2b2b;animation:shake .4s 2}.node.fail .mark{background:#ff2b2b;color:#fff}.node.fail .stt,.node.fail .nm{color:#ff2b2b}
.node.skip .ring{border-style:dashed}.node.skip{opacity:.55}
.wire{flex:1 0 16px;height:2px;margin-top:29px;background:#262a36;position:relative;min-width:16px}.wire.lit{background:#3dff7a88}
.wire.live{background:linear-gradient(90deg,#3dff7a88,#ff2b2b)}.wire.live i{position:absolute;top:-4px;left:0;width:10px;height:10px;border-radius:50%;background:#ffd24a;box-shadow:0 0 12px 4px #ff8a00;animation:fuse 1s linear infinite}
.tl{margin:12px 0 5px}.timeline{display:flex;gap:2px;height:26px}
.seg{overflow:hidden;white-space:nowrap;text-overflow:ellipsis;font-size:10px;line-height:26px;padding:0 6px;border-radius:3px;background:#1a1d27;color:#aab0c0;min-width:0}
.seg.ok{background:#0f3a1f;color:#3dff7a}.seg.run{background:#4a1015;color:#ff8a8a}.seg.fail{background:#5a0f12;color:#fff}.seg.hold{background:#4a3410;color:#ffb020}
.card{border:1px solid #232733;border-left:3px solid #333846;border-radius:6px;background:#0d0f15;margin:6px 0;padding:8px 10px}
.card.run{border-left-color:#ff2b2b;box-shadow:0 0 14px #ff2b2b22}.card.ok{border-left-color:#3dff7a}.card.fail{border-left-color:#ff2b2b}.card.hold{border-left-color:#ffb020}
.ct{font-weight:700;letter-spacing:.08em;color:#fff;margin-bottom:5px}.ct em{font-style:normal;font-size:10px;color:#7b8194;margin-left:8px}
.row{padding:2px 0;color:#aab0c0;word-break:break-word}.row.bad{color:#ff7b7b}.row.good{color:#3dff7a}.row.note{color:#8d93a6}
.row.mdl{display:grid;grid-template-columns:minmax(150px,1.3fr) 110px 80px 3fr;gap:8px;align-items:center}.who{color:#e8ebf5;font-weight:700}
.row.run .st{color:#ffb020}.row.ok .st{color:#3dff7a}.row.fail .st{color:#ff2b2b}.dt{color:#7b8194;font-size:12px}.row.cut .dt{color:#ffb020}.row.fail .dt{color:#ff8a8a}
.spin{display:inline-block;width:12px;height:12px;border:2px solid #ffb02055;border-top-color:#ffb020;border-radius:50%;animation:rot .8s linear infinite}
@keyframes pulse{50%{box-shadow:0 0 0 7px #ff2b2b11,0 0 30px #ff2b2b}}@keyframes blink{50%{opacity:.45}}@keyframes rot{to{transform:rotate(360deg)}}
@keyframes fuse{from{left:0}to{left:calc(100% - 10px)}}@keyframes shake{25%{transform:translateX(-3px)}75%{transform:translateX(3px)}}
@media(max-width:640px){.row.mdl{grid-template-columns:1fr 1fr}.dt{grid-column:1/-1}}
"""
