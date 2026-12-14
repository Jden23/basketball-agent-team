"""Streamlit web page for the basketball agent team.

Run it with:
    streamlit run app.py
Then open the link it shows (usually http://localhost:8501).
"""

import os

import streamlit as st
from dotenv import load_dotenv

from court_view import court_svg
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
    "and the coach gives a tip after each quarter."
)

with st.sidebar:
    st.header("Settings")
    seed = st.number_input("Random seed", min_value=0, value=7, step=1)
    api_key = get_api_key()
    has_key = bool(api_key)
    use_ai = st.checkbox("Use NVIDIA AI players", value=has_key, disabled=not has_key)
    if not has_key:
        st.warning("No NVIDIA_API_KEY found. The game will use simple rules.")
    run = st.button("▶ Play game", type="primary", use_container_width=True)

if run:
    lines: list[str] = []
    llm = make_llm(os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b"), api_key) if use_ai else None

    col_red, col_blue = st.columns(2)
    score_red = col_red.empty()
    score_blue = col_blue.empty()
    court_box = st.empty()
    st.subheader("Play by play (live)")
    play_box = st.empty()

    def show_score(game, team, holder, action, result):
        score_red.metric("Red", game.score["Red"])
        score_blue.metric("Blue", game.score["Blue"])
        court_box.markdown(court_svg(team, holder, action, result), unsafe_allow_html=True)

    def add_line(line: str):
        lines.append(line)
        play_box.code("\n".join(lines), language="text")

    # Slow down the simple-rule game so you can watch it; the AI game is slow on its own.
    delay = 0.0 if use_ai else 1.0
    play(int(seed), llm, log=add_line, on_update=show_score, delay=delay)
else:
    st.info("Click **Play game** in the sidebar to start.")
