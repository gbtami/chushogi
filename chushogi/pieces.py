"""Piece types, movement tables and board geometry.

Squares are integers 0..143 = row * 12 + col, seen from Sente:
row 0 is Sente's back rank, col 0 is Sente's left edge.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, IntEnum

SIZE = 12
NSQUARES = SIZE * SIZE


class Color(IntEnum):
    SENTE = 0  # moves first ("w" in a FEN, "b" in an SFEN)
    GOTE = 1

    @property
    def other(self) -> Color:
        return Color(1 - self)


class PieceType(Enum):
    """value = SFEN letters. ``+X`` is what piece ``X`` promotes to."""

    KING = "K"
    GOLD = "G"
    SILVER = "S"
    COPPER = "C"
    LEOPARD = "F"
    LANCE = "L"
    CHARIOT = "A"  # reverse chariot
    PAWN = "P"
    GO_BETWEEN = "I"
    TIGER = "T"  # blind tiger
    ELEPHANT = "E"  # drunk elephant
    KIRIN = "O"
    PHOENIX = "X"
    LION = "N"
    QUEEN = "Q"  # free king
    SIDE_MOVER = "M"
    VERTICAL_MOVER = "V"
    ROOK = "R"
    BISHOP = "B"
    HORSE = "H"  # dragon horse
    DRAGON = "D"  # dragon king
    # promoted pieces
    TOKIN = "+P"
    ELEPHANT_PROMOTED = "+I"
    VERTICAL_MOVER_PROMOTED = "+S"
    SIDE_MOVER_PROMOTED = "+C"
    ROOK_PROMOTED = "+G"
    BISHOP_PROMOTED = "+F"
    STAG = "+T"  # flying stag
    PRINCE = "+E"
    BOAR = "+M"  # free boar
    OX = "+V"  # flying ox
    DRAGON_PROMOTED = "+R"
    HORSE_PROMOTED = "+B"
    FALCON = "+H"  # horned falcon
    EAGLE = "+D"  # soaring eagle
    WHALE = "+A"
    WHITE_HORSE = "+L"
    LION_PROMOTED = "+O"
    QUEEN_PROMOTED = "+X"


PT = PieceType
PROMOTIONS: dict[PieceType, PieceType] = {
    pt: PieceType("+" + pt.value)
    for pt in PieceType
    if not pt.value.startswith("+") and pt not in (PT.KING, PT.LION, PT.QUEEN)
}
ROYALS = frozenset((PT.KING, PT.PRINCE))
LIONS = frozenset((PT.LION, PT.LION_PROMOTED))
PAWNLIKE = frozenset((PT.PAWN, PT.GO_BETWEEN))
LANCE_AND_PAWN = frozenset((PT.PAWN, PT.LANCE))  # can get stuck on the last rank

# Western abbreviations used in Lishogi notation
_ABBREV = {
    "K": "K",
    "G": "G",
    "S": "S",
    "C": "C",
    "F": "FL",
    "L": "L",
    "A": "RC",
    "P": "P",
    "I": "GB",
    "T": "BT",
    "E": "DE",
    "O": "Kr",
    "X": "Ph",
    "N": "Ln",
    "Q": "FK",
    "M": "SM",
    "V": "VM",
    "R": "R",
    "B": "B",
    "H": "H",
    "D": "D",
}


@dataclass(frozen=True, eq=False)  # interned: compare and hash by identity
class Piece:
    color: Color
    type: PieceType

    @property
    def sfen(self) -> str:
        s = self.type.value
        return s if self.color == Color.SENTE else s.lower()

    @property
    def abbrev(self) -> str:
        v = self.type.value
        return ("+" if v.startswith("+") else "") + _ABBREV[v[-1]]

    def __repr__(self) -> str:
        return f"Piece({self.color.name}, {self.type.name})"


PIECES: dict[tuple[Color, PieceType], Piece] = {
    (c, t): Piece(c, t) for c in Color for t in PieceType
}

# ---------------------------------------------------------------- movement
# Directions are (dcol, drow) from the mover's point of view; drow>0 = forward.
_DIR = {
    "F": (0, 1),
    "B": (0, -1),
    "L": (-1, 0),
    "R": (1, 0),
    "FL": (-1, 1),
    "FR": (1, 1),
    "BL": (-1, -1),
    "BR": (1, -1),
}
_ALL = "F B L R FL FR BL BR"
_ORTH = "F B L R"
_DIAG = "FL FR BL BR"
_GOLD = "F B L R FL FR"


def _d(spec: str) -> list[tuple[int, int]]:
    return [_DIR[x] for x in spec.split()]


_KIRIN_JUMPS = [(0, 2), (0, -2), (2, 0), (-2, 0)]
_PHOENIX_JUMPS = [(2, 2), (2, -2), (-2, 2), (-2, -2)]
_LION_AREA = [(dc, dr) for dc in range(-2, 3) for dr in range(-2, 3) if (dc, dr) != (0, 0)]

# type -> (single steps and jumps, sliding directions)
_MOVES: dict[PieceType, tuple[list[tuple[int, int]], list[tuple[int, int]]]] = {
    PT.KING: (_d(_ALL), []),
    PT.PRINCE: (_d(_ALL), []),
    PT.GOLD: (_d(_GOLD), []),
    PT.TOKIN: (_d(_GOLD), []),
    PT.SILVER: (_d("F FL FR BL BR"), []),
    PT.COPPER: (_d("F FL FR B"), []),
    PT.LEOPARD: (_d("F FL FR B BL BR"), []),
    PT.TIGER: (_d("B L R FL FR BL BR"), []),
    PT.ELEPHANT: (_d("F L R FL FR BL BR"), []),
    PT.ELEPHANT_PROMOTED: (_d("F L R FL FR BL BR"), []),
    PT.GO_BETWEEN: (_d("F B"), []),
    PT.PAWN: (_d("F"), []),
    PT.LANCE: ([], _d("F")),
    PT.CHARIOT: ([], _d("F B")),
    PT.SIDE_MOVER: (_d("F B"), _d("L R")),
    PT.SIDE_MOVER_PROMOTED: (_d("F B"), _d("L R")),
    PT.VERTICAL_MOVER: (_d("L R"), _d("F B")),
    PT.VERTICAL_MOVER_PROMOTED: (_d("L R"), _d("F B")),
    PT.ROOK: ([], _d(_ORTH)),
    PT.ROOK_PROMOTED: ([], _d(_ORTH)),
    PT.BISHOP: ([], _d(_DIAG)),
    PT.BISHOP_PROMOTED: ([], _d(_DIAG)),
    PT.HORSE: (_d(_ORTH), _d(_DIAG)),
    PT.HORSE_PROMOTED: (_d(_ORTH), _d(_DIAG)),
    PT.DRAGON: (_d(_DIAG), _d(_ORTH)),
    PT.DRAGON_PROMOTED: (_d(_DIAG), _d(_ORTH)),
    PT.QUEEN: ([], _d(_ALL)),
    PT.QUEEN_PROMOTED: ([], _d(_ALL)),
    PT.KIRIN: (_d(_DIAG) + _KIRIN_JUMPS, []),
    PT.PHOENIX: (_d(_ORTH) + _PHOENIX_JUMPS, []),
    PT.LION: (_LION_AREA, []),
    PT.LION_PROMOTED: (_LION_AREA, []),
    PT.BOAR: ([], _d("L R FL FR BL BR")),
    PT.OX: ([], _d("F B FL FR BL BR")),
    PT.STAG: (_d("L R FL FR BL BR"), _d("F B")),
    PT.WHALE: ([], _d("F B BL BR")),
    PT.WHITE_HORSE: ([], _d("F FL FR B")),
    # limited lion power: step or jump up to two along the marked line(s)
    PT.FALCON: ([(0, 1), (0, 2)], _d("B L R FL FR BL BR")),
    PT.EAGLE: ([(1, 1), (2, 2), (-1, 1), (-2, 2)], _d("F B L R BL BR")),
}


def _on_board(c: int, r: int) -> bool:
    return 0 <= c < SIZE and 0 <= r < SIZE


def distance(a: int, b: int) -> int:
    """King-move (Chebyshev) distance."""
    return max(abs(a % SIZE - b % SIZE), abs(a // SIZE - b // SIZE))


class _Table:
    """Precomputed geometry for one (color, piece type)."""

    __slots__ = ("steps", "rays", "double", "reach")

    def __init__(self, color: Color, pt: PieceType) -> None:
        sign = 1 if color == Color.SENTE else -1
        step_off, slide_dirs = _MOVES[pt]
        step_off = [(dc, dr * sign) for dc, dr in step_off]
        slide_dirs = [(dc, dr * sign) for dc, dr in slide_dirs]
        steps: list[tuple[int, ...]] = []
        rays: list[tuple[tuple[int, ...], ...]] = []
        double: list[tuple[tuple[int, tuple[int, ...]], ...]] = []
        reach: list[dict[int, tuple[int, ...]]] = []
        for sq in range(NSQUARES):
            c, r = sq % SIZE, sq // SIZE

            def at(dc: int, dr: int, *, file: int = c, rank: int = r) -> int | None:
                return (rank + dr) * SIZE + file + dc if _on_board(file + dc, rank + dr) else None

            s = tuple(t for t in (at(*o) for o in step_off) if t is not None)
            rs = []
            for dc, dr in slide_dirs:
                path: list[int] = []
                k = 1
                while (t := at(dc * k, dr * k)) is not None:
                    path.append(t)
                    k += 1
                if path:
                    rs.append(tuple(path))
            # two-leg "lion moves": (first square, possible second squares)
            legs = []
            if pt in LIONS:
                for m in s:
                    if distance(sq, m) == 1:
                        second = [t for t in s if distance(m, t) == 1]
                        legs.append((m, tuple(second) + (sq,)))
            elif pt in (PT.FALCON, PT.EAGLE):
                lines = [(0, 1)] if pt == PT.FALCON else [(1, 1), (-1, 1)]
                for dc, dr in lines:
                    m = at(dc, dr * sign)
                    if m is None:
                        continue
                    far = at(2 * dc, 2 * dr * sign)
                    legs.append((m, ((far,) if far is not None else ()) + (sq,)))
            # every square attacked from sq -> squares that must be empty
            reach_map: dict[int, tuple[int, ...]] = {t: () for t in s}
            for ray in rs:
                for i, t in enumerate(ray):
                    reach_map[t] = ray[:i]
            steps.append(s)
            rays.append(tuple(rs))
            double.append(tuple(legs))
            reach.append(reach_map)
        self.steps, self.rays, self.double, self.reach = steps, rays, double, reach


TABLES: dict[Piece, _Table] = {p: _Table(p.color, p.type) for p in PIECES.values()}
