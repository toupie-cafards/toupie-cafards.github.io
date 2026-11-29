// Vérifie les animations Blender dans le vrai jeu (serveur de test sur le port 8097) :
// intro jouée jusqu'au bout et intro passée, cinématique du nid, attaques ratées et réussies, défaite, victoire,
// en français et en anglais, puis sans les fichiers .glb (le jeu doit revenir aux anciennes animations sans erreur).
import { openChrome, sleep } from '../steam/cdp.mjs';

const results = [];
async function run(lang, block) {
  const { send, evaluate, close, ws } = await openChrome({ lang, width: 1280, height: 720, port: 9640 + results.length });
  const errs = [];
  ws.addEventListener('message', e => {
    const m = JSON.parse(e.data);
    if (m.method === 'Runtime.exceptionThrown') errs.push(m.params.exceptionDetails.exception?.description?.split('\n').slice(0, 2).join(' '));
    if (m.method === 'Runtime.consoleAPICalled' && /error|warning/.test(m.params.type)) errs.push(m.params.type + ': ' + m.params.args.map(a => a.value ?? a.description).join(' ').slice(0, 200));
  });
  await send('Runtime.enable');
  await send('Network.enable');
  if (block) await send('Network.setBlockedURLs', { urls: ['*reine-anims.glb', '*cinematiques.glb'] });
  const go = async test => {
    await send('Page.navigate', { url: `http://localhost:8097/index.html?test=${test}&lang=${lang}` });
    for (let i = 0; i < 200; i++) { await sleep(100); try { if (await evaluate('!!(window.__dbg && __dbg.enterMode)')) break; } catch {} }
    await sleep(1500);
  };
  const ev = s => evaluate(`(() => { const d = __dbg; return JSON.stringify(${s}); })()`).then(JSON.parse);
  const log = (k, v) => results.push(`[${lang}${block ? ', sans .glb' : ''}] ${k} : ${typeof v === 'string' ? v : JSON.stringify(v)}`);
  try {
    // 1) intro jouée jusqu'au bout
    await go('vintro');
    await evaluate(`__dbg.enterMode('histoire', { forceIntro: true }); 1`);
    await sleep(400);
    log('intro, version Blender', await ev('d.introCine?.blender'));
    await sleep(10500);
    log('intro finie (plus de cinématique, lanceur visible)', await ev('[!d.introCine, d.launcher.visible, document.body.classList.contains("cine")]'));
    // 2) intro passée tout de suite
    await evaluate(`__dbg.enterMode('histoire', { forceIntro: true }); 1`);
    await sleep(1200);
    await evaluate(`document.getElementById('cineSkip').click(); 1`);
    await sleep(600);
    log('intro passée', await ev('[!d.introCine, d.launcher.visible, document.body.classList.contains("cine")]'));
    // 3) le nid : cinématique, attaques, défaite
    await go('boss');
    await evaluate(`__dbg.enterMode('histoire'); 1`);
    await sleep(400);
    log('nid, version Blender', await ev('[!!d.nest, d.nest?.boss?.queen?.mixer ? "reine Blender" : "reine ancienne"]'));
    await sleep(10500);
    await evaluate(`(() => { const d = __dbg; for (let i = 0; i < 14; i++) { document.getElementById('skipIntro')?.click(); document.getElementById('dialog')?.click(); } return 1; })()`);
    await sleep(1500);
    await evaluate(`__dbg.startQte('patte'); 1`); await sleep(800);
    log('attaque en cours', await ev('[!!d.qte, d.nest.boss.queen.cur || "?"]'));
    await sleep(2500); // le chrono passe : défi raté, une toupie détruite
    log('après attaque ratée', await ev('[!d.qte, d.nest.boss.queen.cur || "?", d.tops.filter(t => !t.nestKilled).length]'));
    await evaluate(`__dbg.startQte('combo'); 1`); await sleep(700);
    await evaluate(`(() => { const d = __dbg; for (const it of d.qte?.items || []) d.qteResolve(it, true); if (d.qte) d.endQte(); return 1; })()`);
    await sleep(300);
    log('après attaque parée', await ev('d.nest.boss.queen.cur || "?"'));
    // défaite : toutes les toupies détruites
    await evaluate(`(() => { const d = __dbg; for (const t of d.tops) { t.nestKilled = true; t.falling = 0.001; } return 1; })()`);
    await sleep(2500);
    log('défaite (dialogue affiché)', await ev('[!!d.nest?.over, document.getElementById("dialog").classList.contains("open")]'));
    // 4) victoire
    await go('boss');
    await evaluate(`__dbg.enterMode('histoire'); 1`);
    await sleep(1200); await evaluate(`document.getElementById('cineSkip').click(); 1`); await sleep(1500);
    await evaluate(`(() => { const d = __dbg; for (let i = 0; i < 14; i++) { document.getElementById('skipIntro')?.click(); } const b = d.bugs.find(o => o.boss); b.hp = 0; d.killBug(b); return 1; })()`);
    await sleep(1000);
    log('victoire : la Reine tombe', await ev('(() => { const b = d.bugs.find(o => o.boss); return b ? [b.queen.cur || "?", +b.dying.toFixed(2)] : "déjà partie"; })()'));
    await sleep(2200);
    log('victoire : la Reine a disparu', await ev('(() => { const b = d.bugs.find(o => o.boss); return b ? +b.group.scale.x.toFixed(2) : "partie"; })()'));
  } catch (e) { errs.push('TEST : ' + e.message); }
  log('erreurs', errs.length ? errs : 'aucune');
  await close();
}
await run('fr');
await run('en');
await run('fr', true);
console.log(results.join('\n'));
process.exit(0);
