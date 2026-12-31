import random
import unittest
from collections.abc import Iterable

from chushogi import (
    JCSA,
    LISHOGI,
    Color,
    Game,
    IllegalMoveError,
    Move,
    Position,
    Rules,
    Termination,
    san,
    validate_fen,
)

# two lone-ish armies far apart; each side has a rook to shuffle
QUIET = "10k1/2r9/12/12/12/12/12/12/12/12/9R2/1K10 w - 1"
SHUFFLE = ["j2j3", "c11c10", "j3j2", "c10c11"]
# Sente rook chases the Gote king, which can only step back and forth
CHECKS = "k10r/12/12/12/12/12/12/12/12/12/6R5/K11 w - 1"
CHECK_CYCLE = ["g2a2", "a12b12", "a2b2", "b12a12", "b2a2", "a12b12", "a2b2", "b12a12"]


def play(game: Game, moves: Iterable[str]) -> Game:
    for m in moves:
        game.push(m)
    return game


class GameCopy(unittest.TestCase):
    def test_branches_can_rewind_and_continue_independently(self) -> None:
        game = play(Game(QUIET, rules=JCSA), SHUFFLE[:2])
        branch = game.copy()
        self.assertEqual(branch.rules, JCSA)
        # A replay would rebuild the position even though the FEN still matches.
        self.assertIs(branch.position, game.position)
        self.assertEqual(branch.fen(), game.fen())
        self.assertEqual(branch.move_stack, game.move_stack)
        self.assertEqual(branch.legal_moves(), game.legal_moves())

        branch.pop()
        branch.push("c11c9")
        self.assertEqual([m.uci() for m in game.move_stack], SHUFFLE[:2])
        game.push(SHUFFLE[2])
        self.assertEqual([m.uci() for m in branch.move_stack], ["j2j3", "c11c9"])

    def test_copy_preserves_repetition_history(self) -> None:
        game = play(Game(QUIET), SHUFFLE * 2)
        branch = game.copy()
        play(branch, SHUFFLE)
        outcome = branch.outcome()
        assert outcome is not None
        self.assertEqual(outcome.termination, Termination.REPETITION)
        self.assertIsNone(game.outcome())

        finished = branch.copy()
        branch.pop()
        self.assertIsNone(branch.outcome())
        self.assertEqual(finished.outcome(), outcome)
        self.assertEqual(finished.legal_moves(), [])


class Repetition(unittest.TestCase):
    def test_fourfold_is_a_draw(self) -> None:
        g = play(Game(QUIET), SHUFFLE * 3)
        outcome = g.outcome()
        assert outcome is not None
        self.assertEqual(outcome.termination, Termination.REPETITION)
        self.assertIsNone(outcome.winner)
        g.pop()
        self.assertIsNone(g.outcome())

    def test_perpetual_check_loses(self) -> None:
        g = Game(CHECKS)
        g.push("g2a2")
        g.push("a12b12")
        cycle = ["a2b2", "b12a12", "b2a2", "a12b12"]
        for m in cycle * 4:
            if g.is_game_over():
                break
            g.push(m)
        outcome = g.outcome()
        assert outcome is not None
        self.assertEqual(outcome.termination, Termination.PERPETUAL)
        self.assertEqual(outcome.winner, Color.GOTE)

    def test_jcsa_checker_must_deviate(self) -> None:
        g = Game(CHECKS, rules=JCSA)
        g.push("g2a2")
        g.push("a12b12")
        cycle = ["a2b2", "b12a12", "b2a2", "a12b12"]
        for m in cycle * 4:
            if Move.parse(m) not in g.legal_moves():
                break
            g.push(m)
        self.assertIsNone(g.outcome())
        self.assertEqual(g.turn, Color.SENTE)  # the checker is the one stopped
        self.assertGreater(len(g.legal_moves()), 0)

    def test_jcsa_quiet_repetition_is_a_draw(self) -> None:
        g = play(Game(QUIET, rules=JCSA), SHUFFLE * 3)
        outcome = g.outcome()
        assert outcome is not None
        self.assertEqual(outcome.termination, Termination.REPETITION)

    def test_strict_forbids_the_fourth_occurrence(self) -> None:
        g = play(Game(QUIET, rules=Rules(repetition="strict")), (SHUFFLE * 3)[:-1])
        self.assertFalse(g.is_check())
        with self.assertRaises(IllegalMoveError):
            g.push("c10c11")

    def test_mutual_passing_cannot_loop(self) -> None:
        fen = "k11/12/6n5/12/12/12/12/12/12/5N6/12/11K w - 1"
        for rules, last_allowed in ((JCSA, 6), (Rules(repetition="strict"), 5)):
            with self.subTest(rules=rules.repetition):
                g = play(Game(fen, rules=rules), (["f3f4f3", "g10g9g10"] * 3)[:last_allowed])
                passes = [m for m in g.position.legal_moves() if g.position.is_pass(m)]
                self.assertTrue(passes)
                repeat = Move.parse(["f3f4f3", "g10g9g10"][last_allowed % 2])
                self.assertIn(repeat, passes)
                self.assertNotIn(repeat, g.legal_moves())

    def test_jcsa_switching_passing_pieces_does_not_change_who_must_deviate(self) -> None:
        fen = "k11/12/6nG4/12/12/12/2+Og8/12/12/5N6/12/11K w - 1"
        # Sente first passes with the promoted kirin, which threatens a capture.
        # On later turns Sente passes with the lion on f3, which has no target.
        g = play(
            Game(fen, rules=JCSA),
            ["c6c7c6", "g10g9g10", "f3f4f3", "g10g9g10", "f3f4f3", "g10g9g10"],
        )
        self.assertIsNone(g.outcome())
        self.assertIn(Move.parse("f3f4f3"), g.position.legal_moves())
        self.assertFalse(any(g.position.is_pass(move) for move in g.legal_moves()))


class RuleSwitches(unittest.TestCase):
    def test_lance_on_last_rank(self) -> None:
        fen = "11k/L11/12/12/12/12/12/12/12/12/12/K11 w - 1"
        move = Move.parse("a11a12+")
        self.assertIn(move, Position.from_fen(fen, LISHOGI).legal_moves())
        self.assertNotIn(move, Position.from_fen(fen, JCSA).legal_moves())

    def test_okazaki(self) -> None:
        # g5 is where a lion has just fallen; the lion on b8 is unprotected
        fen = "11k/12/12/12/1n5R4/12/12/6g5/12/12/12/K11 w g5 1"
        move = Move.parse("h8b8")
        self.assertNotIn(move, Position.from_fen(fen, LISHOGI).legal_moves())
        self.assertIn(move, Position.from_fen(fen, JCSA).legal_moves())


class Text(unittest.TestCase):
    def test_move_round_trip(self) -> None:
        for text in ("a1a2", "l12l11+", "g10f11g10", "j4j5j6"):
            m = Move.parse(text)
            self.assertEqual(m.uci(), text)
            self.assertEqual(Move.parse(m.usi()), m)
        for bad in ("", "a0a1", "m1a1", "a13a1", "a1a2a3+", "a1a2 "):
            with self.assertRaises(ValueError):
                Move.parse(bad)

    def test_bad_fen(self) -> None:
        for bad in (
            "",
            "12/12 w",
            "13/12/12/12/12/12/12/12/12/12/12/12 w",
            "11z/12/12/12/12/12/12/12/12/12/12/12 w",
        ):
            with self.assertRaises(ValueError):
                Position.from_fen(bad)
        self.assertFalse(validate_fen("12/12/12/12/12/12/12/12/12/12/12/K11 w"))

    def test_notation(self) -> None:
        self.assertEqual(san(Position.from_fen(), Move.parse("a4a5")), "P-12h")
        fen = "11k/12/12/12/12/3pp7/3N8/12/12/12/12/K11 w - 1"
        for move, result in (("d6d7d6", "Lnx!9f"), ("d6d7e7", "Lnx9fx8f"), ("d6c6d6", "--")):
            self.assertEqual(san(Position.from_fen(fen), Move.parse(move)), result)

    def test_dragon_notation_and_passes(self) -> None:
        pos = Position.from_fen("11k/12/12/12/12/12/12/12/1D2H2+D2+H1/12/12/K11 w - 1")
        for text, expected in (
            ("b4b5", "D-11h"),
            ("e4e5", "H-8h"),
            ("h4h5", "+D-5h"),
            ("k4k5", "+H-2h"),
            ("h4i5h4", "--"),
            ("k4k5k4", "--"),
        ):
            with self.subTest(move=text):
                move = Move.parse(text)
                self.assertIn(move, pos.legal_moves())
                self.assertEqual(san(pos, move), expected)

    def test_notation_disambiguates_by_final_square(self) -> None:
        rooks = Position.from_fen("11k/12/12/12/12/12/2R1R7/12/12/12/12/K11 w - 1")
        self.assertEqual(san(rooks, Move.parse("c6d6")), "R10g-9g")

        eagles = Position.from_fen("11k/12/12/12/12/3p8/2+D1+D7/12/12/12/12/K11 w - 1")
        move = Move.parse("c6d7c6")
        self.assertIn(move, eagles.legal_moves())
        self.assertEqual(san(eagles, move), "+Dx!9f")

    def test_validate_custom_fen(self) -> None:
        top = "1r9k/12/12/12/12/12/12/12/12/12/12/"
        self.assertTrue(validate_fen(top + "+E10R w f9 12"))
        for invalid in (
            "KK10 w - 1",
            "+E+E10 w - 1",
            "K11 w - 0",
            "K11 w - -3",
            "K011 w - 1",
            "K11 w - 10000",
        ):
            self.assertFalse(validate_fen(top + invalid))


class RandomGames(unittest.TestCase):
    def test_invariants(self) -> None:
        rng = random.Random(1)
        for _ in range(3):
            g = Game()
            fens = [g.fen()]
            while not g.is_game_over() and len(fens) < 600:
                g.push(rng.choice(g.legal_moves()))
                self.assertEqual(Position.from_fen(g.fen()).fen(), g.fen())
                self.assertEqual(Position.from_sfen(g.sfen()).fen(), g.fen())
                fens.append(g.fen())
            while len(fens) > 1:
                g.pop()
                fens.pop()
                self.assertEqual(g.fen(), fens[-1])


if __name__ == "__main__":
    unittest.main()
