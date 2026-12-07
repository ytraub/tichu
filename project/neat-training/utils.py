from enum import Enum
from typing import Any
from dataclasses import dataclass

@dataclass
class Message:
    entity_id: str
    payload: Any

class GameState(Enum):
    INIT = 0
    LOBBY = 1
    SCHUPFEN = 2
    PLAYING = 3
    GAMEOVER = 4

class Action(Enum):
    PLAY = 0
    PASS = 1
    SCHUPFEN = 2

class SchupfenException(Exception):
    pass


class MissingSchupfenException(SchupfenException):
    pass


class UnknownSchupfenReciverException(SchupfenException):
    pass


class AlreadySchupfedException(SchupfenException):
    pass


class CardsNotOnHandException(Exception):
    pass


class CombinationException(Exception):
    pass


class InvalidCombinationException(CombinationException):
    pass


class WrongCombinationException(CombinationException):
    pass


class LowCombinationException(CombinationException):
    pass

class GameOverException(Exception):
    pass

class OddPlayerCountException(Exception):
    pass

def list_subtraction(input: list[Any], negative: list[Any]) -> list[Any]:
    return [x for x in input if x not in negative]