import argparse
import logging
import multiprocessing
import os
import pickle
import random
 
import neat
 
from cards import CARD_MAP
from tichu_core import TichuCore
from utils import Action, GameState

gym_logger = logging.getLogger("tichu_gym").disabled = True # Disabled cause slow
#gym_logger.setLevel(logging.INFO)
#gym_logger.propagate = False

#handler = logging.FileHandler("tichu_gym.log", mode="w")
#handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))

#gym_logger.addHandler(handler)

PLAYERS = 4
CARD_IDS = list(CARD_MAP)                      # 56 card ids
CARD_INDEX = {c: i for i, c in enumerate(CARD_IDS)}
N_CARDS = len(CARD_IDS)
 
NUM_INPUTS = N_CARDS * 3 + 12
NUM_OUTPUTS = N_CARDS + 1
PASS_OUT = N_CARDS
 
GAMES_PER_GENOME = 16
MAX_STEPS = 500
 
def acting_seat(core: TichuCore) -> int:
    if core.game_state == GameState.SCHUPFEN:
        return core.current_schupfen_seat
    return core.current_seat
 
 
def encode(core: TichuCore, seat: int, played: set) -> list[float]:
    x = [0.0] * NUM_INPUTS
 
    for c in core.hands[seat]:
        x[CARD_INDEX[c]] = 1.0
 
    if core.current_combination is not None:
        for c in core.current_combination.json():
            x[N_CARDS + CARD_INDEX[c]] = 1.0
 
    for c in played:
        x[2 * N_CARDS + CARD_INDEX[c]] = 1.0
 
    o = 3 * N_CARDS
    for k in range(1, PLAYERS):
        other = (seat + k) % PLAYERS
        x[o + k - 1] = len(core.hands[other]) / 14.0
        x[o + 3 + k - 1] = 1.0 if other in core.finished_seats else 0.0
    o += 6
 
    if core.game_state == GameState.SCHUPFEN:
        x[o] = 1.0
        receiver = core.schupfen_queue[core.schupfen_index][1]
        x[o + (receiver - seat) % PLAYERS] = 1.0
    x[o + 4] = 1.0 if core.current_combination is not None else 0.0
    x[o + 5] = core.pass_count / 3.0
    return x
 
 
def choose_action(net, core, seat, played, legal):
    out = net.activate(encode(core, seat, played))
 
    best, best_score = None, float("-inf")
    for action, payload in legal:
        if action == Action.PASS:
            score = out[PASS_OUT]
        elif action == Action.SCHUPFEN:
            score = out[CARD_INDEX[payload]]
        else:
            score = sum(out[CARD_INDEX[c]] for c in payload)
        if score > best_score:
            best, best_score = (action, payload), score
    return best
 
RANKS = {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9,
         "10": 10, "j": 11, "q": 12, "k": 13, "a": 14}

def card_rank(cid: str) -> int:
    if cid == "dog": return 0
    if cid == "mahong": return 1
    if cid == "phoenix": return 15
    if cid == "dragon": return 16
    return RANKS.get(cid.split("_")[-1], 8)

def lowest_action(legal):
    if legal[0][0] == Action.SCHUPFEN:                       # give away the lowest card
        return min(legal, key=lambda a: card_rank(a[1]))
    plays = [a for a in legal if a[0] == Action.PLAY]
    if plays:                                                # lowest top card, then fewest cards
        return min(plays, key=lambda a: (max(card_rank(c) for c in a[1]), len(a[1])))
    return legal[0]                                          # only PASS is possible

def play_game(nets: dict, opp: str = "random"):
    core = TichuCore(PLAYERS)
    played: set = set()
    steps = 0
 
    while core.game_state != GameState.GAMEOVER:
        if steps >= MAX_STEPS:
            return core, False
        steps += 1
 
        seat = acting_seat(core)
        legal = core.legal_actions()
        if not legal:
            return core, False
 
        if seat in nets:
            action = choose_action(nets[seat], core, seat, played, legal)
        else:
            action = lowest_action(legal) if opp == "lowest" else random.choice(legal)
 
        try:
            core.perform(action)
        except Exception:
            return core, False
 
        if action[0] == Action.PLAY:
            played.update(action[1])
 
    return core, True
 
PLACE_POINTS = [1.0, 0.33, -0.33, -1.0] # 1st, 2nd, 3rd, 4th out
 
def game_fitness(core, completed, my_seats=(0, 2)):
    if not completed:
        return -2.0
 
    order = list(core.finished_seats)
    order += [s for s in range(PLAYERS) if s not in order]
 
    f = sum(PLACE_POINTS[order.index(s)] for s in my_seats) / len(my_seats)
 
    if set(order[:2]) == set(my_seats):
        f += 1.0
    elif set(order[:2]) == set(range(PLAYERS)) - set(my_seats):
        f -= 1.0
 
    my_team = core.get_team(my_seats[0])
    other_team = 1 - my_team
    f += (core.team_score[my_team] - core.team_score[other_team]) / 200.0

    shed = sum(14 - len(core.hands[s]) for s in my_seats) / (14 * len(my_seats))
    f += 0.5 * shed

    return f
 
 
def eval_genome(genome, config, gen=0):
    net = neat.nn.FeedForwardNetwork.create(genome, config)
    total = 0.0
    for i in range(GAMES_PER_GENOME):
        random.seed(gen * 1000 + i)          # same hands for all genomes
        core, ok = play_game({0: net, 2: net}, opp="lowest") # if i % 2 == 0 else "random"
        total += game_fitness(core, ok)
    return total / GAMES_PER_GENOME


def make_evaluator(workers):
    pool = multiprocessing.Pool(workers)
    state = {"gen": 0}

    def evaluate(genomes, config):
        fits = pool.starmap(eval_genome, [(g, config, state["gen"]) for _, g in genomes])
        for (_, g), f in zip(genomes, fits):
            g.fitness = f
        state["gen"] += 1

    return evaluate
 
 
def load_config(path):
    config = neat.Config(
        neat.DefaultGenome, neat.DefaultReproduction,
        neat.DefaultSpeciesSet, neat.DefaultStagnation, path,
    )
    gc = config.genome_config
    assert gc.num_inputs == NUM_INPUTS, f"set num_inputs = {NUM_INPUTS} in the config"
    assert gc.num_outputs == NUM_OUTPUTS, f"set num_outputs = {NUM_OUTPUTS} in the config"
    return config
 
 
def train(args):
    config = load_config(args.config)
 
    if args.checkpoint:
        pop = neat.Checkpointer.restore_checkpoint(args.checkpoint)
    else:
        pop = neat.Population(config)
 
    pop.add_reporter(neat.StdOutReporter(True))
    pop.add_reporter(neat.StatisticsReporter())
    pop.add_reporter(neat.Checkpointer(10, filename_prefix="neat-checkpoint-"))
 
    winner = pop.run(make_evaluator(args.workers), args.generations)

    with open("winner.pkl", "wb") as f:
        pickle.dump((winner, config), f)
    print("Saved best genome to winner.pkl")
 
 
def evaluate(args):
    with open(args.genome, "rb") as f:
        genome, config = pickle.load(f)
    net = neat.nn.FeedForwardNetwork.create(genome, config)
 
    first_out = one_two = lost_1_2 = broken = 0
    for _ in range(args.games):
        core, ok = play_game({0: net, 2: net}, args.opp)
        if not ok:
            broken += 1
            continue
        order = core.finished_seats
        first_out += order[0] in (0, 2)
        one_two += set(order[:2]) == {0, 2}
        lost_1_2 += set(order[:2]) == {1, 3}
    print(f"games: {args.games} | unfinished: {broken}")
    print(f"first out: {first_out} | our 1-2: {one_two} | their 1-2: {lost_1_2}")
    print("(random baseline for 'first out' is ~50%)")
 
 
if __name__ == "__main__":
    multiprocessing.freeze_support()
    here = os.path.dirname(os.path.abspath(__file__))
 
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
 
    t = sub.add_parser("train")
    t.add_argument("--config", default=os.path.join(here, "neat_config.txt"))
    t.add_argument("--generations", type=int, default=100)
    t.add_argument("--workers", type=int, default=multiprocessing.cpu_count())
    t.add_argument("--checkpoint", default=None)
    t.set_defaults(fn=train)
 
    e = sub.add_parser("eval")
    e.add_argument("--genome", default="winner.pkl")
    e.add_argument("--games", type=int, default=100)
    e.add_argument("--opp", type=str, default="random")
    e.set_defaults(fn=evaluate)
 
    args = p.parse_args()
    args.fn(args)