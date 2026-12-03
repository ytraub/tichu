# Games played
# Average time to play
# Win rate

from dataclasses import dataclass, field
import time

@dataclass
class EntityStats:
    games_played: int = 0
    wins: int = 0
    tichu_calls: int = 0
    tichu_sucess: int = 0
    grand_tichu_calls: int = 0
    grand_tichu_sucess: int = 0
    decision_time: int = 0

    @property
    def win_rate(self) -> float:
        if self.games_played:
            return self.wins / self.games_played
        else:
            return 0.0