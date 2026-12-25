/*
 * rules.js - the game rules a player opens with the (i) button: how to play, the paytable at every depth, each feature,
 * the bonus buys and the RTP. Every number comes from the engine (/api/slot/paytable -> rules, config/game_rules.py);
 * nothing is typed here twice. Opens from any [aria-label="Game rules"] button; Escape, the X or the backdrop close it.
 */
(function (root) {
  'use strict';
  const doc = root.document;
  const TILE = { HIGH_LEVIATHAN: 0, HIGH_ANGLER: 1, HIGH_VIPER: 2, HIGH_SQUID: 3, MID_HELMET: 4, MID_COMPASS: 5, WILD_MAW: 6, DEAD_SEDIMENT: 8,
    LOW_A: 9, LOW_K: 10, LOW_Q: 11, LOW_J: 12, LOW_10: 13 };
  const NAME = { HIGH_LEVIATHAN: 'Leviathan', HIGH_SQUID: 'Phantom Squid', HIGH_ANGLER: 'Angler', HIGH_VIPER: 'Viperfish', MID_COMPASS: 'Compass',
    MID_HELMET: 'Dive Helmet', LOW_A: 'A', LOW_K: 'K', LOW_Q: 'Q', LOW_J: 'J', LOW_10: '10' };
  const css = `
.rules{position:fixed;inset:0;z-index:9000;display:flex;align-items:center;justify-content:center;background:rgba(0,3,6,.8);font-family:'Chakra Petch',sans-serif;color:#c9dce3}
.rulesBox{width:min(980px,94vw);height:min(860px,92vh);display:flex;flex-direction:column;background:#040b10;border:1px solid rgba(63,245,255,.22);border-radius:14px;overflow:hidden}
.rulesHead{display:flex;align-items:center;justify-content:space-between;padding:14px 20px;border-bottom:1px solid rgba(63,245,255,.16)}
.rulesHead h2{margin:0;font-size:20px;letter-spacing:.14em;color:#fff}
.rules button{font:inherit;color:#c9dce3;background:none;border:1px solid rgba(63,245,255,.25);border-radius:8px;padding:8px 14px;min-height:40px;cursor:pointer}
.rules button:focus-visible{outline:2px solid #3ff5ff;outline-offset:2px}
.rules button[aria-pressed=true]{background:rgba(63,245,255,.16);color:#fff}
.rulesNav{display:flex;flex-wrap:wrap;gap:6px;padding:12px 20px;border-bottom:1px solid rgba(63,245,255,.1)}
.rulesBody{overflow-y:auto;padding:6px 20px 32px;font-size:16px;line-height:1.6}
.rulesBody h3{margin:28px 0 8px;font-size:18px;letter-spacing:.06em;color:#fff}
.rulesBody p{margin:0 0 10px;max-width:70ch}
.rulesBody ul{margin:0 0 10px;padding-left:20px;max-width:70ch}
.rulesPays{display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:8px;margin:12px 0}
.rulesPay{display:flex;gap:12px;align-items:center;padding:8px;background:rgba(63,245,255,.04);border-radius:10px}
.rulesPay.off{opacity:.35}
.rulesPay i{flex:none;width:68px;height:68px;border-radius:8px;background-image:url(assets/atlas_mix_albedo.jpg);background-size:400% 400%}
.rulesPay b{color:#fff}.rulesPay span{display:block;font-variant-numeric:tabular-nums;font-size:14px;line-height:1.45}
.rulesT{overflow-x:auto}.rules table{border-collapse:collapse;width:100%;margin:8px 0 12px;font-size:15px;font-variant-numeric:tabular-nums}
.rules th,.rules td{text-align:left;padding:8px 12px 8px 0;border-bottom:1px solid rgba(63,245,255,.12)}.rules th{color:#8fb0bd;font-weight:600}`;
  const x = (v) => '×' + (+v).toLocaleString('en', { maximumFractionDigits: 2 });
  const pct = (v) => Math.round(v * 100) + '%';
  const money = (v) => v >= 1 ? v.toFixed(2) : v.toFixed(3);
  const table = (head, rows) => `<div class="rulesT"><table><tr>${head.map((h) => `<th>${h}</th>`).join('')}</tr>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</table></div>`;
  let box = null, back = null, level = 0;

  function pays(R) {
    const L = R.levels[level];
    const cards = Object.keys(NAME).map((k) => {
      const t = TILE[k], off = L.purged.includes(k);
      const rows = [3, 4, 5].concat(level === 5 ? [6] : []).filter((n) => n >= L.min_reels && R.pays[k][n] > 0)
        .map((n) => `<span>${n} reels &nbsp;${money(R.pays[k][n] * L.pay)}</span>`).join('');
      return `<div class="rulesPay${off ? ' off' : ''}"><i style="background-position:${(t % 4) * 100 / 3}% ${Math.floor(t / 4) * 100 / 3}%"></i><div><b>${NAME[k]}</b>${off ? '<span>not at this depth</span>' : rows}</div></div>`;
    }).join('');
    return `<div class="rulesNav" style="padding:0;border:0">${R.levels.map((l, i) => `<button data-lv="${i}" aria-pressed="${i === level}">${l.meters.toLocaleString('en')} m</button>`).join('')}</div>
      <p style="margin-top:10px">${L.name}: a win needs at least ${L.min_reels} reels in a row. Values are multiples of the base bet for one way.</p><div class="rulesPays">${cards}</div>`;
  }

  function html(R) {
    const f = R.feeding, m = R.measured || {}, L = R.levels;
    const mode = (k, n) => [n, x(R.costs[k]), m[k] ? m[k].rtp.toFixed(2) + '%' : R.target_rtp + '%', m[k] ? m[k].hit.toFixed(1) + '%' : ''];
    return `
<h3 id="r-play">How to play</h3>
<p>Choose a bet and press spin. The board has 5 reels and 5 rows: 3,125 ways to win. At the Core it grows to 6 reels and 15,625 ways.</p>
<ul><li>Matching symbols pay on adjacent reels from left to right, starting on reel 1.</li>
<li>A way's pay is multiplied by how many ways the symbol makes. All winning symbols pay together.</li>
<li>Winning symbols are destroyed, the rest fall and new ones drop in. The spin goes on until nothing pays.</li>
<li>The Wild stands for every paying symbol.</li>
<li>Dead Sediment pays nothing and blocks its cell.</li></ul>
<h3 id="r-pay">Paytable</h3><div id="rulesPayBox">${pays(R)}</div>
<h3 id="r-dive">The descent</h3>
<p>Symbols in a win add pressure points: ${NAME.MID_HELMET} and ${NAME.MID_COMPASS} ${R.points.MID_HELMET}, predators ${R.points.HIGH_VIPER}, the Leviathan ${R.points.HIGH_LEVIATHAN}, and 1 more when a Wild took part. Enough points take you down a level and award free spins, played at the new depth.</p>
${table(['Depth', 'Points', 'Free spins', 'Symbols removed', 'Win needs'], L.map((l) => [`${l.name}, ${l.meters.toLocaleString('en')} m`, l.points, l.spins ? '+' + l.spins : '', l.purged.map((s) => NAME[s]).join(' '), l.min_reels + ' reels']))}
<p>Each level descended in the round adds ${x(R.pressure_per_level)} to the win multiplier, up to ${x(R.pressure_cap)}. A bought bonus starts from ×1 at its own depth. The next paid spin starts at the surface again.</p>
<h3 id="r-feat">Features</h3>
<p><b>The Leviathan's help.</b> Below the surface, when nothing pays, the eye may open and turn symbols wild. It can come once per spin, down to 8,000 m: always on the spin that reaches a new depth, on ${pct(R.lifeline_free)} of the other free spins, and on ${pct(R.lifeline_xbet)} of xBet's paid spins.</p>
<ul><li>500 m: one Wild, and the low symbols beside it become equipment.</li><li>2,000 m: two Wilds, and the equipment beside them becomes predators.</li>
<li>5,000 m: a 2×2 block of Wilds, one of them carrying ×2, ×3 or ×5.</li><li>8,000 m: a 3×3 block with a ×3 Wild at its centre and predators around it.</li></ul>
<p><b>The Undertow.</b> When nothing pays, a small block may sink and new symbols surface in its place. At most once per spin.</p>
<p><b>The Lure.</b> At the start of a spin the lure may light up to three cells on reels 1 to 3 with ×2, ×3 or ×5. A win through lit cells is multiplied by their sum. In free spins, unused lights stay on. One cell can hold up to ${x(R.lure_cap)}.</p>
<p><b>Hydrothermal vents.</b> From 5,000 m, reels 2, 3 and 4 may erupt with ×2, ×3 or ×5. A way that crosses several vents multiplies them together.</p>
<p><b>Abyssal Pearls.</b> In a bought bonus, winning symbols may carry a pearl. Five pearls take the round straight to the Core.</p>
<p><b>Crush depth.</b> A base spin that stays at the surface and returns less than ${x(R.crush)} the bet pays nothing.</p>
<h3 id="r-core">The Core: the Hunger</h3>
<p>At 11,000 m the Leviathan is on the board as a block of Wilds and moves on every free spin. Ways through it pay at its multiplier, other ways at ×2. The multiplier grows by ${f.step} each spin, up to ${x(f.cap)}. Any light under the block is eaten and added to it for the rest of the round.</p>
<p>It eats the predators it lands on, and grows:</p>
${table(['Predators eaten', 'Size', 'Multiplier starts at', 'Extra spins'], f.sizes.map((s, i) => [i ? f.at[i - 1] : 'Start', s.join('×'), x(f.mult[i]), i ? '+' + f.spins : '']).concat([[f.at[2], 'The whole board', x(f.mult[2]), 'one last spin']]))}
<h3 id="r-buy">xBet and bonus buys</h3>
${table(['Mode', 'Price', 'What you get'], [
      ['Abyssal Sonar (xBet)', x(R.costs.XBET_SONAR_2X), 'Every paid spin starts at 500 m, without the 10s.'],
      ['Abyssal Descent', x(R.costs.STANDARD_BONUS_100X), '6 free spins at 5,000 m, with the vents open.'],
      ['Mystery Trench', x(R.costs.MYSTERY_BUY_200X), '60% Abyssal Descent, 40% Leviathan Awakening.'],
      ['Leviathan Awakening', x(R.costs.ULTRA_BONUS_350X), '8 free spins at the Core, on 6 reels.']])}
<p>Prices are multiples of the base bet. A bonus often returns less than its price.</p>
<h3 id="r-rtp">Return to player</h3>
<p>The design target is ${R.target_rtp}% in every mode. The table shows what simulation measured. These are averages over very many rounds: a single session can end far above or below them.</p>
${table(['Mode', 'Price', 'Measured RTP', 'Rounds that pay'], [mode('NONE', 'Base game'), mode('XBET_SONAR_2X', 'xBet'), mode('STANDARD_BONUS_100X', 'Abyssal Descent'), mode('MYSTERY_BUY_200X', 'Mystery Trench'), mode('ULTRA_BONUS_350X', 'Leviathan Awakening')])}
<p>High volatility. The most a round can pay is ${R.max_win.toLocaleString('en')} times the base bet; the round ends when it is reached. Each result is random and does not depend on earlier rounds.</p>
<p>This is a demo with play money. 18+.</p>`;
  }

  function close() { if (box) { box.remove(); box = null; doc.removeEventListener('keydown', key, true); if (back && back.focus) back.focus(); } }
  function key(e) {
    e.stopPropagation();                                  // the game's own keys (space = spin) must not act behind the panel
    if (e.key === 'Escape') { close(); return; }
    if (e.key === 'Tab') {
      const b = [...box.querySelectorAll('button')], i = b.indexOf(doc.activeElement);
      if (e.shiftKey ? i <= 0 : i === b.length - 1) { e.preventDefault(); b[e.shiftKey ? b.length - 1 : 0].focus(); }
    }
  }
  async function open(from) {
    if (box) return;
    back = from || null;
    box = doc.createElement('div'); box.className = 'rules'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', 'Game rules');
    const nav = [['play', 'How to play'], ['pay', 'Paytable'], ['dive', 'Descent'], ['feat', 'Features'], ['core', 'The Core'], ['buy', 'Bonus buys'], ['rtp', 'RTP']];
    box.innerHTML = `<style>${css}</style><div class="rulesBox"><div class="rulesHead"><h2>GAME RULES</h2><button data-x>Close</button></div>
      <div class="rulesNav">${nav.map(([k, t]) => `<button data-to="r-${k}">${t}</button>`).join('')}</div><div class="rulesBody" tabindex="-1">Loading the rules…</div></div>`;
    const me = box, body = box.querySelector('.rulesBody'); let R = null;
    box.addEventListener('click', (e) => {
      const b = e.target.closest('button');
      if (e.target === me || (b && 'x' in b.dataset)) return close();
      if (!b || !R) return;
      if (b.dataset.to) { const h = body.querySelector('#' + b.dataset.to); body.scrollTop += h.getBoundingClientRect().top - body.getBoundingClientRect().top - 12; }
      if (b.dataset.lv) { level = +b.dataset.lv; body.querySelector('#rulesPayBox').innerHTML = pays(R); body.querySelector(`[data-lv="${level}"]`).focus(); }
    });
    doc.body.appendChild(box); doc.addEventListener('keydown', key, true); box.querySelector('[data-x]').focus();
    try { R = (await (await fetch('/api/slot/paytable')).json()).rules; body.innerHTML = html(R); }
    catch (e) { R = null; body.textContent = 'The rules could not be loaded from the game server. Close this panel and try again.'; }
  }
  doc.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('[aria-label="Game rules"]'); if (b && b.tagName === 'BUTTON') open(b); });
  root.Rules = { open, close };
})(window);
