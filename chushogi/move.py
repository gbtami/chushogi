"""Move objects and their two text forms.

UCI style (pychess): files a-l left to right, ranks 1-12 from Sente's side,
e.g. ``e4e5``, ``g8g9+``, ``g5g6g7`` (two-leg lion move).
USI (lishogi): files 12-1, ranks a-l from the top, e.g. ``8i8h``, ``6f5e6f``.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

_UCI_SQ = r"([a-l](?:1[0-2]|[1-9]))"
_USI_SQ = r"((?:1[0-2]|[1-9])[a-l])"
_UCI_RE = re.compile(rf"{_UCI_SQ}{_UCI_SQ}{_UCI_SQ}?(\+)?")
_USI_RE = re.compile(rf"{_USI_SQ}{_USI_SQ}{_USI_SQ}?(\+)?")


def uci_square(sq: int) -> str:
    return f"{chr(ord('a') + sq % 12)}{sq // 12 + 1}"


def usi_square(sq: int) -> str:
    return f"{12 - sq % 12}{chr(ord('a') + 11 - sq // 12)}"


def parse_uci_square(s: str) -> int:
    if not re.fullmatch(_UCI_SQ, s):
        raise ValueError(f"bad square: {s!r}")
    return (int(s[1:]) - 1) * 12 + ord(s[0]) - ord("a")


def parse_usi_square(s: str) -> int:
    if not re.fullmatch(_USI_SQ, s):
        raise ValueError(f"bad square: {s!r}")
    return (11 - (ord(s[-1]) - ord("a"))) * 12 + 12 - int(s[:-1])


@dataclass(frozen=True, slots=True, weakref_slot=True)
class Move:
    from_sq: int
    to_sq: int
    promotion: bool = False
    mid: int | None = None  # first leg of a lion / falcon / eagle double move

    def _text(self, fmt: Callable[[int], str]) -> str:
        mid = "" if self.mid is None else fmt(self.mid)
        dest = fmt(self.to_sq)
        return f"{fmt(self.from_sq)}{mid}{dest}{'+' if self.promotion else ''}"

    def uci(self) -> str:
        return self._text(uci_square)

    def usi(self) -> str:
        return self._text(usi_square)

    def __str__(self) -> str:
        return self.uci()

    @classmethod
    def parse(cls, text: str) -> Move:
        """Accept either UCI style or USI (they cannot be confused)."""
        if m := _UCI_RE.fullmatch(text):
            square = parse_uci_square
        elif m := _USI_RE.fullmatch(text):
            square = parse_usi_square
        else:
            raise ValueError(f"cannot parse move: {text!r}")
        a, b, c, plus = m.groups()
        if c is None:
            return cls(square(a), square(b), bool(plus))
        if plus:
            raise ValueError(f"a two-leg move cannot promote: {text!r}")
        return cls(square(a), square(c), False, square(b))
