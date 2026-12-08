import itertools
import random

import logging

from cards import CARD_MAP
from combinations import card_ids_to_combination, Combination, Single
from utils import (
    GameState,
    Action,
    CardsNotOnHandException,
    InvalidCombinationException,
    WrongCombinationException,
    LowCombinationException,
    GameOverException,
    OddPlayerCountException,
)

core_logger = logging.getLogger("tichu_core")
core_logger.setLevel(logging.INFO)
core_logger.propagate = False

handler = logging.FileHandler("tichu_core.log", mode="w")
handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))

core_logger.addHandler(handler)

class TichuCore:
    def __init__(self, player_count: int):
        core_logger.info("Initializing")

        self.game_state: GameState = GameState.INIT
        self.player_count = player_count

        if self.player_count % 2 != 0:
            raise OddPlayerCountException

        core_logger.info(f"{self.player_count} Players")

        # Shuffle deck and generate hands
        deck = list(CARD_MAP)
        random.shuffle(deck)

        hand_size = len(deck) // self.player_count
        self.hands = [deck[i : i + hand_size] for i in range(0, len(deck), hand_size)]

        core_logger.info(f"Hands: {self.hands}")

        self.game_state = GameState.SCHUPFEN
        self.schupfen_queue = list(itertools.permutations(range(self.player_count), 2)) # sender, receiver
        self.incoming_schupfen: list[tuple[int, str]] = [] # receiver, card
        self.schupfen_index: int = 0
        
        self.current_seat: int = self.schupfen_queue[0][0]
        self.current_schupfen_seat: int = self.schupfen_queue[0][0]

        self.team_score: dict[int, int] = {team: 0 for team in range(self.player_count // 2)} # team, score
        self.scores: dict[int, int] = {seat: 0 for seat in range(self.player_count)} # seat, score

        self.current_combination: Combination = None
        self.stack: list[Combination] = []

        self.finished_seats: list[int] = [] # Order of finished seats first -> last
        self.pass_count: int = 0

    def observe_seat(self, seat: int):
        return { 
            "seat": seat,
            "partner_seat": self.get_partner(seat),
            "player_count": self.player_count,
            "game_state": self.game_state,
            "schupfen": {
                "current_seat": self.current_schupfen_seat,
                "schupfen_index": self.schupfen_index
            },
            "current_seat": self.current_seat,
            "hand": list(self.hands[seat]),
            "hand_size": len(list(self.hands[seat])),
            "current_combination": (self.current_combination.json() if self.current_combination else None),
            "stack": [c.json() if c else None for c in self.stack],
            "finished_seats": self.finished_seats
         }

    def get_partner(self, seat: int) -> int:
        return (seat + self.player_count // 2) % self.player_count

    def get_team(self, seat: int) -> int:
        return seat % (self.player_count // 2)

    def legal_actions(self) -> list[tuple[Action, list[str] | None]]:
            if self.game_state == GameState.GAMEOVER:
                return []

            seat = self.current_seat
            hand = self.hands[seat]
    
            if self.game_state == GameState.SCHUPFEN:
                return [(Action.SCHUPFEN, c) for c in self.hands[self.current_schupfen_seat]]
    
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
        action_type, card_id = action

        if action_type is not Action.SCHUPFEN:
            return

        self.hands[self.current_schupfen_seat].remove(card_id)

        self.incoming_schupfen.append([ self.schupfen_queue[self.schupfen_index][1], card_id ])

        core_logger.info(f"(SCHUPFEN): sender: {self.current_schupfen_seat} -> receiver: {self.schupfen_queue[self.schupfen_index][1]} | card: {card_id}")

        self.schupfen_index += 1

        if self.schupfen_index >= len(self.schupfen_queue):
            for p in self.incoming_schupfen:
                self.hands[p[0]].append(p[1])

            self.game_state = GameState.PLAYING

            # Set first player with mahong
            for i in range(self.player_count):
                if "mahong" in self.hands[i]:
                    self.current_seat = i
                    core_logger.info(f"Mahong found at seat: {i}")
                    
            return
        
        self.current_schupfen_seat = self.schupfen_queue[self.schupfen_index][0]

        
    def perform_play(self, action: tuple[Action, list[str] | None]):
        action_type, card_ids = action

        core_logger.info(f"Played action by {self.current_seat} | action_type: {action_type} | cards: {card_ids}")
        
        if action_type == Action.PASS:
            if self.current_combination is None:
                raise InvalidCombinationException

            self.pass_count += 1
            self.next_seat()
            return
        
        # Action Play

        combo = self.can_play_combination(self.hands[self.current_seat], card_ids)
        
        self.current_combination = combo

        if self.current_combination is not None:
            self.stack.append(self.current_combination)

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

            score = 0
            for combo in self.stack:
                for card in combo.json():
                    if card == "black_5" or card == "green_5" or card == "blue_5" or card == "red_5":
                        score += 5
                    if card == "black_10" or card == "green_10" or card == "blue_10" or card == "red_10" or card == "black_k" or card == "green_k" or card == "blue_k" or card == "red_k":
                        score += 10
                    if card == "dragon":
                        score += 25
                    if card == "phoenix":
                        score -= 25

            self.stack = []

            for i in range(1, self.player_count+1):
                seat = (self.current_seat + i) % self.player_count
                if seat not in self.finished_seats:
                    self.current_seat = seat

                    self.scores[seat] += score
                    self.team_score[self.get_team(seat)] += score
                    core_logger.info(f"Scores: {self.team_score}")

                    return seat

        # Handle if DOG
        if isinstance(self.current_combination, Single) and self.current_combination.card.card_id == "dog":
            self.current_combination = None

            score = 0
            for combo in self.stack:
                for card in combo.json():
                    if card == "black_5" or card == "green_5" or card == "blue_5" or card == "red_5":
                        score += 5
                    if card == "black_10" or card == "green_10" or card == "blue_10" or card == "red_10" or card == "black_k" or card == "green_k" or card == "blue_k" or card == "red_k":
                        score += 10
                    if card == "dragon":
                        score += 25
                    if card == "phoenix":
                        score -= 25

            self.stack = []

            for i in range(1, self.player_count+1):
                seat = (((((self.current_seat + 2) % self.player_count) - 1) % self.player_count) + i) % self.player_count
                if seat not in self.finished_seats:
                    self.current_seat = seat

                    self.scores[seat] += score
                    self.team_score[self.get_team(seat)] += score
                    core_logger.info(f"Scores: {self.team_score}")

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
            core_logger.info(f"Gameover: Winning team: {max(self.team_score, key=self.team_score.get)}")
            return True

        # Team Vicrtory
        if len(self.finished_seats) == 2 and self.get_partner(self.finished_seats[0]) == self.finished_seats[1] :
            core_logger.info(f"Gameover: Team Victory ({self.finished_seats[0]} | {self.finished_seats[1]})")
            return True

        return False