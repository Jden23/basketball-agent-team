"""Streamlit web page for the basketball agent team.

Run it with:
    streamlit run app.py
Then open the link it shows (usually http://localhost:8501).
"""

import os

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from court_view import build_frames, build_page
from main import make_llm, play

load_dotenv()


def get_api_key() -> str | None:
    """Read the key from Streamlit secrets (online) or from .env (on your computer)."""
    try:
        if "NVIDIA_API_KEY" in st.secrets:
            return st.secrets["NVIDIA_API_KEY"]
    except Exception:
        pass
    return os.getenv("NVIDIA_API_KEY")


st.set_page_config(page_title="Basketball Agent Team", page_icon="🏀", layout="wide")
st.title("🏀 Basketball Agent Team")
st.write(
    "Two AI teams play a game on their own. Each player chooses its move, "
    "and the coach gives a tip after each quarter. Watch the game on the court below."
)

with st.sidebar:
    st.header("Settings")
    api_key = get_api_key()
    has_key = bool(api_key)
    use_ai = st.checkbox("Use NVIDIA AI players", value=has_key, disabled=not has_key)
    if not has_key:
        st.warning("No NVIDIA_API_KEY found. The game will use simple rules.")
    run = st.button("▶ Play game", type="primary", use_container_width=True)

if run:
    raw: list[dict] = []
    state = {"quarter": 1}

    def log(line: str) -> None:
        # coach tips come through here, like "  [Red coach] Pass more..."
        text = line.strip()
        if text.startswith("[") and "coach]" in text:
            raw.append({"type": "tip", "text": text})

    def on_update(game, team, holder, action, result):
        raw.append({
            "type": "move",
            "team": team,
            "holder": holder,
            "action": action,
            "result": result,
            "post_team": game.possession,
            "post_holder": game.holder,
            "score": dict(game.score),
            "quarter": state["quarter"],
        })
        state["quarter"] = game.quarter

    llm = make_llm(os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b"), api_key) if use_ai else None

    with st.spinner("Playing the game... (AI players can take a few minutes)" if use_ai else "Playing the game..."):
        game = play(None, llm, log=log, on_update=on_update, delay=0.0)

    final_text = f"Final score: Red {game.score['Red']} - Blue {game.score['Blue']}"
    frames = build_frames(raw, final_text)
    page = build_page(frames)
    if hasattr(st, "iframe"):
        st.iframe(page, height=470)
    else:
        components.html(page, height=470, scrolling=False)
else:
    st.info("Click **▶ Play game** in the sidebar to start. The game plays out on the court once it's ready.")
