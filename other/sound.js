/* HostLab sound library — tiny Web Audio synth, no audio files.
   HostSound.whoosh(speed) · HostSound.tick() · HostSound.pop() · HostSound.toggle()
   Auto: tick on hovering links/cards, pop on click.
   Browsers only allow sound after the first click / key press on the page. */
(function () {
  const KEY = 'hostlab-sound';
  let on = true, ctx = null, master = null, noiseBuf = null;
  try { on = localStorage.getItem(KEY) !== 'off'; } catch (e) {}

  function init() {
    if (ctx) return ctx.state === 'running';
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return false;
    ctx = new AC();
    master = ctx.createGain(); master.gain.value = 0.5; master.connect(ctx.destination);
    noiseBuf = ctx.createBuffer(1, ctx.sampleRate * 0.5, ctx.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    return false;
  }
  const ready = () => on && ctx && ctx.state === 'running';

  function env(g, t, peak, attack, decay) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, t + attack + decay);
  }

  /* air cut — band-passed noise sweeping down, louder/brighter when faster */
  function whoosh(speed = 3) {
    if (!ready()) return;
    const t = ctx.currentTime, s = Math.min(speed, 10);
    const src = ctx.createBufferSource(); src.buffer = noiseBuf;
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.Q.value = 1.2;
    bp.frequency.setValueAtTime(900 + s * 260, t);
    bp.frequency.exponentialRampToValueAtTime(300 + s * 40, t + 0.22);
    const g = ctx.createGain(); env(g, t, 0.03 + s * 0.012, 0.03, 0.2);
    src.connect(bp).connect(g).connect(master);
    src.start(t); src.stop(t + 0.3);
  }

  /* soft mechanical click for hover */
  function tick() {
    if (!ready()) return;
    const t = ctx.currentTime;
    const o = ctx.createOscillator(); o.type = 'triangle';
    o.frequency.setValueAtTime(2400, t); o.frequency.exponentialRampToValueAtTime(1200, t + 0.03);
    const g = ctx.createGain(); env(g, t, 0.06, 0.002, 0.04);
    o.connect(g).connect(master); o.start(t); o.stop(t + 0.06);
  }

  /* rounder pop for clicks */
  function pop() {
    if (!ready()) return;
    const t = ctx.currentTime;
    const o = ctx.createOscillator(); o.type = 'sine';
    o.frequency.setValueAtTime(520, t); o.frequency.exponentialRampToValueAtTime(180, t + 0.09);
    const g = ctx.createGain(); env(g, t, 0.18, 0.004, 0.12);
    o.connect(g).connect(master); o.start(t); o.stop(t + 0.15);
  }

  /* soft rising pentatonic chime (used by the nature egg) */
  function chime() {
    if (!ready()) return;
    const t = ctx.currentTime;
    [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
      const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = f;
      const g = ctx.createGain(); env(g, t + i * 0.09, 0.07, 0.01, 0.6);
      o.connect(g).connect(master); o.start(t + i * 0.09); o.stop(t + i * 0.09 + 0.7);
    });
  }

  function setOn(v) {
    on = v;
    try { localStorage.setItem(KEY, v ? 'on' : 'off'); } catch (e) {}
    if (btn) btn.textContent = v ? '♪ ON' : '♪ OFF';
    if (v) { init(); ctx && ctx.resume(); pop(); }
  }

  /* unlock audio on first gesture */
  function unlock() { init(); if (ctx && ctx.state !== 'running') ctx.resume(); }
  addEventListener('pointerdown', unlock, { capture: true });
  addEventListener('keydown', unlock, { capture: true });

  /* hover tick / click pop on interactive things */
  const SEL = 'a, button, [role="button"], .card, .section-card, summary, label';
  let lastHover = null;
  addEventListener('mouseover', e => {
    const el = e.target.closest && e.target.closest(SEL);
    if (el && el !== lastHover) tick();
    lastHover = el;
  });
  addEventListener('pointerdown', e => {
    if (e.target.closest && e.target.closest(SEL)) pop();
  });

  /* little toggle in the corner */
  let btn = null;
  addEventListener('DOMContentLoaded', () => {
    btn = document.createElement('button');
    btn.id = 'hl-sound';
    btn.type = 'button';
    btn.title = 'Toggle sound';
    btn.textContent = on ? '♪ ON' : '♪ OFF';
    btn.style.cssText = 'position:fixed;left:12px;bottom:12px;z-index:9999;font:10px "Syne Mono",monospace;' +
      'letter-spacing:.1em;padding:5px 8px;background:#0c0c0c;color:#00a83a;border:1px solid #1f3a26;opacity:.75';
    btn.onclick = () => setOn(!on);
    document.body.appendChild(btn);
  });

  window.HostSound = { whoosh, tick, pop, chime, toggle: () => setOn(!on), get on() { return on; } };
})();
