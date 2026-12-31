# chushogi: Chu shogi rules for Python

Pure Python 3.14+, no dependencies. Default rules follow lishogi's engine.

```python
from chushogi import Game, JCSA

g = Game()  # or Game(fen), Game(sfen=...), Game(rules=JCSA)
g.legal_moves()  # [Move, ...], empty when the game is over
g.push("a4a5")  # UCI style; lishogi USI ("12i12h") also accepted
g.fen(), g.sfen()
g.is_check(), g.outcome()  # Outcome(termination, winner) with .result, or None
branch = g.copy()  # try moves or takebacks without changing g
g.pop()
```

`Game.copy()` preserves the full move history, including repetition and perpetual
attack, without replaying it. Each game has its own move stack. They share existing
positions, so treat `game.position` as read-only.

## Text formats

* Move: files a-l left to right, ranks 1-12 from Sente. `+` = promotion.
  Two-leg lion/falcon/eagle moves list three squares: `g5g6g7`; capture without
  moving (igui) is `g5g6g5`; a pass (jitto) is the same through an empty square.
* FEN: `placement w|b lion-square|- movenumber`, **w = Sente**.
* SFEN (lishogi): **b = Sente**.
* `san()` uses Lishogi's Western engine notation, including `P-8h`, `D-11h`,
  `H-8h`, `Lnx9fx8f`, `Lnx!9f`, `--` for a pass, and `Px7d=` when declining
  promotion.

## What is implemented

* All pieces and promotions, jumps, and lion / horned falcon / soaring eagle
  double moves.
* Promotion on entering the zone, on captures touching the zone, deferral, and
  the last-rank chance for pawns (and lances in the lishogi preset).
* Lion trading: adjacent capture, protected and hidden-protected lions,
  tsukegui, pawn/go-between exception, counter-strike ban, kirin promotion.
* Endings: all royals captured (king and prince), bare king, no legal move,
  repetition, perpetual check/attack, insufficient material.
* No obligation to answer check.

Not in a rules library (the server handles them): clocks, resignation, draw
agreement, touch-move. Handicap games work by passing their starting FEN.

## Rule presets

| switch                        | LISHOGI (default) | JCSA    |
|-------------------------------|-------------------|---------|
| lance_last_rank_promotion     | True              | False   |
| counterstrike_only_protected  | False             | True    |
| counterstrike_binds_lions     | False             | True    |
| bare_king                     | True              | True    |
| repetition                    | "lishogi"         | "jcsa"  |

`Rules(repetition="strict")` forbids any fourth occurrence unless in check.

JCSA caveats: the preset follows the Renmei's rule pages
(chushogi-renmei.com/kouza/rule.htm and rule_hosoku2004.htm) and Wikipedia's
summary of its repetition rule. `counterstrike_binds_lions` has no effect in
this preset: a lion may never take a protected distant lion anyway (tsukegui
aside). It only matters if `counterstrike_only_protected` is False.
The old "promoted gold"
endgame rule is not separate; the bare-king rule covers its usual cases.
Check these before advertising "official rules".

## Integration

`Game` tracks move history and adjudicates the default Lishogi rules. Use its
`legal_moves()`, `push()`, `pop()`, `outcome()`, `fen()`, and `sfen()` methods
in applications. `Move.uci()` and `Move.usi()` convert between the two move
formats. Use `validate_fen()` for game starts and `Position.from_fen()` when
reading an existing position, including after a royal capture.

## Verification

`python -m unittest discover -s tests -t .`

* lishogi's own test data: 287 move-count positions and 86 lion-rule
  assertions, all passing.
* Move-by-move comparison with shogiops 0.22.0: 9,762,150 moves in 112,148
  positions, from random games and lion-heavy random positions, with no move
  differences. One outcome differs: that release ignores bare-king when the
  winner has both king and prince; lishogi's server and this package do not.
  Run the comparison from a repository checkout with Node.js 22 or newer.

  ```sh
  npm ci --prefix tools/compare_shogiops
  python tools/compare_shogiops/compare.py    # --quick for a smoke run
  ```

  The tool installs shogiops, which is GPL-3; it is not part of the package.
* Repetition rules are covered only by this package's tests (shogiops does not
  track repetition).

## Development

All code in this project was produced with Claude and OpenAI Codex.
