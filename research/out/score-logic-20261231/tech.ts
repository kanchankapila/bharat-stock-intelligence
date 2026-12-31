/** Read-only. Runs the live detectSignals/scoreSignals over the adjusted panel written by study.py. npx tsx tech.ts <cache> <shard> <shards> */
import 'dotenv/config';
import fs from 'node:fs';
import { detectSignals, scoreSignals } from '../../../src/server/technicalSignalsService';

const [C, shard, shards] = process.argv.slice(2);
const { syms, days } = JSON.parse(fs.readFileSync(`${C}/meta.json`, 'utf8')) as { syms: string[]; days: string[] };
const T = days.length;
const f32 = (n: string) => { const b = fs.readFileSync(`${C}/${n}.bin`); return new Float32Array(b.buffer, b.byteOffset, b.length / 4); };
const [O, H, L, Cl, V] = ['O', 'Hi', 'Lo', 'Cl', 'V'].map(f32);
const need = fs.readFileSync(`${C}/need.bin`);
const score = new Float32Array(syms.length * T).fill(NaN);
const vr = new Float32Array(syms.length * T).fill(NaN);
let calls = 0;
for (let s = Number(shard); s < syms.length; s += Number(shards)) {
  const rows: { date: string; open: number; high: number; low: number; close: number; volume: number }[] = [];
  for (let t = 0; t < T; t++) {
    const k = s * T + t;
    if (![O[k], H[k], L[k], Cl[k], V[k]].every(Number.isFinite)) continue;
    rows.push({ date: days[t], open: O[k], high: H[k], low: L[k], close: Cl[k], volume: V[k] });
    if (!need[k] || rows.length < 50) continue;
    const { signals, volumeRatio } = detectSignals(rows.slice(-205), syms[s], null);
    const x = signals.length ? scoreSignals(signals, new Map(), 'SIDEWAYS', null, 0) : 0;
    score[k] = x < 2 ? 0 : x;
    vr[k] = volumeRatio;
    if (++calls % 50000 === 0) console.log(`shard ${shard}: ${calls} calls, symbol ${s}/${syms.length}`);
  }
}
fs.writeFileSync(`${C}/score_${shard}.bin`, Buffer.from(score.buffer));
fs.writeFileSync(`${C}/vr_${shard}.bin`, Buffer.from(vr.buffer));
console.log(`shard ${shard} done: ${calls} calls`);
process.exit(0);
