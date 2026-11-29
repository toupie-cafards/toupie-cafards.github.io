// Relève la pose de repos de chaque partie animée de la Reine (position, rotation, échelle locales), telle que le jeu la construit.
// Blender part de ces valeurs exactes pour que ses animations collent au modèle du jeu. Serveur de test sur le port 8097 requis.
import fs from 'node:fs';
import { openChrome, sleep } from '../steam/cdp.mjs';
const { send, evaluate, close } = await openChrome({ lang: 'fr', width: 800, height: 600, port: 9611 });
try {
  await send('Page.navigate', { url: 'http://localhost:8097/index.html?test=1' });
  for (let i = 0; i < 200; i++) { await sleep(100); try { if (await evaluate('!!(window.__dbg && __dbg.makeBugMesh)')) break; } catch {} }
  await sleep(800);
  const json = await evaluate(`(() => { const d = __dbg, m = d.makeBugMesh({ id: 'reinenid' }, new d.THREE.Group()), out = {};
    m.group.traverse(o => { if (!/^Q_/.test(o.name)) return;
      out[o.name] = { parent: o.parent?.name || null, p: o.position.toArray(), r: [o.rotation.x, o.rotation.y, o.rotation.z], o: o.rotation.order, s: o.scale.toArray() }; });
    return JSON.stringify(out, null, 1); })()`);
  fs.writeFileSync(new URL('./repos-reine.json', import.meta.url), json);
  console.log(Object.keys(JSON.parse(json)).join(' '));
} finally { await close(); process.exit(0); }
