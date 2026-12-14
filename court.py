"""Basketball game rules: a simple turn-based 2-team game.

Each turn, the player holding the ball chooses one action:
- pass:PG / pass:SF / pass:C  -> give the ball to a teammate
- shoot                      -> try a basket (2 points if it goes in)
- drive                      -> move toward the basket and keep or lose the ball

A game has 4 quarters, each with a fixed number of turns.
"""

import random
from dataclasses import dataclass, field

POSITIONS = ["PG", "SG", "SF", "PF", "C"]
TEAMS = ["Red", "Blue"]
# Places on the court a player can move to (the AI picks one each turn)
ZONE_NAMES = ["paint", "high_post", "top_key", "bottom_key", "left_wing", "right_wing", "corner_top", "corner_bottom"]
TURNS_PER_QUARTER = 8
QUARTERS = 4

PASS_SUCCESS = 0.85
SHOT_SUCCESS = 0.50
BLOCK_CHANCE = 0.12  # a defender blocks the shot this often
SHOT_CLOCK = 4  # a team may keep the ball for this many turns, then it must shoot
DRIVE_KEEP_BALL = 0.60


@dataclass
class Game:
    seed: int | None = None
    rng: random.Random = field(init=False)
    quarter: int = 1
    turn: int = 0
    score: dict = field(default_factory=lambda: {"Red": 0, "Blue": 0})
    possession: str = "Red"
    holder: str = "PG"
    possession_turns: int = 0
    events: list = field(default_factory=list)

    def __post_init__(self):
        self.rng = random.Random(self.seed)

    @property
    def is_over(self) -> bool:
        return self.quarter > QUARTERS

    def legal_actions(self) -> list[str]:
        """Actions the ball holder is allowed to choose right now."""
        passes = [f"pass:{p}" for p in POSITIONS if p != self.holder]
        return ["shoot", "drive"] + passes

    def _switch_possession(self) -> None:
        self.possession = "Blue" if self.possession == "Red" else "Red"
        self.holder = "PG"

    def step(self, action: str) -> str:
        """Apply one action and return a short description of what happened.

        An illegal action is replaced with "drive" so the game never stops.
        """
        if self.is_over:
            raise RuntimeError("The game is already over")

        if action not in self.legal_actions():
            action = "drive"
        if self.possession_turns >= SHOT_CLOCK:
            action = "shoot"  # shot clock: the team has held the ball too long

        before = self.possession
        team = self.possession
        if action.startswith("pass:"):
            target = action.split(":", 1)[1]
            if self.rng.random() < PASS_SUCCESS:
                self.holder = target
                result = f"{team} passed to {target}."
            else:
                self._switch_possession()
                result = f"{team} threw a bad pass. Turnover!"
        elif action == "shoot":
            shooter = self.holder
            if self.rng.random() < BLOCK_CHANCE:
                result = f"{team} {shooter} shot was BLOCKED!"
            elif self.rng.random() < SHOT_SUCCESS:
                self.score[team] += 2
                result = f"{team} {shooter} scored 2 points!"
            else:
                result = f"{team} {shooter} missed the shot."
            self._switch_possession()
        else:  # drive
            if self.rng.random() < DRIVE_KEEP_BALL:
                result = f"{team} {self.holder} drove to the basket and kept the ball."
            else:
                self._switch_possession()
                result = f"{team} {self.holder} lost the ball. Turnover!"

        if self.possession != before:
            self.possession_turns = 0
        else:
            self.possession_turns += 1
        self.turn += 1
        if self.turn >= TURNS_PER_QUARTER:
            self.quarter += 1
            self.turn = 0
            result += f" End of quarter {self.quarter - 1}."

        self.events.append(result)
        return result
