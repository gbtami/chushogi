"""Compare this package with shogiops, move by move.

    npm ci --prefix tools/compare_shogiops
    python tools/compare_shogiops/compare.py [--quick] [--suite games|positions]

Every run uses fixed seeds. The exit status is 1 on an unexpected difference.
Repetition is not compared: shogiops does not track it.
"""

import argparse
import collections
import json
import random
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from chushogi import Color, Game, Termination  # noqa: E402

GAME_RUNS = ((7, 40), (11, 100), (23, 100), (37, 100), (41, 100))  # (seed, games)
OUTCOMES = {
    "kingsLost": "ROYALS_CAPTURED",
    "bareKing": "BARE_KING",
    "stalemate": "STALEMATE",
    "draw": "INSUFFICIENT_MATERIAL",
}
# lion-capable pieces are over-represented to exercise the lion rules
PIECES = ["N"] * 5 + re.findall(r"\+?[A-Z]", "+O+H+D+H+DOHDPPIIGRBQLS+L+A+T+M+VFTEXAMVC")


def random_positions(count: int) -> list[str]:
    rng = random.Random(5)
    out = []
    for _ in range(count):
        cells = rng.sample(range(144), rng.randint(8, 28))
        board = {cells[0]: "K", cells[1]: "k"}
        for i, cell in enumerate(cells[2:]):
            piece = rng.choice(PIECES)
            board[cell] = piece if i % 2 else piece.lower()
        ranks = []
        for row in range(12):
            text, empty = "", 0
            for col in range(12):
                if piece := board.get(row * 12 + col):
                    text += (str(empty) if empty else "") + piece
                    empty = 0
                else:
                    empty += 1
            ranks.append(text + (str(empty) if empty else ""))
        out.append(f"{'/'.join(ranks)} {rng.choice('bw')} - 1")
    return out


def records(*args: object) -> Iterator[dict]:
    command = ["node", str(HERE / "gen.mjs"), *map(str, args)]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as node:
        assert node.stdout is not None
        for line in node.stdout:
            yield json.loads(line)
    if node.returncode:
        raise SystemExit(f"gen.mjs failed with status {node.returncode}")


def compare(stream: Iterator[dict], stats: collections.Counter, problems: list) -> None:
    game, skip = Game(), False
    for record in stream:
        if "start" in record:
            game, skip = Game(sfen=record["start"]), False
            stats["games"] += 1
        elif skip:
            continue
        elif "play" in record:
            game.push(record["play"])
        else:
            outcome = game.outcome()
            if outcome and outcome.termination in (Termination.REPETITION, Termination.PERPETUAL):
                stats["skipped_repetitions"] += 1
                skip = True
                continue
            mine = sorted(m.usi() for m in game.position.legal_moves())
            theirs = sorted(record["moves"])
            if game.sfen().split()[:3] != record["sfen"].split()[:3] or mine != theirs:
                differing = sorted(set(mine) ^ set(theirs))
                problems.append(("moves", record["sfen"], differing))
                skip = True
                continue
            stats["positions"] += 1
            stats["moves"] += len(mine)
            expected = record["outcome"] and (OUTCOMES[record["outcome"][0]], record["outcome"][1])
            actual = outcome and (
                outcome.termination.name,
                None if outcome.winner is None else outcome.winner.name.lower(),
            )
            if (tuple(expected) if expected else None) == actual:
                continue
            skip = True
            # shogiops 0.22.0 has no bare-king win for a side with king and prince;
            # lishogi's server and this package do
            if (
                expected is None
                and outcome
                and outcome.winner is not None
                and outcome.termination == Termination.BARE_KING
                and len(game.position.royals(Color(outcome.winner))) > 1
            ):
                stats["known_bare_king_differences"] += 1
            else:
                problems.append(("outcome", record["sfen"], expected, actual))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--quick", action="store_true", help="a small smoke run")
    parser.add_argument("--suite", choices=("games", "positions"), help="run only one half")
    args = parser.parse_args()
    stats: collections.Counter = collections.Counter()
    problems: list = []

    if args.suite != "positions":
        for seed, count in ((7, 10),) if args.quick else GAME_RUNS:
            compare(records("games", seed, count), stats, problems)
    if args.suite != "games":
        positions = random_positions(20000)[: 300 if args.quick else 4000]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "positions.sfen"
            path.write_text("\n".join(positions) + "\n")
            compare(records("positions", 3, path), stats, problems)

    print(dict(stats))
    print(f"unexpected differences: {len(problems)}")
    for problem in problems[:10]:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
