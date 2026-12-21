"""Western (TSA) notation: P-8h, Lnx7ix7j, Lnx!9d, +H-6c, Px7d=, Ln--."""

from __future__ import annotations

from .move import Move, usi_square
from .position import Position


def san(position: Position, move: Move) -> str:
    """Notation for a legal ``move`` played in ``position``."""
    board = position.board
    piece = board[move.from_sq]
    if piece is None:
        raise ValueError(f"no piece for move {move}")

    def leg(sq: int) -> str:
        return ("x" if board[sq] is not None else "-") + usi_square(sq)

    if position.is_pass(move):
        text, key = "--", None
    elif move.mid is None:
        text, key = leg(move.to_sq), move.to_sq
    elif move.to_sq == move.from_sq:  # igui: capture without moving
        text, key = "x!" + usi_square(move.mid), move.mid
    else:
        second = leg(move.to_sq)
        text, key = leg(move.mid) + second, move.to_sq

    # add the origin square when another piece of the same kind could do it too
    origin = ""
    for sq, other in enumerate(board):
        if other is not piece or sq == move.from_sq:
            continue
        for m in position.moves_from(sq):
            clash = position.is_pass(m) if key is None else key in (m.to_sq, m.mid)
            if clash:
                origin = usi_square(move.from_sq)
                break
        if origin:
            break

    suffix = ""
    if move.promotion:
        suffix = "+"
    elif move.mid is None and position.can_promote(
        piece, move.from_sq, move.to_sq, board[move.to_sq] is not None
    ):
        suffix = "="
    return f"{piece.abbrev}{origin}{text}{suffix}"
