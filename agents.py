"""AI agents for the basketball team: one Coach and five Players per team.

Each player uses an NVIDIA LLM (through LangChain) to pick its action.
The answer must be JSON that matches the MoveDecision model (Pydantic). If the LLM is off or
returns something illegal, the player falls back to a simple rule, so the
game always keeps going.
"""

import random
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as DecisionTimeout
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from court import Game, POSITIONS, ZONE_NAMES

MEMORY_SIZE = 10
DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
DECISION_SECONDS = 3.0  # a player must decide within 3 seconds, like in a real game
_pool = ThreadPoolExecutor(max_workers=8)


class MoveDecision(BaseModel):
    """The strict format the AI must answer in (structured output with Pydantic)."""
    action: str = Field(description="one action from the list you are given, e.g. shoot, drive, pass:SF")
    zone: str = Field(description="one zone from the list you are given, e.g. top_key")


# Few-shot examples: show the model good answers before it plays (few-shot prompting)
FEW_SHOT = """Examples of good answers:
- Holder is the PG, near the top of the key, a shot is open -> {"action": "shoot", "zone": "top_key"}
- Holder is the PG, the center is open under the basket -> {"action": "pass:C", "zone": "paint"}
- Holder is the SF, a defender is close -> {"action": "drive", "zone": "paint"}"""


@dataclass
class Memory:
    """Short memory of what happened and what the coach said."""
    episodes: deque = field(default_factory=lambda: deque(maxlen=MEMORY_SIZE))

    def add(self, text: str) -> None:
        self.episodes.append(text)

    def as_text(self) -> str:
        return "\n".join(self.episodes) if self.episodes else "(no memories yet)"


@dataclass
class Player:
    team: str
    position: str
    memory: Memory = field(default_factory=Memory)
    zone: str = "top_key"      # where this player moves to this turn
    source: str = "rules"      # "AI" if the LLM decided, "rules" if the fallback did

    def choose_action(self, game: Game, llm=None) -> str:
        """Return one legal action for this turn. Also sets self.zone and self.source."""
        legal = game.legal_actions()
        self.zone = random.choice(ZONE_NAMES)
        self.source = "rules"
        if llm is None:
            return rule_based_choice(game, legal)

        from langchain_core.output_parsers import JsonOutputParser
        from langchain_core.prompts import ChatPromptTemplate

        parser = JsonOutputParser(pydantic_object=MoveDecision)
        prompt = ChatPromptTemplate.from_template(
            """You are the {position} for team {team} in a basketball game.
Score: Red {red} - Blue {blue}. Quarter {quarter}.
Your memories:
{memory}

You have the ball. Choose ONE action from this list: {legal}
Also choose ONE zone on the court to move to: {zones}

""" + FEW_SHOT.replace("{", "{{").replace("}", "}}") + """

{format_instructions}
Return only the JSON. No other text."""
        ).partial(format_instructions=parser.get_format_instructions())
        chain = prompt | llm | parser
        inputs = {
                "position": self.position,
                "team": self.team,
                "red": game.score["Red"],
                "blue": game.score["Blue"],
                "quarter": game.quarter,
                "memory": self.memory.as_text(),
                "legal": ", ".join(legal),
                "zones": ", ".join(ZONE_NAMES),
        }
        try:
            future = _pool.submit(chain.invoke, inputs)
            answer = future.result(timeout=DECISION_SECONDS)
            # the parser already gives a MoveDecision; a plain dict is checked here
            decision = answer if isinstance(answer, MoveDecision) else MoveDecision(**answer)
            action = decision.action.strip()
            zone = decision.zone.strip()
        except Exception:
            action, zone = "", ""
        if action in legal:
            self.source = "AI"
            if zone in ZONE_NAMES:
                self.zone = zone
            return action
        return rule_based_choice(game, legal)


def rule_based_choice(game: Game, legal: list[str]) -> str:
    """Simple fallback: shoot if the holder is the center, otherwise pass to the center."""
    if game.holder == "C" and "shoot" in legal:
        return "shoot"
    if "pass:C" in legal:
        return "pass:C"
    return "drive"


def make_team(team: str) -> dict[str, Player]:
    return {pos: Player(team=team, position=pos) for pos in POSITIONS}


@dataclass
class Coach:
    team: str

    def review_quarter(self, game: Game, players: dict[str, Player], llm=None) -> str:
        """Write one tip after a quarter and share it with the team's players."""
        recent = "\n".join(game.events[-8:]) or "(no plays)"
        if llm is None:
            tip = "Pass the ball to the center more often."
        else:
            from langchain_core.output_parsers import StrOutputParser
            from langchain_core.prompts import ChatPromptTemplate

            prompt = ChatPromptTemplate.from_template(
                "You are the coach of team {team}. Recent plays:\n{plays}\n"
                "Give ONE short tactical tip (max 20 words). Plain text only."
            )
            chain = prompt | llm | StrOutputParser()
            try:
                tip = chain.invoke({"team": self.team, "plays": recent}).strip()
            except Exception:
                tip = "Pass the ball to the center more often."

        for player in players.values():
            player.memory.add(f"Coach tip: {tip}")
        return tip
