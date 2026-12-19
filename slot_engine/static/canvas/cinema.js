/*
 * cinema.js - pre-rendered clips in the canvas front end (rendered in Blender, scripts/blender/*).
 *
 *   intro  the cage-drop clip, full screen, before a bonus's title card (FEATURE_ACTIVATED for the bought and mystery
 *          bonuses). Full cut the first time in a session, the short cut after that and under turbo. Any input skips it
 *          once SKIP_AFTER_MS has passed (docs/game_feel_teardown.md: a feature intro is skippable after 1.5 s).
 *   pass   the Leviathan swimming through, behind the reels: the creature alone on black, screen-blended over the game's
 *          own background, so it needs no alpha channel. Plays only while the player is idle, never during a cycle or a
 *          count-up, and leaves at once on any input ("Something Passes", docs/visual_mechanics_ideation.md #10).
 *   plate  the same trench with nobody in it, as a still under the procedural background. Off unless ?plate=1.
 *
 * Switches: ?cinema=0 turns everything off; ?intro=0 / ?pass=0 one of them; ?cinema=pass plays a pass 2 s after load
 * (for captures). prefers-reduced-motion turns both clips off. Hooks: window.__cinema.intro('full'|'short'), .pass().
 * The game works without this file: every entry point is wrapped in try/catch and falls back to what was there before.
 */
(function (root) {
  'use strict';
  const q = (k) => { const m = new RegExp('[?&]' + k + '=([^&]*)').exec(root.location.search); return m ? m[1] : null; };
  const OFF = q('cinema') === '0';
  const RM = !!(root.matchMedia && root.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const BASE = 'assets/cinema/';
  const SKIP_AFTER_MS = 1500;
  const IDLE_BEFORE_PASS_MS = 25000;       // the brief's idle ladder starts its bigger beats at 25 s
  const PASS_GAP_MS = 70000;               // never twice in a row: rare is what makes it land
  const INTRO_FOR = { STANDARD_BONUS_100X: 1, ULTRA_BONUS_350X: 1, MYSTERY_STANDARD_AWARDED: 1, MYSTERY_ULTRA_AWARDED: 1 };

  const C = { game: null, introsPlayed: 0, lastPass: 0, passEl: null, busyIntro: false };

  function video(name, withSound) {
    const v = document.createElement('video');
    v.playsInline = true; v.setAttribute('playsinline', ''); v.preload = 'auto';
    v.muted = !withSound;
    for (const [ext, type] of [['webm', 'video/webm'], ['mp4', 'video/mp4']]) {
      const s = document.createElement('source'); s.src = BASE + name + '.' + ext; s.type = type; v.appendChild(s);
    }
    return v;
  }
  const flog = (ev, d) => { try { C.game && C.game.flog && C.game.flog(ev, d); } catch (e) { /* logging is optional */ } };

  // ---------------------------------------------------------------- intro ------------------------------------------------
  function intro(cut) {
    return new Promise((resolve) => {
      const g = C.game;
      const wrap = document.createElement('div');
      wrap.style.cssText = 'position:fixed;inset:0;z-index:9000;background:#000;opacity:1;cursor:pointer;touch-action:none';
      const v = video(cut === 'short' ? 'cage_drop_short' : 'cage_drop', !(g && g.state && g.state.muted));
      v.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;object-fit:cover;background:#000';
      const hint = document.createElement('div');
      hint.textContent = 'TAP TO SKIP';
      hint.style.cssText = 'position:absolute;right:28px;bottom:22px;font:600 12px/1 Copperplate,"Palatino Linotype",Georgia,serif;letter-spacing:.24em;color:rgba(195,209,212,.55);opacity:0;transition:opacity .5s;pointer-events:none';
      wrap.appendChild(v); wrap.appendChild(hint); document.body.appendChild(wrap);
      const t0 = performance.now();
      let done = false, armed = false;
      const timers = [];
      const finish = (why) => {
        if (done) return; done = true;
        timers.forEach(clearTimeout);
        root.removeEventListener('keydown', onKey, true);
        wrap.style.transition = 'opacity ' + (why === 'skip' ? '.22s' : '.45s') + ' ease-in'; wrap.style.opacity = '0';
        // fade the sound with the picture so a skip is not a click
        const v0 = v.volume, f0 = performance.now(), fd = why === 'skip' ? 200 : 380;
        const fade = () => { const k = Math.min(1, (performance.now() - f0) / fd); try { v.volume = v0 * (1 - k); } catch (e) { /* iOS: volume is read-only */ } if (k < 1) setTimeout(fade, 30); };
        fade();
        setTimeout(() => { try { v.pause(); wrap.remove(); } catch (e) { /* already gone */ } C.busyIntro = false; resolve(why); }, fd + 60);
        flog('cinemaIntroEnd', { cut, why, ms: Math.round(performance.now() - t0) });
      };
      const onSkip = (e) => { if (e) { e.preventDefault(); e.stopPropagation(); } if (armed) finish('skip'); };
      const onKey = (e) => { if (e.code === 'Space' || e.code === 'Enter' || e.code === 'Escape') onSkip(e); };
      wrap.addEventListener('pointerdown', onSkip);
      root.addEventListener('keydown', onKey, true);
      v.addEventListener('ended', () => finish('ended'));
      v.addEventListener('error', () => finish('error'));
      timers.push(setTimeout(() => { armed = true; hint.style.opacity = '1'; }, SKIP_AFTER_MS));
      timers.push(setTimeout(() => finish('timeout'), 14000));          // a stalled or hidden tab must not hang the round
      C.busyIntro = true;
      flog('cinemaIntro', { cut });
      // no fade-in: the cover is black at once (both cuts open on a dark frame), so a throttled tab cannot leave the
      // game showing through a half-finished transition
      const p = v.play();
      if (p && p.catch) p.catch(() => { v.muted = true; const p2 = v.play(); if (p2 && p2.catch) p2.catch(() => finish('blocked')); });
    });
  }

  // ---------------------------------------------------------------- pass -------------------------------------------------
  function passHost() { return document.querySelector('canvas[data-lev]'); }

  function pass(forced) {
    const g = C.game, host = passHost();
    if (!g || !host || C.passEl) return Promise.resolve('busy');
    return new Promise((resolve) => {
      const v = video('lev_pass', false);
      v.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;pointer-events:none;mix-blend-mode:screen;opacity:0;transition:opacity 1.1s ease-in-out;z-index:0';
      try {                                             // keep it behind the reels and the gaps beside them, off the side panels
        const G = g.geo(), x0 = Math.max(0, G.frameLeft - 110), x1 = Math.min(G.W, G.frameLeft + G.frameW + 110);
        v.style.clipPath = 'inset(0 ' + (G.W - x1) + 'px 0 ' + x0 + 'px)';
      } catch (e) { /* unclipped is still fine */ }
      host.parentNode.insertBefore(v, host.nextSibling);
      C.passEl = v; C.lastPass = performance.now();
      let done = false;
      const prev = { levOp: g.state.levOp, levOpT: g.state.levOpT };
      let end = (why) => {
        if (done) return; done = true;
        root.removeEventListener('pointerdown', onInput, true); root.removeEventListener('keydown', onInput, true);
        clearInterval(watch); clearTimeout(cap);
        v.style.transition = 'opacity ' + (why === 'input' ? '.35s' : '1.2s') + ' ease-in'; v.style.opacity = '0';
        try { g.setState({ levOp: prev.levOp == null ? 1 : prev.levOp, levOpT: '1.2s' }); } catch (e) { /* the game may be unmounting */ }
        setTimeout(() => { try { v.pause(); v.remove(); } catch (e) { /* gone */ } C.passEl = null; resolve(why); }, why === 'input' ? 380 : 1250);
        flog('cinemaPassEnd', { why });
      };
      const onInput = () => end('input');
      // a round starting by any route (autoplay, keyboard) also ends it: idle life never runs during a cycle
      const watch = setInterval(() => { if (g.busy || (g.state && (g.state.spinning || (g.state.bw && g.state.bw.show)))) end('cycle'); }, 120);
      const cap = setTimeout(() => end('timeout'), 9000);
      root.addEventListener('pointerdown', onInput, true); root.addEventListener('keydown', onInput, true);
      v.addEventListener('ended', () => end('ended'));
      v.addEventListener('error', () => end('error'));
      v.addEventListener('timeupdate', () => { if (v.duration && v.currentTime > v.duration - 0.45) end('ended'); });
      v.addEventListener('playing', () => {
        v.style.opacity = '0.82';
        try { g.setState({ levOp: 0, levOpT: '0.9s' }); } catch (e) { /* cosmetic only */ }   // the procedural silhouette steps aside for the real one
      }, { once: true });
      flog('cinemaPass', { forced: !!forced });
      // the first two seconds of the clip are empty water: start where the head is about to enter
      const seek = () => { try { if (v.currentTime < 1.9) v.currentTime = 1.9; } catch (e) { /* not seekable yet */ } };
      v.addEventListener('loadedmetadata', seek, { once: true }); seek();
      // the reels' plates clear while it passes, so the body is seen through the gaps, as they do for the eye
      const hadEye = !!(g.state && g.state.eyeUp);
      try { if (!hadEye) g.setState({ eyeUp: true }); } catch (e) { /* cosmetic */ }
      const oldEnd = end; end = (why) => { try { if (!hadEye) g.setState({ eyeUp: false }); } catch (e) { /* cosmetic */ } oldEnd(why); };
      const p = v.play(); if (p && p.catch) p.catch(() => end('blocked'));
    });
  }

  function idleTick() {
    const g = C.game;
    if (!g || C.passEl || C.busyIntro || document.hidden) return;
    const s = g.state || {};
    if (g.busy || s.spinning || s.auto || s.buyOpen || (s.bw && s.bw.show) || (s.feat && s.feat.show)) return;
    const now = performance.now();
    const idleFor = now - Math.max(g.lastInput || 0, (g.mouse && g.mouse.t) || 0, C.loadedAt);
    if (idleFor < IDLE_BEFORE_PASS_MS || now - C.lastPass < PASS_GAP_MS) return;
    pass(false);
  }

  // ---------------------------------------------------------------- install ----------------------------------------------
  function install(game) {
    C.game = game; C.loadedAt = performance.now();
    if (OFF) return;
    if (q('plate') === '1') {                        // opt-in preview: the Blender trench as a still under the reels
      const host = passHost();
      if (host) {
        const img = document.createElement('img');
        img.src = BASE + 'trench_plate.jpg'; img.alt = '';
        img.style.cssText = 'position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;pointer-events:none;mix-blend-mode:screen;opacity:.85;z-index:0';
        host.parentNode.insertBefore(img, host.nextSibling);
      }
    }
    if (!RM && q('intro') !== '0' && typeof game.showFeature === 'function') {
      const card = game.showFeature.bind(game);
      game.showFeature = async function (type) {
        if (INTRO_FOR[type]) {
          try {
            const cut = (C.introsPlayed > 0 || (game.state && game.state.turbo)) ? 'short' : 'full';
            C.introsPlayed++;
            await intro(cut);
          } catch (e) { console.warn('cinema intro', e); }
        }
        return card(type);
      };
    }
    if (!RM && q('pass') !== '0') {
      C.idleTimer = setInterval(() => { try { idleTick(); } catch (e) { console.warn('cinema pass', e); } }, 1000);
      if (q('cinema') === 'pass') setTimeout(() => pass(true), 2000);
    }
  }

  root.Cinema = { install };
  root.__cinema = { intro: (cut) => intro(cut || 'full'), pass: () => pass(true), state: C };
})(window);
