"""A game with history: repetition, perpetual attack and every way of ending."""

from dataclasses import dataclass
from enum import Enum

from .move import Move
from .pieces import LANCE_AND_PAWN, PAWNLIKE, ROYALS, Color, Piece, PieceType, distance
from .position import Position, PositionKey
from .rules import LISHOGI, Rules

PT = PieceType


class Termination(Enum):
    ROYALS_CAPTURED = "royals captured"
    BARE_KING = "bare king"
    STALEMATE = "no legal moves"
    PERPETUAL = "perpetual check or attack"
    REPETITION = "repetition"
    INSUFFICIENT_MATERIAL = "insufficient material"


@dataclass(frozen=True)
class Outcome:
    termination: Termination
    winner: Color | None  # None = draw

    @property
    def result(self) -> str:
        if self.winner is None:
            return "1/2-1/2"
        return "1-0" if self.winner == Color.SENTE else "0-1"


class IllegalMoveError(ValueError):
    pass


@dataclass(slots=True)
class _Node:
    position: Position
    key: PositionKey
    move: Move | None = None  # move that led here
    gave_check: bool = False
    attacking: bool = False
    passed: bool = False
    window: int = 0  # index of the oldest node that can still be repeated
    streak: tuple[int, int] = (0, 0)  # consecutive attacking moves per color
    cached_moves: dict[Move, None] | None = None
    cached_outcome: Outcome | None = None
    outcome_computed: bool = False


def _dead(piece: Piece, sq: int) -> bool:
    """A pawn or lance on the last rank can never move again."""
    return piece.type in LANCE_AND_PAWN and sq // 12 == (11 if piece.color == Color.SENTE else 0)


class Game:
    def __init__(
        self,
        fen: str | None = None,
        *,
        sfen: str | None = None,
        rules: Rules = LISHOGI,
    ) -> None:
        if sfen is not None:
            pos = Position.from_sfen(sfen, rules)
        elif fen:
            pos = Position.from_fen(fen, rules)
        else:
            pos = Position.from_fen(rules=rules)
        self.rules = rules
        self._nodes = [_Node(pos, pos.key())]

    def copy(self) -> Game:
        """Branch from this game with its rules and history, without replaying moves.

        The copy can push and pop independently, including moves made before the
        copy. Both games share existing positions, which should be treated as read-only.
        """
        other = Game.__new__(Game)
        other.rules = self.rules
        # A node's cached moves and outcome depend only on its own history prefix.
        other._nodes = self._nodes.copy()
        return other

    # ------------------------------------------------------------- accessors
    @property
    def position(self) -> Position:
        return self._nodes[-1].position

    @property
    def turn(self) -> Color:
        return self.position.turn

    @property
    def move_stack(self) -> list[Move]:
        return [n.move for n in self._nodes[1:] if n.move is not None]

    def fen(self) -> str:
        return self.position.fen()

    def sfen(self) -> str:
        return self.position.sfen()

    def is_check(self) -> bool:
        return self.position.is_check()

    # ------------------------------------------------------------ repetition
    def _occurrences(self, key: PositionKey) -> list[int]:
        nodes = self._nodes
        return [i for i in range(nodes[-1].window, len(nodes)) if nodes[i].key == key]

    def _obliged(self, cycle: list[_Node]) -> Color | None:
        """JCSA: which side has to deviate from this cycle (None = neither)."""
        last = cycle[-1]
        if last.passed:
            i = len(self._nodes) - 1
            if last is self._nodes[-1]:
                i -= 1
            if self._nodes[i].passed:
                # The run can start before this position's first occurrence.
                # A pass leaves existing threats in place, regardless of the piece used.
                while self._nodes[i - 1].passed:
                    i -= 1
                return self._nodes[i].position.turn.other
        by_side = {
            c: [n for n in cycle if n.position.turn != c] for c in Color
        }  # n.position.turn is the side that did NOT make the move into n
        checking = [c for c in Color if by_side[c] and all(n.gave_check for n in by_side[c])]
        if checking:
            return checking[0] if len(checking) == 1 else None
        attacking = [c for c in Color if any(n.attacking for n in by_side[c])]
        if len(attacking) == 1:
            return attacking[0]
        return None

    def _child(self, move: Move) -> _Node:
        parent = self._nodes[-1]
        before = parent.position
        after = before.apply(move)
        mover = before.turn
        piece_after = after.board[move.to_sq]
        assert piece_after is not None
        captures = (move.mid is not None and before.board[move.mid] is not None) or (
            move.from_sq != move.to_sq and before.board[move.to_sq] is not None
        )
        irreversible = move.promotion or piece_after.type in LANCE_AND_PAWN or captures
        gave_check = after.is_check()
        attacking = gave_check or after.attacks_enemy(move.to_sq)
        streak = list(parent.streak)
        streak[mover] = streak[mover] + 1 if attacking else 0
        return _Node(
            after,
            after.key(),
            move,
            gave_check,
            attacking,
            before.is_pass(move),
            len(self._nodes) if irreversible else parent.window,
            (streak[0], streak[1]),
        )

    def _banned_by_repetition(self, move: Move) -> bool:
        node = self._child(move)
        same = self._occurrences(node.key) if node.window != len(self._nodes) else []
        if len(same) < 3:
            return False
        if self.rules.repetition == "strict":
            return not self.position.is_check()
        cycle = self._nodes[same[0] + 1 :] + [node]
        return self._obliged(cycle) == self.turn

    def _playable(self) -> dict[Move, None]:
        node = self._nodes[-1]
        if node.cached_moves is None:
            moves = node.position.legal_moves()
            # with passes a cycle is two plies, so six earlier positions are enough
            if self.rules.repetition != "lishogi" and len(self._nodes) - node.window >= 6:
                moves = [m for m in moves if not self._banned_by_repetition(m)]
            node.cached_moves = dict.fromkeys(moves)
        return node.cached_moves

    # --------------------------------------------------------------- the end
    def _bared(self, color: Color) -> bool:
        """Has ``color`` been reduced to a bare royal, losing the game?"""
        pos = self.position
        ours: list[tuple[int, Piece]] = []
        theirs: list[int] = []
        their_royal = False
        for sq, p in enumerate(pos.board):
            if p is None:
                continue
            if p.color == color:
                if not _dead(p, sq):
                    ours.append((sq, p))
            else:
                their_royal |= p.type in ROYALS
                if p.type not in PAWNLIKE and not _dead(p, sq):
                    theirs.append(sq)
        if len(ours) != 1 or ours[0][1].type not in ROYALS:
            return False
        if len(theirs) < 2 or not their_royal:
            return False
        if pos.is_check(color.other):  # their royal can be taken at once
            return False
        # with only two pieces left, a capturable one next to us saves the draw
        return len(theirs) > 2 or all(distance(ours[0][0], s) != 1 for s in theirs)

    def _insufficient(self) -> bool:
        pos = self.position
        live = [p for sq, p in enumerate(pos.board) if p and not _dead(p, sq)]
        return (
            len(live) == 2
            and len(pos.royals(Color.SENTE)) == 1
            and len(pos.royals(Color.GOTE)) == 1
            and not pos.is_check(Color.SENTE)
            and not pos.is_check(Color.GOTE)
        )

    def _repetition_outcome(self) -> Outcome | None:
        node = self._nodes[-1]
        same = self._occurrences(node.key)
        if len(same) < 4:
            return None
        if self.rules.repetition == "lishogi":
            distance_back = (len(self._nodes) - 1 - same[0]) // 2
            attackers = [c for c in Color if node.streak[c] >= distance_back]
            if len(attackers) == 1:
                return Outcome(Termination.PERPETUAL, attackers[0].other)
            return Outcome(Termination.REPETITION, None)
        if self.rules.repetition == "jcsa" and self._obliged(self._nodes[same[0] + 1 :]) is None:
            return Outcome(Termination.REPETITION, None)
        return None

    def _compute_outcome(self) -> Outcome | None:
        pos = self.position
        if not pos.royals(pos.turn):
            return Outcome(Termination.ROYALS_CAPTURED, pos.turn.other)
        if self.rules.bare_king:
            for color in Color:
                if self._bared(color):
                    return Outcome(Termination.BARE_KING, color.other)
        if not self._playable():
            return Outcome(Termination.STALEMATE, pos.turn.other)
        if outcome := self._repetition_outcome():
            return outcome
        if self._insufficient():
            return Outcome(Termination.INSUFFICIENT_MATERIAL, None)
        return None

    def outcome(self) -> Outcome | None:
        node = self._nodes[-1]
        if not node.outcome_computed:
            node.cached_outcome = self._compute_outcome()
            node.outcome_computed = True
        return node.cached_outcome

    def is_game_over(self) -> bool:
        return self.outcome() is not None

    # ----------------------------------------------------------------- moving
    def legal_moves(self) -> list[Move]:
        """Empty once the game is over."""
        return [] if self.outcome() else list(self._playable())

    def is_legal(self, move: Move | str) -> bool:
        if isinstance(move, str):
            try:
                move = Move.parse(move)
            except ValueError:
                return False
        return self.outcome() is None and move in self._playable()

    def push(self, move: Move | str) -> Move:
        if isinstance(move, str):
            move = Move.parse(move)
        if self.outcome() is not None:
            raise IllegalMoveError("the game is over")
        if move not in self._playable():
            raise IllegalMoveError(f"illegal move {move} in {self.fen()}")
        self._nodes.append(self._child(move))
        return move

    def pop(self) -> Move:
        if len(self._nodes) == 1:
            raise IndexError("no move to take back")
        move = self._nodes.pop().move
        assert move is not None
        return move
