import json
import websockets
import uuid
import random

import pickle
import neat

from itertools import combinations
from typing import Any

from utils import (
    Message,
    CardsNotOnHandException,
    InvalidCombinationException,
    WrongCombinationException,
    LowCombinationException,
)
from cards import CARD_MAP


class Entity:
    id: str
    hand: list[str]
    ready: bool = False
    has_schupfed: bool = False

    schupfen: dict | None = None

    team_key: str
    entity_key: str

    def __init__(self, id, hand, ready, has_schupfed) -> None:
        self.id = id
        self.hand = hand
        self.ready = ready
        self.has_schupfed = has_schupfed

    def get_id(self) -> str:
        return self.id

    def get_ready(self) -> bool:
        return self.ready

    def get_schupfen(self) -> dict | None:
        return self.schupfen

    def get_hand(self) -> list[str]:
        return self.hand

    def get_public_state(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "card_amount": len(self.hand),
            "team_key": self.team_key,
            "entity_key": self.entity_key,
        }

    def has_mahong(self) -> bool:
        return "mahong" in self.hand

    def get_has_schupfed(self) -> bool:
        return self.has_schupfed

    def get_private_state(self) -> dict[str, Any]:
        return {"hand": self.hand, "schupfen": self.schupfen}

    def set_ready(self, state: bool) -> None:
        self.ready = state

    def set_schupfen(self, state: dict) -> None:
        self.schupfen = state

    def set_has_schupfed(self, state: bool) -> None:
        self.has_schupfed = state

    def set_hand(self, cardIds: list[str]) -> None:
        self.hand = cardIds

    def set_keys(self, team_key: str, entity_key: str) -> None:
        self.team_key = team_key
        self.entity_key = entity_key

    async def send_state(self, game_state: Any) -> None:
        pass


class Player(Entity):
    client: websockets.ServerConnection

    def __init__(self, client: websockets.ServerConnection) -> None:
        super().__init__(str(uuid.uuid4()), [], False, False)
        self.client = client

    async def send_state(self, game_state: Any) -> None:
        state = {
            "game": game_state,
            "player": self.get_private_state() | self.get_public_state(),
        }

        await self.client.send(json.dumps(state))


class Bot(Entity):
    def __init__(self) -> None:
        super().__init__(str(uuid.uuid4()), [], True, False)

    def do_schupfen(self, game) -> dict[str, Any] | None:
        return {"schupfen": {}}

    def do_play(self, game) -> dict[str, Any] | None:
        return {"pass": True}


class RandomBot(Bot):
    def do_play(self, game) -> dict[str, Any] | None:
        legal: list[list[str]] = []

        for size in range(1, len(self.hand) + 1):
            for ids in combinations(self.hand, size):
                try:
                    game.can_play(self.hand, list(ids))
                except (
                    InvalidCombinationException,
                    WrongCombinationException,
                    LowCombinationException,
                    CardsNotOnHandException,
                ):
                    continue

                legal.append(list(ids))

        can_pass = game.current_combination is not None
        if can_pass and (not legal or random.random() < 0.3):
            return {"pass": True}

        return {"played_cards": random.choice(legal)}

    def do_schupfen(self, game) -> dict[str, Any] | None:
        mate_entity_key = "a" if self.entity_key == "b" else "b"
        opposing_team_key = "a" if self.team_key == "b" else "b"

        left_entity_key = (
            ("b" if self.team_key == "a" else "a")
            if self.entity_key == "a"
            else ("a" if self.team_key == "a" else "b")
        )

        right_entity_key = (
            ("a" if self.team_key == "a" else "b")
            if self.entity_key == "a"
            else ("b" if self.team_key == "a" else "a")
        )

        mate_id = game.teams[self.team_key][mate_entity_key]
        left_id = game.teams[opposing_team_key][left_entity_key]
        right_id = game.teams[opposing_team_key][right_entity_key]

        cards = random.sample(self.hand, 3)

        self.has_schupfed = True

        return {
            "schupfen": {
                mate_id: cards[0],
                left_id: cards[1],
                right_id: cards[2],
            }
        }


class LowerBot(Bot):
    def do_play(self, game) -> dict[str, Any] | None:
        legal: list[list[str]] = []

        for size in range(1, len(self.hand) + 1):
            for ids in combinations(self.hand, size):
                try:
                    game.can_play(self.hand, list(ids))
                except (
                    InvalidCombinationException,
                    WrongCombinationException,
                    LowCombinationException,
                    CardsNotOnHandException,
                ):
                    continue

                legal.append(list(ids))

        can_pass = game.current_combination is not None
        if can_pass and not legal:
            return {"pass": True}

        best_hand = max(
            legal,
            key=lambda combination: (
                len(combination),
                -sum(CARD_MAP[c].value for c in combination) / len(combination),
            ),
        )

        return {"played_cards": best_hand}

    def do_schupfen(self, game) -> dict[str, Any] | None:
        mate_entity_key = "a" if self.entity_key == "b" else "b"
        opposing_team_key = "a" if self.team_key == "b" else "b"

        left_entity_key = (
            ("b" if self.team_key == "a" else "a")
            if self.entity_key == "a"
            else ("a" if self.team_key == "a" else "b")
        )

        right_entity_key = (
            ("a" if self.team_key == "a" else "b")
            if self.entity_key == "a"
            else ("b" if self.team_key == "a" else "a")
        )

        mate_id = game.teams[self.team_key][mate_entity_key]
        left_id = game.teams[opposing_team_key][left_entity_key]
        right_id = game.teams[opposing_team_key][right_entity_key]

        cards = random.sample(self.hand, 3)

        self.has_schupfed = True

        return {
            "schupfen": {
                mate_id: cards[0],
                left_id: cards[1],
                right_id: cards[2],
            }
        }


CARD_IDS = list(CARD_MAP)
CARD_INDEX = {c: i for i, c in enumerate(CARD_IDS)}
N_CARDS = len(CARD_IDS)
NUM_INPUTS = N_CARDS * 3 + 12
PASS_OUT = N_CARDS

class NeatBot(Bot):
    def __init__(self, model_path: str = "winner.pkl") -> None:
        super().__init__()
        with open(model_path, "rb") as f:
            genome, config = pickle.load(f)
        self.net = neat.nn.FeedForwardNetwork.create(genome, config)

    def _encode(self, game, is_schupfen: bool = False, receiver_offset: int = 0) -> list[float]:
        x = [0.0] * NUM_INPUTS

        # 1. My hand
        for c in self.hand:
            x[CARD_INDEX[c]] = 1.0

        # 2. Current combination on table
        if game.current_combination is not None:
            for c in game.current_combination.json():
                x[N_CARDS + CARD_INDEX[c]] = 1.0

        # 3. Played cards (adjust attribute name if your `game` tracks discarded/played cards)
        played = getattr(game, "played_cards", set())
        for c in played:
            x[2 * N_CARDS + CARD_INDEX[c]] = 1.0

        # 4. Other players' hand sizes & finished states (in seat order)
        # Note: Ensure `other_entities` is ordered: [next_player, teammate, prev_player]
        o = 3 * N_CARDS
        other_entities = self._get_ordered_others(game)
        for k, other in enumerate(other_entities):
            x[o + k] = len(other.hand) / 14.0
            x[o + 3 + k] = 1.0 if len(other.hand) == 0 else 0.0
        o += 6

        # 5. Game state flags
        if is_schupfen:
            x[o] = 1.0
            x[o + receiver_offset] = 1.0
        x[o + 4] = 1.0 if game.current_combination is not None else 0.0
        x[o + 5] = getattr(game, "pass_count", 0) / 3.0

        return x

    def _get_ordered_others(self, game) -> list[Entity]:
        """Returns [right/next opponent, teammate, left/prev opponent] to match training seat order."""
        mate_key = "a" if self.entity_key == "b" else "b"
        opp_team = "a" if self.team_key == "b" else "b"
        right_key = ("a" if self.team_key == "a" else "b") if self.entity_key == "a" else ("b" if self.team_key == "a" else "a")
        left_key = "b" if right_key == "a" else "a"

        # Adjust lookup depending on whether game.entities/players maps ID -> Entity
        ordered_ids = [
            game.teams[opp_team][right_key],
            game.teams[self.team_key][mate_key],
            game.teams[opp_team][left_key],
        ]
        return [game.get_entity_by_id(pid) for pid in ordered_ids]

    def do_schupfen(self, game) -> dict[str, Any]:
        mate_key = "a" if self.entity_key == "b" else "b"
        opp_team = "a" if self.team_key == "b" else "b"
        right_key = ("a" if self.team_key == "a" else "b") if self.entity_key == "a" else ("b" if self.team_key == "a" else "a")
        left_key = "b" if right_key == "a" else "a"

        targets = [
            (game.teams[opp_team][right_key], 1),  # +1 seat
            (game.teams[self.team_key][mate_key], 2),  # +2 seat (teammate)
            (game.teams[opp_team][left_key], 3),   # +3 seat
        ]

        available = list(self.hand)
        schupfen_map = {}

        for target_id, offset in targets:
            out = self.net.activate(self._encode(game, is_schupfen=True, receiver_offset=offset))
            best_card = max(available, key=lambda c: out[CARD_INDEX[c]])
            schupfen_map[target_id] = best_card
            available.remove(best_card)

        self.has_schupfed = True
        return {"schupfen": schupfen_map}

    def do_play(self, game) -> dict[str, Any]:
        legal: list[list[str]] = []
        for size in range(1, len(self.hand) + 1):
            for ids in combinations(self.hand, size):
                try:
                    game.can_play(self.hand, list(ids))
                    legal.append(list(ids))
                except (
                    InvalidCombinationException,
                    WrongCombinationException,
                    LowCombinationException,
                    CardsNotOnHandException,
                ):
                    continue

        out = self.net.activate(self._encode(game, is_schupfen=False))

        best_move = None
        best_score = float("-inf")

        # Score passing if legal
        if game.current_combination is not None:
            best_move = {"pass": True}
            best_score = out[PASS_OUT]

        # Score all legal card combinations
        for combo in legal:
            score = sum(out[CARD_INDEX[c]] for c in combo)
            if score > best_score:
                best_score = score
                best_move = {"played_cards": combo}

        return best_move or {"pass": True}

