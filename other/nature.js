/* HostLab nature easter egg — type "grow" anywhere.
   Pixel trees, grass, flowers and mushrooms sprout out of the seams
   (top edges of cards / boxes / footer), vines hang from the header.
   Type "grow" again to make them wither. */
(function () {
  const PX = 3; // screen pixels per art pixel
  const PAL = {
    d: '#0b5a26', g: '#00a83a', L: '#5cf28a', t: '#6b4a2b', p: '#ff78af',
    y: '#ffd84a', r: '#e0433a', w: '#f0f0ee', b: '#7fb8ff'
  };
  const UP = { // drawn standing on the seam (last row touches the line)
    pine: ['....d....', '...dgd...', '..dgLgd..', '...dgd...', '..dgggd..', '.dggLggd.', '..dgggd..',
           '.dgggggd.', 'dggLggggd', 'dgggggLgd', '....t....', '....t....'],
    oak: ['...ddddd...', '..dgggLgd..', '.dggggLggd.', 'dggggggggLd', 'dgLgggggggd', 'dggggggLggd',
          '.dgggggggd.', '..ddgtgdd..', '.....t.....', '.....t.....', '....ttt....'],
    grass: ['.L...L.', '.g.L.g.', 'gg.g.gg', 'ggggggg'],
    flower: ['.p.', 'pyp', '.p.', '.g.', 'Lg.', '.g.'],
    tulip: ['b.b', 'bbb', '.b.', '.gL', '.g.'],
    shroom: ['.rrr.', 'rwrwr', 'rrrrr', '.www.', '.www.'],
    sprout: ['L.L', '.g.', '.g.']
  };
  const DOWN = { // hanging from a seam (first row touches the line)
    vine: ['.g.', 'g..', 'gL.', '.g.', '..g', '.gL', '.g.', 'g..', 'gp.', '.g.'],
    vine2: ['g.', 'g.', '.g', 'Lg', '.g', 'g.', 'gL']
  };
  const WEIGHTS = ['grass', 'grass', 'grass', 'flower', 'flower', 'sprout', 'sprout', 'tulip', 'shroom', 'pine', 'oak'];

  const cache = {};
  function sprite(name, rows) {
    if (cache[name]) return cache[name];
    const w = Math.max(...rows.map(r => r.length)), h = rows.length;
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const x = c.getContext('2d');
    rows.forEach((r, j) => [...r].forEach((ch, i) => {
      if (PAL[ch]) { x.fillStyle = PAL[ch]; x.fillRect(i, j, 1, 1); }
    }));
    return (cache[name] = { url: c.toDataURL(), w, h });
  }

  const css = document.createElement('style');
  css.textContent = `
    #hl-nature { position:absolute; left:0; top:0; width:0; height:0; pointer-events:none; z-index:50; }
    #hl-nature img { position:absolute; image-rendering:pixelated; animation:hlGrow .7s steps(5) both; }
    #hl-nature img.down { transform-origin:top center; animation-name:hlHang; }
    #hl-nature img.up { transform-origin:bottom center; }
    #hl-nature.wither img { animation:hlWither .5s steps(4) both !important; }
    @keyframes hlGrow { from { transform:scaleY(0); } to { transform:scaleY(1); } }
    @keyframes hlHang { from { transform:scaleY(0); } to { transform:scaleY(1); } }
    @keyframes hlWither { to { transform:scaleY(0); opacity:0; } }
    @media (prefers-reduced-motion: reduce) { #hl-nature img { animation:none !important; } }`;
  document.head.appendChild(css);

  let layer = null;
  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = a => a[Math.floor(Math.random() * a.length)];

  function place(name, rows, x, y, down, delay) {
    const s = sprite(name, rows), img = document.createElement('img');
    img.src = s.url; img.alt = '';
    img.className = down ? 'down' : 'up';
    img.style.width = s.w * PX + 'px'; img.style.height = s.h * PX + 'px';
    img.style.left = Math.round(x - (s.w * PX) / 2) + 'px';
    img.style.top = Math.round(down ? y : y - s.h * PX) + 'px';
    img.style.animationDelay = delay + 's';
    layer.appendChild(img);
  }

  function grow() {
    layer = document.createElement('div'); layer.id = 'hl-nature';
    document.body.appendChild(layer);
    const sx = scrollX, sy = scrollY;
    let n = 0;
    document.querySelectorAll('.section-card, .card, .stat, footer, .grid-header').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.width < 40 || n > 90) return;
      const count = el.tagName === 'FOOTER' ? 8 : Math.ceil(rand(1, 3.5));
      for (let i = 0; i < count; i++, n++) {
        const name = pick(WEIGHTS);
        place(name, UP[name], sx + r.left + rand(14, r.width - 14), sy + r.top + 1, false, rand(0, 1.2));
      }
    });
    const h = document.querySelector('header');
    if (h) {
      const r = h.getBoundingClientRect();
      for (let i = 0; i < 6; i++) {
        const name = pick(Object.keys(DOWN));
        place(name, DOWN[name], sx + r.left + rand(20, r.width - 20), sy + r.bottom - 1, true, rand(0, 1));
      }
    }
    window.HostSound && HostSound.chime && HostSound.chime();
  }

  function wither() {
    const l = layer; layer = null;
    l.classList.add('wither');
    setTimeout(() => l.remove(), 600);
  }

  const toggle = () => (layer ? wither() : grow());
  let resizeT;
  addEventListener('resize', () => {
    if (!layer) return;
    clearTimeout(resizeT);
    resizeT = setTimeout(() => { layer.remove(); layer = null; grow(); }, 250);
  });

  const KEY = 'grow';
  let buf = '';
  addEventListener('keydown', e => {
    const tag = document.activeElement && document.activeElement.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || e.metaKey || e.ctrlKey || e.altKey || e.key.length !== 1) return;
    buf = (buf + e.key.toLowerCase()).slice(-KEY.length);
    if (buf === KEY) { buf = ''; toggle(); }
  });

  window.HostNature = { grow: () => layer || grow(), wither: () => layer && wither(), toggle };
})();
