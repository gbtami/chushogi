"""Positions and expectations taken from lishogi's engine (scalashogi, MIT)."""

import json
import unittest
from pathlib import Path

from chushogi import Color, Game, Move, Position, Termination, perft

DATA = Path(__file__).parent / "data"


def position(sfen):
    f = sfen.split()
    # some upstream fixtures carry junk in the lion-capture field
    if len(f) > 2 and f[2] not in ("-",) and not f[2][0].isdigit():
        f[2] = "-"
    if len(f) == 1:
        f.append("b")
    return Position.from_sfen(" ".join(f))


class Perft(unittest.TestCase):
    def test_start(self):
        p = Position.from_fen()
        self.assertEqual([perft(p, d) for d in (1, 2, 3)], [36, 1296, 52599])

    def test_fixtures(self):
        for line in (DATA / "lishogi_perft.tsv").read_text().splitlines():
            sfen, count = line.split("\t")
            with self.subTest(sfen=sfen):
                self.assertEqual(perft(position(sfen), 1), int(count))


class LionRules(unittest.TestCase):
    def test_cases(self):
        for case in json.loads((DATA / "lishogi_lion_cases.json").read_text()):
            with self.subTest(**case):
                p = position(case["sfen"])
                if case["switch"]:
                    p.turn = p.turn.other
                for m in case["played"]:
                    move = Move.parse(m)
                    p.turn = p.board[move.from_sq].color
                    self.assertIn(move, p.legal_moves())
                    p = p.apply(move)
                move = Move.parse(case["move"])
                piece = p.board[move.from_sq]
                p.turn = piece.color
                self.assertEqual(move in p.legal_moves(), case["legal"])


class Endings(unittest.TestCase):
    def game(self, sfen, *moves):
        g = Game(sfen=sfen)
        for m in moves:
            g.push(m)
        return g

    def assertEnd(self, game, termination, winner=None):
        o = game.outcome()
        self.assertIsNotNone(o)
        self.assertEqual((o.termination, o.winner), (termination, winner))

    def test_bare_king(self):
        g = self.game("12/12/12/12/6k5/4g7/4G7/6K5/12/12/12/12 b - 1")
        self.assertIsNone(g.outcome())
        g.push("8g8f")
        self.assertEnd(g, Termination.BARE_KING, Color.SENTE)

    def test_bare_king_needs_safe_promotion_of_go_between(self):
        g = self.game("12/12/12/12/3I2k5/12/12/5+pK5/12/12/12/12 b - 1", "6h7h", "6e7d")
        self.assertIsNone(g.outcome())
        g.push("9e9d+")
        self.assertEnd(g, Termination.BARE_KING, Color.SENTE)

    def test_dead_pieces_are_ignored(self):
        g = self.game("1P3PP3P1/12/12/12/6k5/12/12/6K5/12/12/12/l10l b - 1")
        self.assertEnd(g, Termination.INSUFFICIENT_MATERIAL)

    def test_insufficient_after_recapture(self):
        start = "12/12/12/12/6k5/5g6/4G7/6K5/12/12/12/12 b - 1"
        self.assertEnd(self.game(start, "8g7f", "6e7f"), Termination.INSUFFICIENT_MATERIAL)
        self.assertEnd(self.game(start, "8g7f", "6e6d"), Termination.BARE_KING, Color.SENTE)

    def test_capturing_last_royal(self):
        g = self.game("12/12/12/12/12/6k5/6R5/12/12/12/12/K11 b - 1", "6g6f")
        self.assertEnd(g, Termination.ROYALS_CAPTURED, Color.SENTE)
        self.assertEqual(g.legal_moves(), [])

    def test_prince_is_a_second_king(self):
        g = self.game("11+e/12/12/12/12/6k4p/6R5/12/12/12/12/K11 b - 1", "6g6f")
        self.assertIsNone(g.outcome())


if __name__ == "__main__":
    unittest.main()
