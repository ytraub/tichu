import itertools
import json
import random

import logging

from typing import Any

from cards import CARD_MAP
from combinations import card_ids_to_combination, Combination, Single
from utils import (
    Message,
    GameState,
    Action,
    MissingSchupfenException,
    CardsNotOnHandException,
    UnknownSchupfenReciverException,
    AlreadySchupfedException,
    InvalidCombinationException,
    WrongCombinationException,
    LowCombinationException,
    GameOverException,
)

logger = logging.getLogger(__name__)
logging.basicConfig(
    filename="tichu_core.log",
    level=logging.INFO,
    filemode="w+",
    format="%(asctime)s - %(levelname)s - %(message)s",
)

class TichuCore:
    def __init__(self, player_count: int):
        logger.info("Initializing")

        self.game_state: GameState = GameState.INIT
        self.player_count = player_count

        logger.info(f"{self.player_count} Players")

        # Shuffle deck and generate hands
        deck = list(CARD_MAP)
        random.shuffle(deck)

        hand_size = len(deck) // self.player_count
        self.hands = [deck[i : i + hand_size] for i in range(0, len(deck), hand_size)]

        logger.info(f"Hands: {self.hands}")

        self.game_state = GameState.SCHUPFEN
        self.schupfen_queue = list(itertools.permutations(range(self.player_count), 2))
        
        self.current_seat: int = self.schupfen_queue[0][0]

        self.current_combination: Combination = None
        self.stack: list[Combination] = []

        self.finished_seats: list[int] = [] # Order of finished seats first -> last
        self.pass_count: int = 0

    @property
    def is_game_over() -> bool:
        return self.game_state == GameState.GAMEOVER

    def observer_seat(self, seat: int):
        return { 
            "seat": seat,
            "current_seat": self.current_seat,
            "game_state": self.game_state,
            "hand": list(self.hands[seat]),
            "current_combination": (self.current_combination.json() if self.current_combination else None),
            "finished_seats": self.finished_seats
         }

    def legal_actions(self) -> list[tuple[Action, list[str] | None]]:
            if self.game_state == GameState.GAMEOVER:
                return []

            seat = self.current_seat
            hand = self.hands[seat]
    
            if self.game_state == GameState.SCHUPFEN:
                return [(Action.SCHUPFEN, c) for c in hand]
    
            actions: list[tuple[Action, list[str] | None]] = []
            if self.current_combination is not None:
                actions.append((Action.PASS, None))

            for size in range(1, len(hand) + 1):
                for ids in itertools.combinations(hand, size):
                    try:
                        self.can_play_combination(hand, ids)
                    except (
                        InvalidCombinationException,
                        WrongCombinationException,
                        LowCombinationException,
                        CardsNotOnHandException,
                    ):
                        continue
                    actions.append((Action.PLAY, ids))

            return actions

    def active_seats(self) -> list[int]:
        active = []

        for i in range(self.player_count):
            if i not in self.finished_seats:
                active.append(i)
        return active

    def can_play_combination(self, hand: list[str], card_ids: list[str]) -> Combination:
        if len(set(card_ids)) != len(card_ids):
            raise InvalidCombinationException

        if any(card not in hand for card in card_ids):
            raise CardsNotOnHandException

        combination = card_ids_to_combination(card_ids)

        if combination is None:
            raise InvalidCombinationException

        if self.current_combination != None and type(combination) != type(
            self.current_combination
        ):
            raise WrongCombinationException

        if self.current_combination != None and not combination.beats(
            self.current_combination, self.stack[-1] if len(self.stack) > 0 else None
        ):
            raise LowCombinationException

        return combination

    def perform(self, action: tuple[Action, list[str] | None]):
        if self.game_state == GameState.GAMEOVER:
            raise GameOverException
        elif self.game_state == GameState.SCHUPFEN:
            self.perform_schupfen(action)
        elif self.game_state == GameState.PLAYING:
            self.perform_play(action)
    
    def perform_schupfen(self, action: tuple[Action, list[str] | None]):
        # TODO
        self.game_state = GameState.PLAYING

    def perform_play(self, action: tuple[Action, list[str] | None]):
        action_type, card_ids = action

        logger.info(f"Played action by {self.current_seat} | action_type: {action_type} | cards: {card_ids}")
        
        if action_type == Action.PASS:
            if self.current_combination is None:
                raise InvalidCombinationException

            self.pass_count += 1
            self.next_seat()
            return
        
        # Action Play

        combo = self.can_play_combination(self.hands[self.current_seat], card_ids)

        if self.current_combination is not None:
            self.stack.append(self.current_combination)
        
        self.current_combination = combo

        for card in card_ids:
            self.hands[self.current_seat].remove(card)

        if not self.hands[self.current_seat]:
            self.finished_seats.append(self.current_seat)
            if self.is_game_over():
                self.game_state = GameState.GAMEOVER
                return

        self.pass_count = 0
        self.next_seat()

    def next_seat(self) -> int:
        # Handle if PASS
        if self.pass_count == self.player_count - 1:
            self.pass_count = 0
            self.current_combination = None

        # Handle if DOG
        if isinstance(self.current_combination, Single) and self.current_combination.card.card_id == "dog":
            self.current_combination = None
            self.stack = []
            for i in range(1, self.player_count+1):
                seat = (((((self.current_seat + 2) % self.player_count) - 1) % self.player_count) + i) % self.player_count
                if seat not in self.finished_seats:
                    self.current_seat = seat
                    return seat

        for i in range(1, self.player_count+1):
            seat = (self.current_seat + i) % self.player_count
            if seat not in self.finished_seats:
                self.current_seat = seat
                return seat
    
    def is_game_over(self) -> bool:
        # If last player
        if len(self.active_seats()) <= 1:
            if self.active_seats():
                self.finished_seats.append(self.active_seats()[0])
            logger.info("Gameover")
            return True

        # Team Vicrtory
        if len(self.finished_seats) == 2 and (self.finished_seats[0] % 2) == (self.finished_seats[1] % 2) :
            logger.info("Gameover: Team Victory")
            return True

        return False