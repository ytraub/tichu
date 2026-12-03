import tichu_core
import random
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(
    filename="tichu_gym.log",
    level=logging.INFO,
    filemode="w+",
    format="%(asctime)s - %(levelname)s - %(message)s",
)

GAME_COUNT = 20

def play_game() -> None:
    tichuCore = tichu_core.TichuCore(4)

    while not tichuCore.is_game_over():
        tichuCore.perform(random.choice(tichuCore.legal_actions()))
        for i in range(4):
            logger.info(f"{str(tichuCore.observer_seat(i))} \n\n")

    
    return tichuCore.finished_seats

def main():
    for i in range(GAME_COUNT):
        logger.info(f"Starting game {i}")
        play_game()

if __name__ == "__main__":
    main()
