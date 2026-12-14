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

def show_court(box, events: list[dict], final_text: str | None, start_at: int) -> int:
    """Draw the court with every move so far. Returns how many frames are now on the page."""
    frames = build_frames(events, final_text)
    page = build_page(frames, start_at=start_at)
    with box.container():
        if hasattr(st, "iframe"):
            st.iframe(page, height=470)
        else:
            components.html(page, height=470, scrolling=False)
    return len(frames)


if run:
    raw: list[dict] = []
    state = {"quarter": 1}
    result: dict = {}

    def log(line: str) -> None:
        # coach tips come through here, like "  [Red coach] Pass more..."
        text = line.strip()
        if text.startswith("[") and "coach]" in text:
            raw.append({"type": "tip", "text": text})

    def on_update(game, team, holder, action, result_text, zone="top_key", source="rules"):
        raw.append({
            "type": "move",
            "team": team,
            "holder": holder,
            "action": action,
            "zone": zone,
            "source": source,
            "result": result_text,
            "post_team": game.possession,
            "post_holder": game.holder,
            "score": dict(game.score),
            "quarter": state["quarter"],
        })
        state["quarter"] = game.quarter

    llm = make_llm(os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b"), api_key) if use_ai else None

    def worker():
        try:
            result["game"] = play(None, llm, log=log, on_update=on_update, delay=0.0)
        except Exception as e:  # show the error on the page
            result["error"] = str(e)

    import threading
    import time

    st.info("🏀 Game starting! Watch the court below. The first move can take a few seconds.")
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()

    court_box = st.empty()
    shown = 0
    last_count = -1
    # Refresh the court every time a new move arrives, while the game is still going.
    while thread.is_alive():
        if len(raw) != last_count:
            last_count = len(raw)
            shown = show_court(court_box, list(raw), None, start_at=shown)
        time.sleep(0.5)
    thread.join()

    if "error" in result:
        st.error(f"Something went wrong: {result['error']}")
    else:
        game = result["game"]
        final_text = f"Final score: Red {game.score['Red']} - Blue {game.score['Blue']}"
        show_court(court_box, list(raw), final_text, start_at=shown)
        st.success(final_text)
else:
    st.info("Click **▶ Play game** in the sidebar to start. The moves appear on the court as they happen.")
