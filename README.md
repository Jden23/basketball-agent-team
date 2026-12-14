# Basketball Agent Team

A small basketball game where AI agents play on their own. Two teams (Red and Blue) each have a Coach and five Players (PG, SG, SF, PF, C). Each player uses an NVIDIA LLM to choose its move. The coach reviews the plays after each quarter and gives the team a tip that the players remember.

## What it does

- **Game rules** (`court.py`): 4 quarters, 8 turns each. The ball holder can shoot, drive, or pass.
- **Players** (`agents.py`): use LangChain + NVIDIA NIM with JSON output. If the LLM fails or gives an illegal move, a simple rule is used so the game keeps going.
- **Memory**: each player remembers its last 10 plays and coach tips.
- **Coach**: after each quarter, writes one short tactical tip for its team.
- **Tests** (`tests/`): check the game rules.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then put your NVIDIA API key in .env
```

Get a free key at https://build.nvidia.com/. Never commit `.env`.

## Run

**Web page (easiest):**

```bash
streamlit run app.py
```

Then open http://localhost:8501 in your browser and click **Play game**.

**Terminal:**

```bash
python main.py --mock            # no API key needed
python main.py --seed 7          # real NVIDIA LLM players
```

## Test

```bash
python -m pytest -v
```

## What this project uses from the NVIDIA course

| Course topic | Where it's used |
|---|---|
| Calling an NVIDIA model with LangChain (NIM, ChatNVIDIA) | `make_llm` in `main.py` |
| Prompt templates | the prompts in `agents.py` |
| LCEL chains (`prompt \| llm \| parser`) | `choose_action` and `review_quarter` in `agents.py` |
| Structured output with Pydantic | `MoveDecision` model in `agents.py` |
| Few-shot prompting | `FEW_SHOT` examples in `agents.py` |

Not used yet: tool calling and agents from the course, and chain-of-thought.

## Video demo

<!-- Add your video link here -->
Video: _coming soon_

## Project structure

```
app.py          Streamlit web page
court.py        game rules
agents.py       players, memory, coach
main.py         runs the game
tests/          tests for the rules
```
