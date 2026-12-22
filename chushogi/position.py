"""A board position and move generation (everything that needs no game history,
apart from the pending lion counter-strike restriction which is stored here)."""

import re
from collections.abc import Callable, Iterator

from .move import Move, parse_uci_square, parse_usi_square, uci_square, usi_square
from .pieces import (
    LIONS,
    NSQUARES,
    PAWNLIKE,
    PIECES,
    PROMOTIONS,
    ROYALS,
    SIZE,
    TABLES,
    Color,
    Piece,
    PieceType,
    distance,
)
from .rules import LISHOGI, Rules

PT = PieceType

START_PLACEMENT = (
    "lfcsgekgscfl/a1b1txot1b1a/mvrhdqndhrvm/pppppppppppp/3i4i3/12/12/3I4I3/"
    "PPPPPPPPPPPP/MVRHDNQDHRVM/A1B1TOXT1B1A/LFCSGKEGSCFL"
)
START_FEN = f"{START_PLACEMENT} w - 1"
START_SFEN = f"{START_PLACEMENT} b - 1"

_TOKEN_RE = re.compile(r"([1-9][0-9]*)|(\+?[A-Za-z])")
_STEP_RE = re.compile(r"[1-9][0-9]*")

type PositionKey = tuple[tuple[Piece | None, ...], Color, int | None]


class Position:
    __slots__ = ("board", "turn", "lion_capture", "move_number", "rules")

    def __init__(
        self,
        board: tuple[Piece | None, ...],
        turn: Color = Color.SENTE,
        lion_capture: int | None = None,
        move_number: int = 1,
        rules: Rules = LISHOGI,
    ) -> None:
        self.board = board
        self.turn = turn
        # square where a non-lion took a lion on the previous ply, else None
        self.lion_capture = lion_capture
        self.move_number = move_number
        self.rules = rules

    # ------------------------------------------------------------ text forms
    @classmethod
    def from_fen(cls, fen: str = START_FEN, rules: Rules = LISHOGI) -> Position:
        """``<placement> <w|b> <lion-capture square|-> <move number>``,
        w = Sente. The last two fields are optional."""
        return cls._parse(fen, rules, "w", "b", parse_uci_square)

    @classmethod
    def from_sfen(cls, sfen: str = START_SFEN, rules: Rules = LISHOGI) -> Position:
        """lishogi's SFEN, where b = Sente."""
        return cls._parse(sfen, rules, "b", "w", parse_usi_square)

    @classmethod
    def _parse(
        cls, text: str, rules: Rules, sente: str, gote: str, square: Callable[[str], int]
    ) -> Position:
        fields = text.split()
        if not 2 <= len(fields) <= 4:
            raise ValueError(f"expected 2 to 4 fields: {text!r}")
        ranks = fields[0].split("/")
        if len(ranks) != SIZE:
            raise ValueError("expected 12 ranks")
        board: list[Piece | None] = [None] * NSQUARES
        for i, rank in enumerate(ranks):
            col, pos = 0, 0
            while pos < len(rank):
                m = _TOKEN_RE.match(rank, pos)
                if not m:
                    raise ValueError(f"bad rank: {rank!r}")
                pos = m.end()
                if m[1]:
                    col += int(m[1])
                    continue
                letters = m[2]
                try:
                    pt = PieceType(letters.upper())
                except ValueError:
                    raise ValueError(f"unknown piece: {letters!r}") from None
                if col >= SIZE:
                    raise ValueError(f"rank too long: {rank!r}")
                color = Color.SENTE if letters[-1].isupper() else Color.GOTE
                board[(11 - i) * SIZE + col] = PIECES[color, pt]
                col += 1
            if col != SIZE:
                raise ValueError(f"rank does not have 12 squares: {rank!r}")
        if fields[1] not in (sente, gote):
            raise ValueError(f"bad side to move: {fields[1]!r}")
        turn = Color.SENTE if fields[1] == sente else Color.GOTE
        lion = None
        if len(fields) > 2 and fields[2] != "-":
            lion = square(fields[2])
        if len(fields) > 3 and not _STEP_RE.fullmatch(fields[3]):
            raise ValueError(f"bad move number: {fields[3]!r}")
        number = int(fields[3]) if len(fields) > 3 else 1
        return cls(tuple(board), turn, lion, number, rules)

    def placement(self) -> str:
        ranks = []
        for r in range(11, -1, -1):
            out, empty = "", 0
            for p in self.board[r * SIZE : (r + 1) * SIZE]:
                if p is None:
                    empty += 1
                    continue
                if empty:
                    out, empty = out + str(empty), 0
                out += p.sfen
            ranks.append(out + (str(empty) if empty else ""))
        return "/".join(ranks)

    def fen(self) -> str:
        lion = "-" if self.lion_capture is None else uci_square(self.lion_capture)
        side = "w" if self.turn == Color.SENTE else "b"
        return f"{self.placement()} {side} {lion} {self.move_number}"

    def sfen(self) -> str:
        lion = "-" if self.lion_capture is None else usi_square(self.lion_capture)
        side = "b" if self.turn == Color.SENTE else "w"
        return f"{self.placement()} {side} {lion} {self.move_number}"

    def key(self) -> PositionKey:
        """Identity of the position for repetition purposes."""
        return (self.board, self.turn, self.lion_capture)

    def piece_at(self, square: int | str) -> Piece | None:
        if isinstance(square, str):
            square = parse_uci_square(square)
        return self.board[square]

    def __str__(self) -> str:
        rows = []
        for r in range(11, -1, -1):
            cells = (p.sfen if p else "." for p in self.board[r * 12 : r * 12 + 12])
            rows.append(f"{r + 1:>2} " + "".join(f"{c:>3}" for c in cells))
        rows.append("   " + "".join(f"{c:>3}" for c in "abcdefghijkl"))
        return "\n".join(rows)

    # ---------------------------------------------------------------- attacks
    def is_attacked(
        self,
        square: int,
        by: Color,
        removed: tuple[int, ...] = (),
        only: frozenset[PieceType] | None = None,
    ) -> bool:
        """Could ``by`` capture on ``square``? Squares in ``removed`` are treated
        as empty (this finds "hidden protectors")."""
        board = self.board
        for sq, p in enumerate(board):
            if p is None or p.color != by or sq in removed:
                continue
            if only is not None and p.type not in only:
                continue
            between = TABLES[p].reach[sq].get(square)
            if between is None:
                continue
            for b in between:
                if board[b] is not None and b not in removed:
                    break
            else:
                return True
        return False

    def royals(self, color: Color) -> list[int]:
        return [
            sq
            for sq, p in enumerate(self.board)
            if p is not None and p.color == color and p.type in ROYALS
        ]

    def is_check(self, color: Color | None = None) -> bool:
        """Is one of ``color``'s royals (default: side to move) attacked?"""
        color = self.turn if color is None else color
        return any(self.is_attacked(s, color.other) for s in self.royals(color))

    # --------------------------------------------------------- move generation
    def _targets(self, sq: int, piece: Piece) -> Iterator[int]:
        board, color, table = self.board, piece.color, TABLES[piece]
        for t in table.steps[sq]:
            q = board[t]
            if q is None or q.color != color:
                yield t
        for ray in table.rays[sq]:
            for t in ray:
                q = board[t]
                if q is None:
                    yield t
                    continue
                if q.color != color:
                    yield t
                break

    def _is_enemy_lion(self, square: int, color: Color) -> bool:
        q = self.board[square]
        return q is not None and q.color != color and q.type in LIONS

    def _counterstrike_banned(self, orig: int, dest: int, color: Color) -> bool:
        """May the lion on ``dest`` not be taken because a lion just fell?"""
        if self.lion_capture is None or dest == self.lion_capture:
            return False
        if not self._is_enemy_lion(dest, color):
            return False
        if self.rules.counterstrike_only_protected:
            return self.is_attacked(dest, color.other, removed=(orig,))
        return True

    def _destinations(self, sq: int, piece: Piece) -> list[int]:
        """Destinations of an ordinary one-leg move, lion rules applied."""
        color = piece.color
        out = []
        for t in self._targets(sq, piece):
            if self._is_enemy_lion(t, color):
                if piece.type in LIONS:
                    if distance(sq, t) > 1:
                        if self.is_attacked(t, color.other, removed=(sq,)):
                            continue
                        if self.rules.counterstrike_binds_lions and self._counterstrike_banned(
                            sq, t, color
                        ):
                            continue
                elif self._counterstrike_banned(sq, t, color):
                    continue
            out.append(t)
        return out

    def _second_leg_ok(self, sq: int, piece: Piece, mid: int, dest: int) -> bool:
        color = piece.color
        if dest == sq:
            return True
        target = self.board[dest]
        if target is not None and target.color == color:
            return False
        if not self._is_enemy_lion(dest, color):
            return True
        if piece.type not in LIONS:
            return not self._counterstrike_banned(sq, dest, color)
        if distance(sq, dest) <= 1:
            return True
        eaten = self.board[mid]
        if eaten is not None and eaten.type not in PAWNLIKE:
            return True  # tsukegui: something substantial was taken on the way
        if self.is_attacked(dest, color.other, removed=(sq, mid)):
            return False
        # a pawn or go-between taken on the way still counts as a protector
        if self.is_attacked(dest, color.other, removed=(sq,), only=PAWNLIKE):
            return False
        return not (
            self.rules.counterstrike_binds_lions and self._counterstrike_banned(sq, dest, color)
        )

    def can_promote(self, piece: Piece, orig: int, dest: int, capture: bool) -> bool:
        if piece.type not in PROMOTIONS:
            return False
        r0, r1 = orig // SIZE, dest // SIZE
        if piece.color == Color.GOTE:
            r0, r1 = 11 - r0, 11 - r1
        was_in, is_in = r0 >= 8, r1 >= 8
        if is_in and not was_in:
            return True
        if capture and (was_in or is_in):
            return True
        if r1 == 11:
            if piece.type == PT.PAWN:
                return True
            if piece.type == PT.LANCE:
                return self.rules.lance_last_rank_promotion
        return False

    def moves_from(self, sq: int) -> Iterator[Move]:
        piece = self.board[sq]
        if piece is None or piece.color != self.turn:
            return
        board = self.board
        dests = self._destinations(sq, piece)
        for t in dests:
            yield Move(sq, t)
            if self.can_promote(piece, sq, t, board[t] is not None):
                yield Move(sq, t, True)
        legs = TABLES[piece].double[sq]
        if legs:
            allowed = set(dests)
            for mid, seconds in legs:
                if mid not in allowed:
                    continue
                for t in seconds:
                    if self._second_leg_ok(sq, piece, mid, t):
                        yield Move(sq, t, False, mid)

    def legal_moves(self) -> list[Move]:
        """Moves allowed in this position. Chu shogi has no obligation to leave
        check. Repetition bans and game end are handled by ``Game``."""
        turn = self.turn
        return [
            m
            for sq, p in enumerate(self.board)
            if p is not None and p.color == turn
            for m in self.moves_from(sq)
        ]

    def attacks_enemy(self, sq: int) -> bool:
        """Does the piece on ``sq`` now threaten to capture something?"""
        piece = self.board[sq]
        if piece is None:
            return False
        # the pending counter-strike ban concerns the opponent, not this threat
        view = Position(self.board, self.turn, None, self.move_number, self.rules)
        return any(self.board[t] is not None for t in view._destinations(sq, piece))

    # ----------------------------------------------------------- making moves
    def apply(self, move: Move) -> Position:
        """Return the position after ``move``. The move is NOT validated."""
        board = list(self.board)
        piece = board[move.from_sq]
        if piece is None:
            raise ValueError(f"no piece on {uci_square(move.from_sq)}")
        lion = None
        if piece.type not in LIONS:
            for s in (move.to_sq, move.mid):
                if s is not None and self._is_enemy_lion(s, piece.color):
                    lion = s
                    break
        if move.mid is not None:
            board[move.mid] = None
        board[move.from_sq] = None
        if move.promotion:
            piece = PIECES[piece.color, PROMOTIONS[piece.type]]
        board[move.to_sq] = piece
        return Position(tuple(board), self.turn.other, lion, self.move_number + 1, self.rules)

    def is_pass(self, move: Move) -> bool:
        """ "Jitto": a two-leg move that changes nothing on the board."""
        return move.mid is not None and move.from_sq == move.to_sq and self.board[move.mid] is None


def validate_fen(fen: str) -> bool:
    """Check royal counts and the SFEN step-number range for a game start."""
    try:
        position = Position.from_fen(fen)
    except ValueError:
        return False
    if position.move_number > 9999:
        return False
    for color in Color:
        royals = [
            piece.type
            for piece in position.board
            if piece and piece.color == color and piece.type in ROYALS
        ]
        if not royals or len(royals) != len(set(royals)):
            return False
    return True


def perft(position: Position, depth: int) -> int:
    if depth == 0:
        return 1
    moves = position.legal_moves()
    if depth == 1:
        return len(moves)
    return sum(perft(position.apply(m), depth - 1) for m in moves)
