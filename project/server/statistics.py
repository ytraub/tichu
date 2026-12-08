from dataclasses import dataclass, field
import time

@dataclass
class SessionStats:
    player_count:int = 0
    games_played: int = 0
    session_time: int = 0
    entity_stats: list[EntityStats] = []

@dataclass
class EntityStats:
    wins: int = 0
    decision_time: int = 0