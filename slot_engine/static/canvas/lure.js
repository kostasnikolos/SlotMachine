/*
 * lure.js - the Lure: the Leviathan's bait comes down over the first reels and lights a few cells; a win that runs
 * through a lit cell is multiplied (engine: slot_engine/config/features.py D, events LURE_DESCENDS and the
 * lure_multiplier / lure_hits fields of WIN_EVALUATION). This file only shows what the engine decided.
 *
 *   Lure.descend(marks)   marks = [{ coord: [row, col], multiplier }]; resolves when the lights are on
 *   Lure.hit(hits, mult)  hits = [[row, col], ...] the lights a win just used; mult = their sum
 *   Lure.clear()          the spin is over: unused lights die, the lure goes back up
 *
 * The picture is assets/hero/lev_lure.png: the lit lure and the wet throat around it, cut from the owner's approved
 * `lev_maw` painting and feathered to nothing (no edge, no box). ?lure=0 turns the presentation off (the multiplier still applies: it is the engine's). Hook for captures:
 * window.__lure.demo([[1,0,3],[3,2,2]]) -> row, col, multiplier.
 */
(function (root) {
  'use strict';
  const OFF = /[?&]lure=0(&|$)/.test(root.location.search);
  const RM = !!(root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const IMG = 'assets/hero/lev_lure.png?v=4';     // a wider cut: the teeth ring the light, so it is the animal's bait
  const BULB = { x: 0.54, y: 0.535 };          // where the light sits in the picture (fractions of its width / height)
  const SIZE = 2.3;                            // picture width in reel pitches: it has to stand next to the eye, not be an icon
  const L = { game: null, layer: null, img: null, glow: null, marks: new Map(), up: false, run: 0, win: null };

  const css = `
.lureLayer{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:6;overflow:hidden}
.lureImg{position:absolute;opacity:0;will-change:transform,opacity;
  transition:transform 1.3s cubic-bezier(.2,.7,.2,1),opacity .9s ease-out}
.lureImg.sway{animation:lureSway 4.2s ease-in-out infinite}
@keyframes lureSway{0%,100%{rotate:-1.6deg;scale:1}50%{rotate:1.6deg;scale:1.035}}
.lureUnder{position:absolute;opacity:0;transition:opacity .9s,transform 1.3s cubic-bezier(.2,.7,.2,1);
  background:radial-gradient(ellipse 50% 50% at 50% 50%,rgba(2,6,10,1) 0%,rgba(2,6,10,1) 60%,rgba(2,6,10,0) 88%)}
.lureGlow{position:absolute;border-radius:50%;mix-blend-mode:screen;opacity:0;transition:opacity .9s;
  background:radial-gradient(circle,rgba(63,224,208,.30) 0%,rgba(63,224,208,.10) 36%,rgba(63,224,208,0) 70%)}
.lureRay{position:absolute;transform-origin:0 50%;mix-blend-mode:screen;opacity:0;transition:opacity .5s;filter:blur(14px);
  background:linear-gradient(90deg,rgba(63,224,208,.5),rgba(63,224,208,.16) 70%,rgba(63,224,208,0))}
/* a lit cell: light falling on the symbol, no ring and no plate; --k is 0..1 by the size of the multiplier */
.lureMark{position:absolute;opacity:0;transform:scale(.6);mix-blend-mode:screen;
  background:radial-gradient(closest-side,rgba(120,255,236,calc(.42 + .2*var(--k))) 0%,rgba(63,224,208,calc(.26 + .14*var(--k))) 30%,rgba(63,224,208,.07) 60%,rgba(63,224,208,0) 100%);
  transition:opacity .45s,transform .5s cubic-bezier(.2,1.4,.4,1);animation:lurePulse calc(2.2s - .7s*var(--k)) ease-in-out infinite}
.lureMark.on{opacity:1;transform:scale(calc(1 + .22*var(--k)))}
.lureMark.hit{animation:none;transition:opacity .6s,transform .6s ease-in;transform:scale(2.1);opacity:0}
.lureMark.dead{animation:none;transition:opacity .5s;opacity:0}
@keyframes lurePulse{0%,100%{filter:brightness(.85)}50%{filter:brightness(1.25)}}
.lureNum{position:absolute;transform:translate(-50%,-50%) scale(.4);opacity:0;white-space:nowrap;font-weight:800;line-height:1;
  font-family:'Copperplate','Copperplate Gothic Bold','Trajan Pro','Cinzel','Palatino Linotype','Book Antiqua',Georgia,serif;color:#E8B04A;
  text-shadow:-1px -1px 0 rgba(2,6,10,.9),1px 1px 0 rgba(255,236,190,.35),0 0 14px rgba(2,6,10,.95),0 2px 3px rgba(2,6,10,.95),0 0 22px rgba(232,176,74,calc(.25 + .5*var(--k)));
  transition:opacity .3s,transform .42s cubic-bezier(.2,1.7,.4,1)}
.lureNum.on{opacity:1;transform:translate(-50%,-50%) scale(1)}
.lureNum.hit{transition:opacity .55s,transform .55s ease-in;transform:translate(-50%,-140%) scale(1.5);opacity:0}
.lureNum.dead{transition:opacity .5s;opacity:0}
.lureCall{position:absolute;transform:translate(-50%,-50%) scale(.6);opacity:0;white-space:nowrap;font-weight:800;line-height:1;
  font-family:'Copperplate','Copperplate Gothic Bold','Trajan Pro','Cinzel','Palatino Linotype','Book Antiqua',Georgia,serif;letter-spacing:.02em;color:#E8B04A;
  text-shadow:-1px -1px 0 rgba(2,6,10,.9),1px 1px 0 rgba(255,236,190,.35),0 0 30px rgba(232,176,74,.6),0 3px 4px rgba(2,6,10,.95),0 0 18px rgba(2,6,10,.9);
  transition:opacity .22s,transform .34s cubic-bezier(.2,1.6,.4,1)}
.lureCall.on{opacity:1;transform:translate(-50%,-50%) scale(1)}
@media (prefers-reduced-motion: reduce){.lureImg.sway,.lureMark{animation:none}}`;

  const wait = (ms) => (L.game && L.game.wait ? L.game.wait(ms) : new Promise((r) => setTimeout(r, ms)));
  const flog = (ev, d) => { try { L.game.flog(ev, d); } catch (e) { /* optional */ } };

  function layer() {
    const hud = document.querySelector('.hud');
    if (!hud) return null;
    if (L.layer && L.layer.isConnected) return L.layer;
    if (!document.getElementById('lureCss')) { const st = document.createElement('style'); st.id = 'lureCss'; st.textContent = css; document.head.appendChild(st); }
    L.layer = document.createElement('div'); L.layer.className = 'lureLayer';
    L.img = document.createElement('img'); L.img.className = 'lureImg'; L.img.alt = ''; L.img.src = IMG;
    L.glow = document.createElement('div'); L.glow.className = 'lureGlow';
    L.under = document.createElement('div'); L.under.className = 'lureUnder';
    L.layer.appendChild(L.under); L.layer.appendChild(L.glow); L.layer.appendChild(L.img);
    hud.appendChild(L.layer);
    L.marks = new Map();
    return L.layer;
  }

  function cellBox(r, c) {
    const g = L.game, G = g.geo();
    const [x, y] = g.cellXY(c, r, G);
    return { x, y, s: G.cell, cx: x + G.cell / 2, cy: y + G.cell / 2, G };
  }

  // -------------------------------------------------------------- sound: a cold glass tone, never a chime ---------------
  function tone(kind, n) {
    const A = L.game && L.game.aud;
    if (!A || !A.ctx || !A.master || (L.game.state && L.game.state.muted)) return;
    const ctx = A.ctx, t = ctx.currentTime;
    const out = ctx.createGain(); out.connect(A.master);
    const voice = (f, type, t0, dur, peak, glide) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = type; o.frequency.setValueAtTime(f, t0); if (glide) o.frequency.exponentialRampToValueAtTime(glide, t0 + dur);
      g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(peak, t0 + Math.min(0.25, dur * 0.3)); g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      o.connect(g); g.connect(out); o.start(t0); o.stop(t0 + dur + 0.05);
    };
    if (kind === 'descend') {               // two voices a semitone apart, sinking: it beats, it does not resolve
      out.gain.value = 0.16;
      voice(311, 'sine', t, 2.2, 0.5, 233); voice(329.6, 'sine', t + 0.05, 2.2, 0.4, 246.9); voice(77.8, 'triangle', t, 2.4, 0.55, 58);
    } else if (kind === 'light') {          // one light coming on: a dull knock with a thin ring a tritone above the last
      out.gain.value = 0.10 + 0.025 * Math.min(4, n);          // n = the multiplier: a x5 light is the heaviest knock
      const f = n >= 5 ? 277.2 : n >= 3 ? 392 : 466.2;
      voice(f, 'sine', t, 0.9, 0.5); voice(f * 2.76, 'sine', t, 0.35, 0.12); voice(92, 'sine', t, 0.18, 0.7, 55);
    } else if (kind === 'hit') {            // the light is used: a low swell under the win, sized by the multiplier
      out.gain.value = Math.min(0.26, 0.14 + 0.02 * n);
      voice(58, 'sine', t, 1.1, 0.9, 41); voice(233, 'triangle', t, 0.9, 0.3, 311); voice(246.9, 'sine', t + 0.03, 0.9, 0.25, 329.6);
    }
  }

  // -------------------------------------------------------------- the moment ---------------------------------------------
  const kOf = (m) => Math.min(1, Math.max(0, (m - 2) / 3));       // x2 -> 0, x5 -> 1

  function addMark(b) {
    const key = b.m.coord[0] + ',' + b.m.coord[1], k = kOf(b.m.multiplier), old = L.marks.get(key);
    if (old) { old.el.remove(); old.num.remove(); }
    const el = document.createElement('div'); el.className = 'lureMark'; el.style.setProperty('--k', k);
    const ms = b.s * 1.6;                                   // wider than the cell and fading to nothing: light, not a disc
    Object.assign(el.style, { left: (b.cx - ms / 2) + 'px', top: (b.cy - ms / 2) + 'px', width: ms + 'px', height: ms + 'px' });
    const num = document.createElement('div'); num.className = 'lureNum'; num.style.setProperty('--k', k);
    num.textContent = '\u00d7' + b.m.multiplier;
    Object.assign(num.style, { left: (b.x + b.s * 0.74) + 'px', top: (b.y + b.s * 0.24) + 'px', fontSize: Math.round(b.s * (0.34 + 0.1 * k)) + 'px' });
    L.layer.appendChild(el); L.layer.appendChild(num); void el.offsetWidth; el.classList.add('on'); num.classList.add('on');
    L.marks.set(key, { el, num, mult: b.m.multiplier, cx: b.cx, cy: b.cy, y: b.y, s: b.s });
  }

  function clip(G) {
    // everything the lure draws stays inside the reel window: nothing over the steel, nothing off the top of a phone
    const x0 = G.frameLeft + 20, y0 = G.frameTop + 20 + G.gridTop;
    L.layer.style.clipPath = 'inset(' + y0 + 'px calc(100% - ' + (x0 + G.gridW) + 'px) calc(100% - ' + (y0 + G.gridH) + 'px) ' + x0 + 'px)';
    L.win = { x0, y0, x1: x0 + G.gridW, y1: y0 + G.gridH };
  }

  // marks = the lights that come on now; kept = lights still lit from earlier free spins (shown at once, no ceremony)
  async function descend(marks, kept) {
    if (OFF || !L.game || !marks || !marks.length) return;
    const host = layer();
    if (!host) return;
    const run = ++L.run;                                     // a clear() or a new descent cancels this one
    const alive = () => run === L.run;
    const G0 = L.game.geo(); clip(G0);
    sync(kept || []);
    // the smallest light first, the biggest last: the moment has to climb
    const boxes = marks.map((m) => Object.assign(cellBox(m.coord[0], m.coord[1]), { m })).sort((a, b) => a.m.multiplier - b.m.multiplier);
    const G = boxes[0].G;
    const W = G.pitch * SIZE, H = W;
    // the lights are always on reels 1-3, so the lure itself hangs over the LAST reels: its light reaches across the
    // board to the cells it marks and the painting never covers a lit symbol
    const bx = L.win.x1 - W * 0.42;
    const by = Math.min(L.win.y1 - H * 0.45, Math.max(L.win.y0 + H * 0.5, boxes.reduce((a, b) => a + b.cy, 0) / boxes.length));
    Object.assign(L.img.style, { width: W + 'px', height: H + 'px', left: (bx - W * BULB.x) + 'px', top: (by - H * BULB.y) + 'px' });
    Object.assign(L.under.style, { width: W + 'px', height: H + 'px', left: (bx - W * BULB.x) + 'px', top: (by - H * BULB.y) + 'px', opacity: '1' });
    const gs = G.cell * 5.5;
    Object.assign(L.glow.style, { width: gs + 'px', height: gs + 'px', left: (bx - gs / 2) + 'px', top: (by - gs / 2) + 'px' });
    L.img.style.transition = 'none'; L.img.style.transform = 'translateY(' + (-G.pitch * 1.4) + 'px) scale(.7)'; L.img.style.opacity = '0';
    void L.img.offsetWidth;
    L.img.style.transition = ''; L.img.classList.add('sway');
    L.img.style.transform = 'translateY(0) scale(1)'; L.img.style.opacity = '1'; L.glow.style.opacity = '1';
    L.up = true;
    flog('lureDescend', { marks: marks.length, kept: (kept || []).length });
    tone('descend');
    try { if (L.game.levAttend) L.game.levAttend(bx, by, { hold: true, ms: 2600 }); } catch (e) { /* the creature looks where its bait is, if it can */ }
    await wait(RM ? 200 : 1350);
    for (let i = 0; i < boxes.length && alive(); i++) {
      const b = boxes[i];
      if (!RM && b.m.multiplier >= 5) await wait(600);       // a held breath before the big one
      if (!alive()) return;
      L.glow.style.opacity = '1'; setTimeout(() => { if (alive() && L.up) L.glow.style.opacity = '0.7'; }, 260);   // the bait pulses as each light takes
      const ray = document.createElement('div'); ray.className = 'lureRay';
      const dx = b.cx - bx, dy = b.cy - by, len = Math.hypot(dx, dy);
      Object.assign(ray.style, { left: bx + 'px', top: (by - G.cell * 0.3) + 'px', width: len + 'px', height: (G.cell * 0.6) + 'px', transform: 'rotate(' + Math.atan2(dy, dx) + 'rad)' });
      host.appendChild(ray); void ray.offsetWidth; ray.style.opacity = '1';
      setTimeout(() => { ray.style.opacity = '0'; setTimeout(() => ray.remove(), 620); }, 420);
      addMark(b);
      tone('light', b.m.multiplier);
      await wait(RM ? 60 : 450);
    }
    if (!alive()) return;
    await wait(RM ? 100 : 420);
    if (!alive()) return;
    // it stays where it is, dimmer, for as long as a light is still on
    L.img.style.transform = 'translateY(' + (-G.pitch * 0.1) + 'px) scale(.96)'; L.img.style.opacity = '0.92'; L.glow.style.opacity = '0.5';
  }

  // the lights that are still lit at the start of a spin (free spins keep them): drop the rest, show any that are missing
  function sync(kept) {
    if (OFF || !L.game) return;
    if (!kept.length && !L.marks.size) { if (L.up) clear(false); return; }
    if (!layer()) return;
    clip(L.game.geo());
    const want = new Map(kept.map((m) => [m.coord[0] + ',' + m.coord[1], m]));
    for (const [k, m] of Array.from(L.marks.entries())) {
      if (want.has(k) && want.get(k).multiplier === m.mult) { want.delete(k); continue; }
      m.el.classList.add('dead'); m.num.classList.add('dead');
      const el = m.el, num = m.num; setTimeout(() => { el.remove(); num.remove(); }, 520);
      L.marks.delete(k);
    }
    for (const m of want.values()) addMark(Object.assign(cellBox(m.coord[0], m.coord[1]), { m }));
    if (!L.marks.size && L.up) clear(false);
  }

  function hit(hits, mult) {
    if (OFF || !L.layer || !hits || !hits.length) return;
    let cx = 0, topY = 1e9, cell = 0, n = 0;
    for (const h of hits) {
      const k = h[0] + ',' + h[1], m = L.marks.get(k);
      if (!m) continue;
      m.el.classList.add('hit'); m.num.classList.add('hit'); cx += m.cx; topY = Math.min(topY, m.y); cell = m.s; n++;
      const el = m.el, num = m.num; setTimeout(() => { el.remove(); num.remove(); }, 660);
      L.marks.delete(k);
    }
    if (!n) return;
    // the sum, called above the cells that carried it: a bare number the height of a symbol
    const call = document.createElement('div'); call.className = 'lureCall';
    call.textContent = '\u00d7' + mult;
    const wy = L.win ? L.win.y0 : 0;
    const fs = Math.round(cell * (0.9 + 0.08 * Math.min(6, mult - 2))), half = fs * 0.34 * (String(mult).length + 1);
    const lx = L.win ? Math.min(L.win.x1 - half, Math.max(L.win.x0 + half, cx / n)) : cx / n;
    Object.assign(call.style, { left: lx + 'px', top: Math.max(wy + cell * 0.6, topY - cell * 0.2) + 'px', fontSize: Math.round(cell * (0.9 + 0.08 * Math.min(6, mult - 2))) + 'px' });
    L.layer.appendChild(call); void call.offsetWidth; call.classList.add('on');
    setTimeout(() => { call.classList.remove('on'); setTimeout(() => call.remove(), 320); }, 1250);
    L.img.style.opacity = '1'; L.glow.style.opacity = '1';          // the bait flares when it is taken
    setTimeout(() => { if (L.up) { L.img.style.opacity = L.marks.size ? '0.92' : '0'; L.glow.style.opacity = L.marks.size ? '0.5' : '0'; if (!L.marks.size && L.under) L.under.style.opacity = '0'; } }, 560);
    tone('hit', mult);
    flog('lureHit', { lights: n, mult });
  }

  function clear(now) {
    L.run++;
    if (!L.layer) return;
    for (const m of L.marks.values()) {
      m.el.classList.add('dead'); m.num.classList.add('dead');
      const el = m.el, num = m.num; setTimeout(() => { el.remove(); num.remove(); }, now ? 0 : 520);
    }
    L.marks.clear();
    if (L.up) {
      L.up = false;
      L.img.classList.remove('sway');
      L.img.style.opacity = '0'; L.glow.style.opacity = '0'; if (L.under) L.under.style.opacity = '0';
      L.img.style.transform = 'translateY(-120px) scale(.85)';
    }
  }

  // the creature has landed on these lights and eaten them (the Feeding): they go out without being called
  function swallow(coords) {
    for (const h of coords || []) {
      const k = h[0] + ',' + h[1], m = L.marks.get(k);
      if (!m) continue;
      m.el.classList.add('dead'); m.num.classList.add('dead');
      const el = m.el, num = m.num; setTimeout(() => { el.remove(); num.remove(); }, 520);
      L.marks.delete(k);
    }
  }

  function install(game) {
    L.game = game;
    // ?demo=lure plays the moment on a loop (lights on, a win takes two of them) so it can be judged without waiting for it
    if (/[?&]demo=lure(&|$)/.test(root.location.search)) {
      setTimeout(async () => {
        try {
          for (;;) {
            await descend([{ coord: [1, 1], multiplier: 3 }, { coord: [3, 0], multiplier: 2 }, { coord: [2, 2], multiplier: 5 }]);
            await wait(1600); hit([[1, 1], [2, 2]], 8); await wait(2600); clear(false); await wait(1800);
          }
        } catch (e) { console.warn('lure demo', e); }
      }, 1500);
    }
  }

  root.Lure = { install, descend, hit, clear, swallow, sync };
  root.__lure = {
    demo: async (cells) => {
      const marks = (cells || [[1, 0, 3], [2, 2, 2], [3, 1, 5]]).map((c) => ({ coord: [c[0], c[1]], multiplier: c[2] }));
      await descend(marks);
      return marks.length;
    },
    hit: (cells, mult) => hit(cells, mult), clear: () => clear(false), state: L,
  };
})(window);
