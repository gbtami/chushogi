"""Chu shogi rules in pure Python (no dependencies, Python 3.10+)."""

from .game import Game, IllegalMoveError, Outcome, Termination
from .move import Move, parse_uci_square, parse_usi_square, uci_square, usi_square
from .notation import san
from .pieces import PIECES, Color, Piece, PieceType
from .position import START_FEN, START_SFEN, Position, perft, validate_fen
from .rules import JCSA, LISHOGI, Rules

__all__ = [
    "JCSA",
    "LISHOGI",
    "PIECES",
    "START_FEN",
    "START_SFEN",
    "Color",
    "Game",
    "IllegalMoveError",
    "Move",
    "Outcome",
    "Piece",
    "PieceType",
    "Position",
    "Rules",
    "Termination",
    "parse_uci_square",
    "parse_usi_square",
    "perft",
    "san",
    "uci_square",
    "usi_square",
    "validate_fen",
]
