"""Switches for the points on which rule authorities differ."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rules:
    # A lance that moved onto the last rank without capturing may promote there
    # (pawns always may).
    lance_last_rank_promotion: bool = True
    # "Okazaki rule": the counter-strike ban only shields a *protected* lion.
    counterstrike_only_protected: bool = False
    # The counter-strike ban also stops a lion from taking a non-adjacent lion
    # (except by tsukegui). False: it only stops non-lion pieces.
    counterstrike_binds_lions: bool = False
    # Win by leaving the opponent with a bare royal piece.
    bare_king: bool = True
    # "lishogi": 4-fold is a draw, a side that attacked throughout loses.
    # "jcsa":    the side obliged to deviate may not complete a 4-fold.
    # "strict":  nobody may complete a 4-fold (unless in check).
    repetition: str = "lishogi"

    def __post_init__(self) -> None:
        if self.repetition not in ("lishogi", "jcsa", "strict"):
            raise ValueError(f"unknown repetition rule: {self.repetition!r}")


LISHOGI = Rules()

# Japanese Chu Shogi Association (Chushogi Renmei) rules
JCSA = Rules(
    lance_last_rank_promotion=False,
    counterstrike_only_protected=True,
    counterstrike_binds_lions=True,
    repetition="jcsa",
)
