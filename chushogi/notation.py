"""Western notation: P-8h, Lnx7ix7j, Lnx!9d, +H-6c, Px7d=, --."""

from __future__ import annotations

from .move import Move, usi_square
from .position import Position


def san(position: Position, move: Move) -> str:
    """Notation for a legal ``move`` played in ``position``."""
    board = position.board
    piece = board[move.from_sq]
    if piece is None:
        raise ValueError(f"no piece for move {move}")
    if position.is_pass(move):
        return "--"

    def leg(sq: int) -> str:
        return ("x" if board[sq] is not None else "-") + usi_square(sq)

    if move.mid is None:
        text = leg(move.to_sq)
    elif move.to_sq == move.from_sq:  # igui: capture without moving
        text = "x!" + usi_square(move.mid)
    else:
        text = leg(move.mid) + leg(move.to_sq)

    # Lishogi disambiguates using single-step moves to the final square.
    origin = ""
    for sq, other in enumerate(board):
        if (
            other is piece
            and sq != move.from_sq
            and move.to_sq in position._destinations(sq, piece)
        ):
            origin = usi_square(move.from_sq)
            break

    suffix = ""
    if move.promotion:
        suffix = "+"
    elif move.mid is None and position.can_promote(
        piece, move.from_sq, move.to_sq, board[move.to_sq] is not None
    ):
        suffix = "="
    return f"{piece.abbrev}{origin}{text}{suffix}"
