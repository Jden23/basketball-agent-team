"""AI agents for the basketball team: one Coach and three Players per team.

Each player uses an NVIDIA LLM (through LangChain) to pick its action.
The answer must be JSON, like {"action": "pass:SF"}. If the LLM is off or
returns something illegal, the player falls back to a simple rule, so the
game always keeps going.
"""

import random
from collections import deque
from dataclasses import dataclass, field

from court import Game, POSITIONS, ZONE_NAMES

MEMORY_SIZE = 10
DEFAULT_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"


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

        prompt = ChatPromptTemplate.from_template(
            """You are the {position} for team {team} in a basketball game.
Score: Red {red} - Blue {blue}. Quarter {quarter}.
Your memories:
{memory}

You have the ball. Choose ONE action from this list: {legal}
Also choose ONE zone on the court to move to: {zones}
Return only JSON like {{"action": "shoot", "zone": "top_key"}}. No other text."""
        )
        chain = prompt | llm | JsonOutputParser()
        try:
            answer = chain.invoke({
                "position": self.position,
                "team": self.team,
                "red": game.score["Red"],
                "blue": game.score["Blue"],
                "quarter": game.quarter,
                "memory": self.memory.as_text(),
                "legal": ", ".join(legal),
                "zones": ", ".join(ZONE_NAMES),
            })
            action = str(answer.get("action", "")).strip()
            zone = str(answer.get("zone", "")).strip()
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
