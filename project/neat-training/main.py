import tichu_core
import random
import logging
import neat
from utils import GameState

gym_logger = logging.getLogger("tichu_gym")
gym_logger.setLevel(logging.INFO)
gym_logger.propagate = False

handler = logging.FileHandler("tichu_gym.log", mode="w")
handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))

gym_logger.addHandler(handler)

GAME_COUNT = 1

def play_game() -> None:
    tichuCore = tichu_core.TichuCore(4)

    while tichuCore.game_state != GameState.GAMEOVER:
        #print("Legal actions:", tichuCore.legal_actions())
        action = random.choice(tichuCore.legal_actions())

        tichuCore.perform(action)

        for i in range(4):
            gym_logger.info(f"{str(tichuCore.observe_seat(i))} \n\n")

    
    return tichuCore.finished_seats

def main():
    for i in range(GAME_COUNT):
        gym_logger.info(f"Starting game {i}")
        play_game()

if __name__ == "__main__":
    main()
