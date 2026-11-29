// Planches d'images d'une vidéo, pour juger une animation image par image : une image toutes les `pas` secondes,
// 16 par planche (4 × 4), chaque image marquée de son moment dans la vidéo.
// Usage : node tools/video/planches.mjs video.mp4 dossier [pas=0.25] [début=0] [fin=durée]
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync, spawnSync } from 'node:child_process';
import ffmpeg from 'ffmpeg-static';

const [video, out, pasArg, debArg, finArg] = process.argv.slice(2);
const pas = +(pasArg || 0.25), deb = +(debArg || 0);
const probe = spawnSync(ffmpeg, ['-i', video], { encoding: 'utf8' }).stderr;
const m = /Duration: (\d+):(\d+):([\d.]+)/.exec(probe);
const dur = m ? +m[1] * 3600 + +m[2] * 60 + +m[3] : 0;
const fin = finArg ? +finArg : dur;
fs.mkdirSync(out, { recursive: true });
const n = Math.floor((fin - deb) / pas);
let planche = 0;
for (let i = 0; i < n; i += 16) {
  const k = Math.min(16, n - i), t0 = deb + i * pas;
  const file = path.join(out, `planche-${String(++planche).padStart(2, '0')}.jpg`);
  // une image toutes les `pas` secondes, avec son moment (en secondes) écrit en jaune dans le coin
  const vf = `fps=${1 / pas},scale=480:-2,drawtext=text='%{pts\\:flt\\:${t0}}':x=8:y=8:fontsize=24:fontcolor=yellow:box=1:boxcolor=black@0.65,tile=4x4`;
  execFileSync(ffmpeg, ['-v', 'error', '-y', '-ss', String(t0), '-t', String(k * pas), '-i', video, '-vf', vf, '-frames:v', '1', file]);
  console.log(file, `${t0.toFixed(2)}–${(t0 + k * pas).toFixed(2)} s`);
}
