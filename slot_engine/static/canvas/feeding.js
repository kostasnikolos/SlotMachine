/*
 * feeding.js - the Feeding: at the Core the Leviathan is on the board for the whole bonus (engine:
 * slot_engine/config/features.py E; events MAW_JUMP, MAW_EATS_LIGHT, and maw_multiplier on WIN_EVALUATION).
 * It jumps to a new place every spin, its multiplier climbs with every jump, it eats the predators it lands on, grows
 * when it has eaten enough, and on the last spin the scars it left open. This file shows what the engine decided.
 *
 *   Feeding.jump(d)        one MAW_JUMP: move, eat, tick the multiplier, grow, (last spin) open the scars. Resolves when shown.
 *   Feeding.win(coords, m) a win ran through it: the cells it used are spent for this spin, the multiplier is called
 *   Feeding.eatLight(d)    a Lure light under it was swallowed: +d.added to the multiplier
 *   Feeding.spinStart()    next spin: spent cells come back
 *   Feeding.end()          the round is over
 *
 * Art: assets/hero/lev_feed.png, the open jaws cut from the owner's approved `lev_jaws` painting. No frames, no plates:
 * the body is the painting, the multiplier is a bare numeral on it, the meter is a row of lights. ?feeding=0 hides it
 * (the engine still pays the same). Capture hook: window.__feeding.demo().
 */
(function (root) {
  'use strict';
  const OFF = /[?&]feeding=0(&|$)/.test(root.location.search);
  const RM = !!(root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches);
  // the same animal from the front at every size: its open jaws, larger each time it grows, and at full size the whole
  // ring of teeth with the lure burning in the throat (cut from the owner's approved hero paintings)
  // (rounds 4-5: different paintings read as animals swapping; it is ONE painting at every size, drawn closer as it grows)
  const ART = { 4: 'assets/hero/lev_feed.png?v=2', 6: 'assets/hero/lev_feed.png?v=2', 9: 'assets/hero/lev_feed.png?v=2', 16: 'assets/hero/lev_feed.png?v=2' };
  const ART_SURFACE = 'assets/hero/lev_feed_c.png?v=2';   // the surfacing: the whole ring of teeth fills the board
  const ZOOM = { 4: 1.5, 6: 1.5, 9: 1.5, 16: 1.42 };   // how much larger than the block's long side the painting is drawn
  const BLOOD_AT = 14;                        // from this multiplier the creature is lit red
  const F = { game: null, layer: null, body: null, num: null, meter: null, tiles: new Map(), rect: null, mult: 0, on: false };

  const css = `
.feedLayer{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:6;overflow:hidden}
.feedBody{position:absolute;opacity:0;--f:40px;border-radius:38%;background-color:rgb(2,6,10);transition:left .62s cubic-bezier(.5,0,.2,1.25),top .62s cubic-bezier(.5,0,.2,1.25),
  width .7s cubic-bezier(.2,1.5,.4,1),height .7s cubic-bezier(.2,1.5,.4,1),opacity .5s,filter .4s;

  background-repeat:no-repeat;background-position:50% 48%;
  -webkit-mask-image:linear-gradient(to right,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%),linear-gradient(to bottom,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%);mask-image:linear-gradient(to right,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%),linear-gradient(to bottom,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%);-webkit-mask-composite:source-in;mask-composite:intersect}
.feedUnder{position:absolute;opacity:0;--f:40px;border-radius:38%;transition:left .62s cubic-bezier(.5,0,.2,1.25),top .62s cubic-bezier(.5,0,.2,1.25),width .7s,height .7s,opacity .5s;
  background:rgb(2,6,10);-webkit-mask-image:linear-gradient(to right,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%),linear-gradient(to bottom,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%);mask-image:linear-gradient(to right,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%),linear-gradient(to bottom,transparent 0,#000 var(--f),#000 calc(100% - var(--f)),transparent 100%);-webkit-mask-composite:source-in;mask-composite:intersect}
.feedUnder.on{opacity:1}
.feedBody.fed{filter:brightness(.8) saturate(.8)}
/* red from the high multipliers: a grade on the painting itself, inside its own soft edge (no overlay, no square) */
/* blood, not a tint: the teeth stay bone, the flesh and the throat go dark red (a multiply layer inside the body's own soft edge) */
.feedGore{position:absolute;left:0;top:0;width:100%;height:100%;opacity:0;transition:opacity 1s;mix-blend-mode:multiply;
  background:radial-gradient(circle at 50% 55%,rgba(170,12,24,.9) 0%,rgba(120,8,18,.7) 45%,rgba(60,4,10,.55) 100%)}
.feedBody.blood .feedGore{opacity:1}
.feedBody.blood.fed{filter:brightness(.78) saturate(.9)}
.feedSpent{position:absolute;border-radius:50%;opacity:0;transition:opacity .5s;background:radial-gradient(closest-side,rgba(2,6,10,.36) 0%,rgba(2,6,10,.2) 55%,rgba(2,6,10,0) 100%)}
.feedSpent.on{opacity:1}
.feedBody.on{opacity:1}
.feedBody.leap{filter:drop-shadow(0 0 26px rgba(2,6,10,.9)) blur(3px) brightness(.7)}
/* alive, not a picture: the jaw works (a slow squash and stretch), the head sways, and the painting drifts inside its
   own soft edge as if the animal shifts its weight in the water; the three cycles never line up, so it never loops */
.feedBody.breathe{animation:feedJaw 2.6s ease-in-out infinite,feedSway 4.3s ease-in-out infinite,feedDrift 6.1s ease-in-out infinite}
@keyframes feedJaw{0%,100%{scale:1 1}38%{scale:1.025 1.075}62%{scale:1.03 1.06}}
@keyframes feedSway{0%,100%{rotate:-1.4deg;translate:0 0}50%{rotate:1.4deg;translate:0 -1.5%}}
@keyframes feedDrift{0%,100%{background-position:49% 46%}33%{background-position:52% 50%}66%{background-position:50% 53%}}
/* a win through it does not break it up: the whole animal dims once and a shadow falls on each cell that paid */
.feedDread{position:absolute;opacity:0;transition:opacity .8s;mix-blend-mode:multiply;
  background:radial-gradient(ellipse 64% 64% at 50% 50%,rgba(2,6,10,0) 40%,rgba(2,6,10,.72) 100%);-webkit-mask-image:radial-gradient(ellipse 70% 70% at 50% 50%,#000 70%,transparent 100%);mask-image:radial-gradient(ellipse 70% 70% at 50% 50%,#000 70%,transparent 100%)}
.feedDread.on{opacity:1}
.feedNum{position:absolute;transform:translate(-50%,-50%);font-weight:800;line-height:1;white-space:nowrap;opacity:0;
  font-family:'Copperplate','Copperplate Gothic Bold','Trajan Pro','Cinzel','Palatino Linotype','Book Antiqua',Georgia,serif;color:#E8B04A;
  text-shadow:-1px -1px 0 rgba(2,6,10,.9),1px 1px 0 rgba(255,236,190,.35),0 0 16px rgba(2,6,10,.98),0 3px 4px rgba(2,6,10,.98),0 0 22px rgba(232,176,74,.4);
  transition:left .62s cubic-bezier(.5,0,.2,1.25),top .62s cubic-bezier(.5,0,.2,1.25),opacity .4s,font-size .5s,color .5s}
.feedNum.on{opacity:1}
.feedNum.tick{animation:feedTick .5s cubic-bezier(.2,1.8,.4,1)}
.feedNum.hot{color:#F2E6CF;text-shadow:-1px -1px 0 rgba(2,6,10,.9),0 0 16px rgba(2,6,10,.98),0 3px 4px rgba(2,6,10,.98),0 0 30px rgba(224,49,75,.95),0 0 12px rgba(224,49,75,.8)}
@keyframes feedTick{0%{scale:1}35%{scale:1.7}100%{scale:1}}
.feedNum.pay{animation:feedPay 1.1s cubic-bezier(.2,1.6,.4,1)}
@keyframes feedPay{0%{scale:1}22%{scale:2.3}70%{scale:2.1}100%{scale:1}}
.feedBite{position:absolute;border-radius:50%;mix-blend-mode:screen;opacity:0;
  background:radial-gradient(circle,rgba(224,49,75,.95) 0%,rgba(224,49,75,.45) 35%,rgba(224,49,75,0) 70%);animation:feedBite .7s ease-out forwards}
@keyframes feedBite{0%{opacity:0;scale:.3}18%{opacity:1;scale:1.15}100%{opacity:0;scale:1.6}}
/* a scar opening: a dark gash with a thin red core, held open until the round ends (the cell under it is a wild) */
.feedScar{position:absolute;opacity:0;
  background:radial-gradient(ellipse 40% 3.5% at 50% 50%,rgba(255,120,110,.95) 0%,rgba(224,49,75,.9) 60%,rgba(224,49,75,0) 100%),
    radial-gradient(ellipse 48% 11% at 50% 50%,rgba(2,6,10,.92) 0%,rgba(2,6,10,.7) 60%,rgba(2,6,10,0) 100%);
  animation:feedScar .9s cubic-bezier(.2,1.5,.4,1) forwards}
@keyframes feedScar{0%{opacity:0;scale:.1}40%{opacity:1;scale:1.25}100%{opacity:1;scale:1}}
.feedCall{position:absolute;transform:translate(-50%,-50%) scale(.6);opacity:0;text-align:center;white-space:nowrap;font-weight:800;line-height:1.05;
  font-family:'Copperplate','Copperplate Gothic Bold','Trajan Pro','Cinzel','Palatino Linotype','Book Antiqua',Georgia,serif;letter-spacing:.08em;color:#F2E6CF;
  text-shadow:0 0 30px rgba(2,6,10,.98),0 3px 5px rgba(2,6,10,.98),0 0 34px rgba(63,224,208,.45);
  transition:opacity .25s,transform .4s cubic-bezier(.2,1.6,.4,1)}
.feedCall.on{opacity:1;transform:translate(-50%,-50%) scale(1)}
.feedCall small{display:block;font-size:.42em;letter-spacing:.3em;color:#E8B04A;margin-top:.35em}
.feedCall.last{color:#E0314B;text-shadow:0 0 30px rgba(2,6,10,.98),0 3px 5px rgba(2,6,10,.98),0 0 40px rgba(224,49,75,.6)}
.feedMeter{position:absolute;transform:translateX(-50%);display:flex;align-items:center;gap:9px;opacity:0;transition:opacity .5s;
  font:700 13px/1 ui-monospace,Menlo,Consolas,monospace;letter-spacing:.26em;color:rgba(195,209,212,.78);text-shadow:0 0 8px rgba(2,6,10,.95)}
.feedMeter.on{opacity:1}
.feedPip{width:14px;height:14px;border-radius:50%;background:rgba(30,44,49,.9);box-shadow:inset 0 0 3px rgba(2,6,10,.9);transition:background .35s,box-shadow .35s}
.feedPip.fed{background:#E0314B;box-shadow:0 0 10px rgba(224,49,75,.8)}
.feedPip.new{animation:feedTick .5s cubic-bezier(.2,1.8,.4,1)}
@media (prefers-reduced-motion: reduce){.feedBody.breathe{animation:none}.feedBody{transition:opacity .3s}}`;

  const wait = (ms) => (F.game && F.game.wait ? F.game.wait(ms) : new Promise((r) => setTimeout(r, ms)));
  const flog = (ev, d) => { try { F.game.flog(ev, d); } catch (e) { /* optional */ } };

  function layer() {
    const hud = document.querySelector('.hud');
    if (!hud) return null;
    if (F.layer && F.layer.isConnected) return F.layer;
    if (!document.getElementById('feedCss')) { const st = document.createElement('style'); st.id = 'feedCss'; st.textContent = css; document.head.appendChild(st); }
    F.layer = document.createElement('div'); F.layer.className = 'feedLayer';
    F.under = document.createElement('div'); F.under.className = 'feedUnder';
    F.body = document.createElement('div'); F.body.className = 'feedBody';
    F.num = document.createElement('div'); F.num.className = 'feedNum';
    F.meter = document.createElement('div'); F.meter.className = 'feedMeter';
    F.layer.appendChild(F.under); F.layer.appendChild(F.body); F.layer.appendChild(F.num); F.layer.appendChild(F.meter);
    hud.appendChild(F.layer);
    F.tiles = new Map(); F.on = false;
    return F.layer;
  }

  // the cells under the animal lose their plate and their win outline: nothing square is drawn around it
  function cover(cells, cols) {
    let st = document.getElementById('feedCover');
    if (!st) { st = document.createElement('style'); st.id = 'feedCover'; document.head.appendChild(st); }
    F.covered = new Set(cells.map((rc) => rc[0] * cols + rc[1])); F.coverCols = cols;
    const near = new Set();
    for (const rc of cells) for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) {
      const r = rc[0] + dr, c = rc[1] + dc;
      if (r >= 0 && r < 5 && c >= 0 && c < cols && !F.covered.has(r * cols + c)) near.add(r * cols + c);
    }
    const sel = (i) => '.hud .frame div[style*="grid-template-columns"] > div:nth-child(' + (i + 1) + ')';
    st.textContent = (cells.length ? Array.from(F.covered).map(sel).join(',') + '{border-color:transparent!important;box-shadow:none!important;background:transparent!important;animation:none!important;backdrop-filter:none!important}' : '') +
      (near.size ? Array.from(near).map(sel).join(',') + '{border-color:transparent!important;box-shadow:none!important;animation:none!important}' : '');
  }
  // is this grid cell under the animal or touching it? (index.html asks before drawing a win ring there)
  function covers(i, cols) {
    if (!F.on || !F.covered || cols !== F.coverCols) return false;
    if (F.covered.has(i)) return true;
    const r = Math.floor(i / cols), c = i % cols;
    for (let dr = -1; dr <= 1; dr++) for (let dc = -1; dc <= 1; dc++) {
      const rr = r + dr, cc = c + dc;
      if (rr >= 0 && rr < 5 && cc >= 0 && cc < cols && F.covered.has(rr * cols + cc)) return true;
    }
    return false;
  }

  function box(r, c, G) { const [x, y] = F.game.cellXY(c, r, G); return { x, y, s: G.cell }; }

  // -------------------------------------------------------------- sound: weight and teeth, nothing bright ---------------
  function tone(kind, n) {
    const A = F.game && F.game.aud;
    if (!A || !A.ctx || !A.master || (F.game.state && F.game.state.muted)) return;
    const ctx = A.ctx, t = ctx.currentTime, out = ctx.createGain(); out.connect(A.master);
    const voice = (f, type, t0, dur, peak, glide) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = type; o.frequency.setValueAtTime(f, t0); if (glide) o.frequency.exponentialRampToValueAtTime(glide, t0 + dur);
      g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(peak, t0 + Math.min(0.2, dur * 0.25)); g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      o.connect(g); g.connect(out); o.start(t0); o.stop(t0 + dur + 0.05);
    };
    const crunch = (t0, dur, f0, f1, peak) => {            // a wet, low bite: filtered noise, no click on top
      const len = Math.floor(ctx.sampleRate * dur), b = ctx.createBuffer(1, len, ctx.sampleRate), d = b.getChannelData(0);
      for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2.2);
      const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
      s.buffer = b; f.type = 'lowpass'; f.frequency.setValueAtTime(f0, t0); f.frequency.exponentialRampToValueAtTime(f1, t0 + dur); g.gain.value = peak;
      s.connect(f); f.connect(g); g.connect(out); s.start(t0);
    };
    // the multiplier is the pitch of the dread: every jump sits a semitone above the last
    const up = Math.pow(2, Math.min(10, Math.max(0, (n || 2) - 2)) / 12);
    if (kind === 'jump') { out.gain.value = 0.2; voice(49 * up, 'sawtooth', t, 0.7, 0.35, 36 * up); voice(52 * up, 'sine', t, 0.8, 0.6, 38 * up); crunch(t + 0.42, 0.22, 900, 140, 0.5); }
    else if (kind === 'eat') { out.gain.value = 0.16; crunch(t, 0.16, 1500, 220, 0.8); voice(110, 'sine', t, 0.16, 0.6, 60); }
    else if (kind === 'grow') { out.gain.value = 0.22; voice(41, 'sawtooth', t, 1.5, 0.4, 82); voice(43.6, 'sawtooth', t, 1.5, 0.35, 87); voice(164, 'triangle', t + 0.5, 1.0, 0.2, 233); crunch(t + 1.2, 0.5, 700, 90, 0.7); }
    else if (kind === 'last') { out.gain.value = 0.26; voice(36, 'sine', t, 2.4, 0.9, 27); voice(73, 'sawtooth', t, 2.2, 0.28, 110); voice(77.8, 'sawtooth', t + 0.04, 2.2, 0.26, 116.5); }
    else if (kind === 'scar') { out.gain.value = 0.12; voice(311 * up, 'sine', t, 0.7, 0.4, 233 * up); voice(58, 'sine', t, 0.25, 0.7, 40); }
    else if (kind === 'win') { out.gain.value = Math.min(0.28, 0.14 + 0.014 * (n || 2)); voice(55 * up, 'sine', t, 1.0, 0.9, 41 * up); voice(220 * up, 'triangle', t, 0.8, 0.25, 293 * up); }
  }

  function call(html, x, y, size, cls, ms) {
    const el = document.createElement('div'); el.className = 'feedCall' + (cls ? ' ' + cls : '');
    el.innerHTML = html; Object.assign(el.style, { left: x + 'px', top: y + 'px', fontSize: size + 'px' });
    F.layer.appendChild(el); void el.offsetWidth; el.classList.add('on');
    setTimeout(() => { el.classList.remove('on'); setTimeout(() => el.remove(), 420); }, ms || 1300);
  }

  function meter(d, G) {
    // what it has eaten toward its next size, as a row of lights under the reels; no words (the plate above counts spins)
    const need = d.next_growth_at;
    let html = '';
    if (need) {
      // the lights to its next level: up to 14, each one worth span/14 predators when the step is long
      const prev = d.prev_growth_at || 0, span = Math.max(1, need - prev), have = Math.max(0, Math.min(span, d.eaten_total - prev));
      const n = Math.min(14, span), per = span / n, lit = Math.floor(have / per + 1e-9), before = Math.floor(Math.max(0, have - d.eaten_cells.length) / per + 1e-9);
      for (let i = 0; i < n; i++) html += '<i class="feedPip' + (i < lit ? ' fed' : '') + (i >= before && i < lit ? ' new' : '') + '"></i>';
    }
    F.meter.innerHTML = html;
    // above the reels at the right, clear of the spin button below and the free-spins plate in the middle
    F.meterG = G;
    F.meter.classList.toggle('on', !!need);
  }

  // -------------------------------------------------------------- the moment ---------------------------------------------
  // between spins: the animal sinks out of sight before the next grid falls (the GRID_DROP handler awaits this)
  async function dive() {
    if (OFF || !F.on || !F.body) return;
    F.body.classList.remove('breathe');
    F.num.style.transition = 'opacity .12s'; F.num.style.opacity = '0';
    const sink = [{ transform: 'none', filter: 'none', opacity: 1 }, { transform: 'translateY(18%) scale(.7) rotate(5deg)', filter: 'brightness(.3) blur(6px)', opacity: 0 }];
    const t = RM ? 1 : 260;
    const a1 = F.body.animate(sink, { duration: t, easing: 'cubic-bezier(.5,0,.8,.4)', fill: 'forwards' });
    F.under.animate([{ opacity: 1 }, { opacity: 0 }], { duration: t, fill: 'forwards' });
    await wait(RM ? 30 : 270);
    try { a1.cancel(); } catch (e) { /* gone */ }
    F.body.style.opacity = '0'; F.under.style.opacity = '0';
    for (const an of F.under.getAnimations()) an.cancel();
  }

  async function jump(d, opt) {
    if (OFF || !F.game) return;
    if (!layer()) return;
    const appear = !!(opt && opt.appear);
    const G = F.game.geo();
    const [rows, cols] = d.size, a = box(d.position[0], d.position[1], G);
    const w = (cols - 1) * G.pitch + G.cell, h = (rows - 1) * G.pitch + G.cell;
    const first = !F.on;
    // the leap: it blurs out of where it was and lands, and the board is hit where it lands
    F.body.classList.remove('breathe');
    if (appear) {
      // it surfaces where it lands: no slide across the board (a slide uncovered the wilds already sitting there)
      for (const el of [F.body, F.under, F.num]) { el.style.transition = 'none'; el.style.opacity = ''; }
    } else if (!first && !RM) { F.body.classList.add('leap'); }
    // the multiplier sits on the animal, always inside the reel window
    const numSize = Math.round(G.cell * (0.46 + 0.016 * Math.min(18, d.multiplier - 2)));
    const gx0 = G.frameLeft + 20, gx1 = gx0 + G.gridW;
    const nx = Math.min(gx1 - numSize * 0.95, Math.max(gx0 + numSize * 0.95, a.x + w * 0.5));
    Object.assign(F.num.style, { left: nx + 'px', top: (a.y + h * 0.5) + 'px', fontSize: numSize + 'px' });
    const IMG = d.surfacing ? ART_SURFACE : (ART[rows * cols] || ART[4]);
    // one painting, a little larger than the block so its soft edge falls outside the cells; the cells it covers are
    // remembered so a win can drop a shadow on the ones that paid
    const ov = G.cell * 0.3;
    F.body.style.setProperty('--f', Math.round(ov) + 'px'); F.under.style.setProperty('--f', Math.round(ov * 0.8) + 'px');
    const zs = Math.round(Math.max(w, h) * (d.surfacing ? 1.08 : (ZOOM[rows * cols] || 1.4)));     // square, never stretched: a tall block crops the sides
    Object.assign(F.body.style, { left: (a.x - ov) + 'px', top: (a.y - ov) + 'px', width: (w + 2 * ov) + 'px', height: (h + 2 * ov) + 'px', backgroundImage: 'url(' + IMG + ')', backgroundSize: zs + 'px ' + zs + 'px' });
    Object.assign(F.under.style, { left: (a.x - ov) + 'px', top: (a.y - ov) + 'px', width: (w + 2 * ov) + 'px', height: (h + 2 * ov) + 'px' });
    F.under.classList.add('on');
    cover(Array.from({ length: rows * cols }, (_, i) => [d.position[0] + Math.floor(i / cols), d.position[1] + (i % cols)]), G.cols || (F.game.state && F.game.state.cols) || 5);
    F.body.innerHTML = '<div class="feedGore"></div>'; F.body.classList.remove('fed');
    for (const sp of (F.spentEls || [])) sp.remove();
    F.spentEls = []; F.tiles = new Map();
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) F.tiles.set((d.position[0] + r) + ',' + (d.position[1] + c), { r: d.position[0] + r, c: d.position[1] + c, spent: false });
    F.body.classList.toggle('blood', d.multiplier >= BLOOD_AT);
    F.body.classList.add('on'); F.on = true; F.rect = { x: a.x, y: a.y, w, h, cell: G.cell };
    if (appear) {
      void F.body.offsetWidth;
      for (const el of [F.body, F.under, F.num]) el.style.transition = '';
      F.body.animate([{ transform: 'translateY(22%) scale(.62) rotate(-6deg)', filter: 'brightness(.25) blur(7px)', opacity: 0 }, { transform: 'translateY(-4%) scale(1.09) rotate(2deg)', filter: 'brightness(1.25) blur(1px)', opacity: 1, offset: .55 }, { transform: 'translateY(0) scale(.98) rotate(-.6deg)', filter: 'brightness(1) blur(0)', opacity: 1, offset: .8 }, { transform: 'none', filter: 'none', opacity: 1 }], { duration: RM ? 1 : 560, easing: 'cubic-bezier(.2,1.4,.4,1)' });
    }
    tone('jump', d.multiplier);
    flog('feedJump', { mult: d.multiplier, size: rows * cols, eaten: d.eaten_cells.length, final: !!d.final });
    await wait(RM ? 120 : (appear ? 260 : 640));
    F.body.classList.remove('leap'); F.body.classList.add('breathe');
    try { F.game.hitStop && F.game.hitStop('feed'); } catch (e) { /* optional */ }
    // the multiplier climbs with the landing
    F.mult = d.multiplier; F.num.textContent = '\u00d7' + d.multiplier;
    F.num.classList.add('on'); F.num.classList.toggle('hot', d.multiplier >= BLOOD_AT);
    F.num.classList.remove('tick'); void F.num.offsetWidth; F.num.classList.add('tick');
    // what it landed on is eaten, one after another
    for (let i = 0; i < d.eaten_cells.length; i++) {
      const e = box(d.eaten_cells[i][0], d.eaten_cells[i][1], G);
      const b = document.createElement('div'); b.className = 'feedBite';
      Object.assign(b.style, { left: e.x + 'px', top: e.y + 'px', width: e.s + 'px', height: e.s + 'px' });
      F.layer.appendChild(b); setTimeout(() => b.remove(), 760);
      tone('eat');
      await wait(RM ? 30 : 130);
    }
    meter(d, G);
    // the lights it has fed on hang under the animal itself, clear of every plate
    Object.assign(F.meter.style, { left: Math.min(G.frameLeft + 20 + G.gridW - 90, Math.max(G.frameLeft + 110, a.x + w / 2)) + 'px', top: Math.min(G.frameTop + 20 + G.gridTop + G.gridH - 18, a.y + h + G.cell * 0.12) + 'px' });
    if (d.grew && !d.surfaces_next) {
      // a level: the animal swells into the size it will have from the next jump, and the spins it won are called
      await wait(RM ? 100 : 380);
      tone('grow', d.multiplier);
      const [nr, nc] = d.next_size;
      const ov2 = G.cell * 0.3;
      Object.assign(F.body.style, { width: ((nc - 1) * G.pitch + G.cell + 2 * ov2) + 'px', height: ((nr - 1) * G.pitch + G.cell + 2 * ov2) + 'px' });
      if (d.spins_added) call('+' + d.spins_added, a.x + w / 2, Math.max(G.frameTop + 20 + G.gridTop + G.cell * 0.6, a.y - G.cell * 0.1), Math.round(G.cell * 0.9), '', 1400);
      await wait(RM ? 200 : 1250);
      Object.assign(F.body.style, { width: (w + 2 * ov2) + 'px', height: (h + 2 * ov2) + 'px' });
    }
    if (d.surfaces_next) {
      // it has eaten enough: the board darkens, the animal swells past its block and the water holds its breath
      await wait(RM ? 100 : 380);
      tone('last', d.multiplier);
      if (!F.dread) { F.dread = document.createElement('div'); F.dread.className = 'feedDread'; F.layer.insertBefore(F.dread, F.layer.firstChild); }
      Object.assign(F.dread.style, { left: (G.frameLeft + 20) + 'px', top: (G.frameTop + 20 + G.gridTop) + 'px', width: G.gridW + 'px', height: G.gridH + 'px' });
      void F.dread.offsetWidth; F.dread.classList.add('on');
      const ov2 = G.cell * 0.3;
      Object.assign(F.body.style, { width: (w * 1.5 + 2 * ov2) + 'px', height: (h * 1.25 + 2 * ov2) + 'px' });
      try { F.game.shakeFor && F.game.shakeFor(700); } catch (e) { /* optional */ }
      await wait(RM ? 300 : 1600);
      Object.assign(F.body.style, { width: (w + 2 * ov2) + 'px', height: (h + 2 * ov2) + 'px' });
    }
    if (d.surfacing) {
      // the surfacing: the whole board is the animal for one spin
      tone('last', d.multiplier); tone('grow', d.multiplier);
      F.body.animate([{ transform: 'scale(1.18)', filter: 'brightness(2)' }, { transform: 'scale(1)', filter: 'brightness(1)' }], { duration: RM ? 1 : 900, easing: 'cubic-bezier(.2,1.2,.4,1)' });
      if (F.dread) F.dread.classList.remove('on');
      await wait(RM ? 200 : 1100);
    }
    if (d.final) {
      await wait(RM ? 100 : 300);
      tone('last', d.multiplier);
      // no caption and no tint over the board (a red wash read as a red box): the scars open one by one
      await wait(RM ? 200 : 900);
      for (const sc of (d.scars_opened || [])) {
        const e = box(sc[0], sc[1], G);
        const b = document.createElement('div'); b.className = 'feedScar';
        Object.assign(b.style, { left: (e.x - e.s * 0.06) + 'px', top: (e.y - e.s * 0.06) + 'px', width: (e.s * 1.12) + 'px', height: (e.s * 1.12) + 'px', rotate: (-38 + ((sc[0] * 7 + sc[1] * 13) % 7) * 12) + 'deg' });
        F.layer.appendChild(b); F.scarEls = (F.scarEls || []).concat(b);
        tone('scar', d.multiplier);
        await wait(RM ? 30 : 420);
      }
      await wait(RM ? 100 : 500);
    }
    await wait(RM ? 60 : 260);
  }

  function win(coords, mult) {
    if (OFF || !F.on) return;
    const G = F.game.geo();
    let used = 0;
    for (const rc of coords || []) {
      const t = F.tiles.get(rc[0] + ',' + rc[1]);
      if (!t || t.spent) continue;
      t.spent = true; used++;
      const e = box(t.r, t.c, G), sp = document.createElement('div'); sp.className = 'feedSpent';
      Object.assign(sp.style, { left: (e.x - e.s * 0.2) + 'px', top: (e.y - e.s * 0.2) + 'px', width: (e.s * 1.4) + 'px', height: (e.s * 1.4) + 'px' });
      F.layer.insertBefore(sp, F.num); void sp.offsetWidth; sp.classList.add('on'); F.spentEls.push(sp);
    }
    if (!used) return;
    F.body.classList.add('fed');
    if (mult > 1) {
      F.num.classList.remove('tick', 'pay'); void F.num.offsetWidth; F.num.classList.add('pay');   // the number on the animal is the call
      if (!RM) F.body.animate([{ scale: '1 1' }, { scale: '1.05 .86' }, { scale: '.97 1.1' }, { scale: '1 1' }], { duration: 460, easing: 'cubic-bezier(.3,1.4,.4,1)', composite: 'add' });
      tone('win', mult);
    }
    flog('feedWin', { used, mult });
  }

  function eatLight(d) {
    if (OFF || !F.on || !F.rect) return;
    F.mult = d.multiplier; F.num.textContent = '\u00d7' + d.multiplier; F.num.classList.toggle('hot', d.multiplier >= BLOOD_AT);
    F.body.classList.toggle('blood', d.multiplier >= BLOOD_AT);
    F.num.classList.remove('tick'); void F.num.offsetWidth; F.num.classList.add('tick');
    call('+' + d.added, F.rect.x + F.rect.w / 2, F.rect.y - F.rect.cell * 0.1, Math.round(F.rect.cell * 0.6), '', 1000);
    tone('eat');
  }

  function spinStart() {
    if (!F.on) return;
    F.body.classList.remove('fed');
    for (const sp of (F.spentEls || [])) sp.remove();
    F.spentEls = [];
    for (const t of F.tiles.values()) t.spent = false;
  }

  function end() {
    if (!F.layer || !F.on) return;
    F.on = false; F.body.classList.remove('on', 'breathe'); F.num.classList.remove('on'); F.meter.classList.remove('on');
    for (const b of (F.scarEls || [])) b.remove();
    for (const sp of (F.spentEls || [])) sp.remove();
    F.spentEls = []; if (F.under) F.under.classList.remove('on');
    cover([], 5);
    if (F.dread) F.dread.classList.remove('on');
    F.scarEls = [];
    if (F.dread) F.dread.classList.remove('on');
  }

  function install(game) {
    F.game = game;
    // ?demo=feeding plays a scripted round (three jumps, a win, the last spin) so it can be judged without buying a bonus
    if (/[?&]demo=feeding(&|$)/.test(root.location.search)) {
      setTimeout(async () => {
        try {
          for (;;) {
            await root.__feeding.demo(0); await wait(1800);
            await root.__feeding.demo(1); await wait(700); win([[1, 2], [2, 2], [3, 2]], 8); await wait(2200);
            spinStart(); await root.__feeding.demo(2); await wait(1500);
            spinStart(); await root.__feeding.demo(3); await wait(3600);
            end(); await wait(1500);
          }
        } catch (e) { console.warn('feeding demo', e); }
      }, 1500);
    }
  }

  root.Feeding = { install, dive, jump, win, eatLight, spinStart, end, covers };
  root.__feeding = {
    // a scripted round for captures: three jumps, a growth, a win, the last spin
    demo: async (step) => {
      const S = [
        { position: [1, 2], size: [2, 2], level: 0, multiplier: 3, eaten_cells: [[1, 2], [2, 3]], eaten_total: 2, prev_growth_at: 0, next_growth_at: 7, grew: false, next_size: [2, 2], spins_added: 0, spins_remaining: 7, scars: [], final: false, surfacing: false, surfaces_next: false },
        { position: [1, 2], size: [3, 3], level: 1, multiplier: 8, eaten_cells: [[1, 2], [2, 3], [3, 3], [2, 4], [1, 4]], eaten_total: 26, prev_growth_at: 7, next_growth_at: 80, grew: true, next_size: [4, 4], spins_added: 2, spins_remaining: 7, scars: [], final: false, surfacing: false, surfaces_next: false },
        { position: [0, 1], size: [4, 4], level: 2, multiplier: 16, eaten_cells: [[0, 1], [1, 2], [2, 3], [3, 4], [1, 3], [2, 2]], eaten_total: 82, prev_growth_at: 24, next_growth_at: null, grew: true, next_size: [5, 6], spins_added: 0, spins_remaining: 1, scars: [], final: false, surfacing: false, surfaces_next: true },
        { position: [0, 0], size: [5, 6], level: 3, multiplier: 18, eaten_cells: [], eaten_total: 82, prev_growth_at: 80, next_growth_at: null, grew: false, next_size: [5, 6], spins_added: 0, spins_remaining: 0, scars: [], final: true, surfacing: true, surfaces_next: false },
      ];
      const d = S[Math.min(S.length - 1, step || 0)];
      await dive(); await jump(d, { appear: true });     // as in a real round: it sinks, then surfaces on its new cells
      return d.multiplier;
    },
    win: (coords, m) => win(coords, m), end: () => end(), state: F,
  };
})(window);
