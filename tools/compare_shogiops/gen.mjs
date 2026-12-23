// Plays random Chu shogi games with shogiops and prints one JSON object per line.
//   node gen.mjs games <seed> <count>      games from the start position
//   node gen.mjs positions <seed> <file>   up to 8 plies from each SFEN in <file>
import { readFileSync, writeSync } from 'node:fs';
import { Chushogi, secondLionStepDests } from 'shogiops/position/rules/chushogi';
import { pieceCanPromote } from 'shogiops/position/util';
import { initialSfen, makeSfen, parseSfen } from 'shogiops/sfen';
import { makeSquareName as name } from 'shogiops/util';

const [mode, seedArg, source] = process.argv.slice(2);
let seed = Number(seedArg);
const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
const sfens = mode === 'positions' ? readFileSync(source, 'utf8').trim().split('\n') : null;
const games = sfens ? sfens.length : Number(source);
const maxPlies = sfens ? 8 : 1200;
const emit = record => {
  const line = Buffer.from(JSON.stringify(record) + '\n');
  for (let done = 0; done < line.length; ) {
    try {
      done += writeSync(1, line, done);
    } catch (error) {
      if (error.code !== 'EAGAIN') throw error; // the reader is just behind
    }
  }
};

for (let game = 0; game < games; game++) {
  const sfen = sfens ? sfens[game] : initialSfen('chushogi');
  let pos = parseSfen('chushogi', sfen, !sfens).unwrap();
  if (!(pos instanceof Chushogi)) throw new Error('not a Chu shogi position');
  const greed = 0.2 + random() * 0.7;
  emit({ start: sfen });
  for (let ply = 0; ply < maxPlies; ply++) {
    const moves = [];
    const objects = [];
    const captures = []; // captures and promotions, preferred to reach endgames
    for (const from of pos.board.byColor(pos.turn)) {
      const piece = pos.board.pieceAt(from);
      for (const to of pos.moveDests(from)) {
        const target = pos.board.pieceAt(to);
        const add = (move, text, interesting) => {
          moves.push(text);
          objects.push(move);
          if (interesting) captures.push(move);
        };
        add({ from, to }, name(from) + name(to), target);
        if (pieceCanPromote('chushogi')(piece, from, to, target))
          add({ from, to, promotion: true }, name(from) + name(to) + '+', true);
        if (['lion', 'lionpromoted', 'falcon', 'eagle'].includes(piece.role))
          for (const second of secondLionStepDests(pos, from, to)) {
            const takes = target || (second !== from && pos.board.pieceAt(second));
            add({ from, to: second, midStep: to }, name(from) + name(to) + name(second), takes);
          }
      }
    }
    const outcome = pos.outcome();
    emit({
      sfen: makeSfen(pos),
      moves,
      outcome: outcome ? [outcome.result, outcome.winner ?? null] : null,
    });
    if (outcome || !objects.length) break;
    const pool = captures.length && random() < greed ? captures : objects;
    const move = pool[Math.floor(random() * pool.length)];
    emit({ play: moves[objects.indexOf(move)] });
    pos = pos.play(move);
  }
}
