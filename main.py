"""Run a basketball game between two AI teams.

Examples:
    python main.py --mock              # no API key needed (rule-based players)
    python main.py --seed 7            # real NVIDIA LLM (needs NVIDIA_API_KEY in .env)
"""

import argparse
import os
import time

from agents import Coach, make_team
from court import Game


def make_llm(model: str, api_key: str | None = None):
    """Create the NVIDIA LLM client. Returns None if no key is set."""
    api_key = api_key or os.getenv("NVIDIA_API_KEY")
    if not api_key:
        return None
    from langchain_nvidia_ai_endpoints import ChatNVIDIA

    kwargs = {"model": model, "temperature": 0, "api_key": api_key}
    base_url = os.getenv("NVIDIA_BASE_URL")
    if base_url:
        kwargs["base_url"] = base_url
    return ChatNVIDIA(**kwargs)


def play(seed: int | None, llm=None, log=print, on_update=None, delay: float = 0.0) -> Game:
    game = Game(seed=seed)
    teams = {name: make_team(name) for name in ("Red", "Blue")}
    coaches = {name: Coach(team=name) for name in ("Red", "Blue")}
    last_quarter = game.quarter

    while not game.is_over:
        if game.quarter != last_quarter:
            for name in teams:
                tip = coaches[name].review_quarter(game, teams[name], llm)
                log(f"  [{name} coach] {tip}")
            last_quarter = game.quarter

        holder = teams[game.possession][game.holder]
        quarter_now = game.quarter
        team_now = game.possession
        action = holder.choose_action(game, llm)
        zone, source = holder.zone, holder.source
        result = game.step(action)
        holder.memory.add(f"Q{quarter_now} played {action}: {result}")
        log(f"Q{quarter_now} {holder.team} {holder.position} ({source}) -> {action}: {result}")
        if on_update:
            on_update(game, team_now, holder.position, action, result, zone, source)
        if delay:
            time.sleep(delay)

    log(f"\nFinal score: Red {game.score['Red']} - Blue {game.score['Blue']}")
    return game


def main() -> None:
    parser = argparse.ArgumentParser(description="Basketball agent team")
    parser.add_argument("--seed", type=int, default=None, help="random seed")
    parser.add_argument("--mock", action="store_true", help="skip the LLM and use simple rules")
    parser.add_argument("--model", default=os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b"))
    args = parser.parse_args()

    llm = None if args.mock else make_llm(args.model)
    if llm is None and not args.mock:
        print("No NVIDIA_API_KEY found. Running in --mock mode.")
    play(args.seed, llm)


if __name__ == "__main__":
    main()
