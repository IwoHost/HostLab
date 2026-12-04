/* HostLab nature easter egg — type "grow" anywhere.
   Pixel trees, grass, flowers and mushrooms sprout out of the seams
   (top edges of cards / boxes / footer), vines hang from the header.
   Type "grow" again to make them wither. */
(function () {
  const PAL = {
    O: '#2b1d14', D: '#2f6b3a', G: '#4f9a3f', L: '#8fd05a', Y: '#c8ef7a',
    T: '#8a5530', t: '#5a3520', P: '#f28cb1', p: '#c45a85', S: '#ffd23f',
    s: '#e8962e', R: '#d9443a', W: '#fff4e0', B: '#7fb0ff', K: '#9aa0a8',
    k: '#62676f', F: '#c08a52', f: '#8a5a30'
  };
  /* big pieces anchor a cluster, small ones fill around it */
  const BIG = {
    tree: ['.....OOOOOO.....', '...OOGGLLGGOO...', '..OGGLLYLLGGGO..', '.OGGLYLLLGGGDGO.',
           '.OGLLLGGGGGDDGO.', 'OGGLGGGGDGGGDDGO', 'OGGGGGDGGGGDDDGO', 'ODGGGGGGGGDDGDDO',
           'ODDGGDGGGDDDDDDO', '.ODDDGGDDDDDDDO.', '..OODDDDDDDDOO..', '....OOOTTOOO....',
           '......OTtO......', '......OTtO......', '.....OTTttO.....', '....OTTOOttO....'],
    pine: ['.......O.......', '......OLO......', '.....OLGGO.....', '....OLGGDGO....',
           '.....OGGDO.....', '....OLGGGDO....', '...OLGGGDDGO...', '....OGGGDDO....',
           '...OLGGGGDDO...', '..OLGGGGDDDGO..', '.OLGGGGGDDDDGO.', 'OOOOOOOOOOOOOOO',
           '......OTtO.....', '......OTtO.....', '.....OOOOOO....'],
    bush: ['...OOOOOO...', '.OOGGLLGGOO.', 'OGGLRGGGRGGO', 'OGLLGGGRGDGO', 'ODGGRGGGGDDO',
           'ODDGGGDDGDDO', '.ODDDDDDDDO.', '..OOOOOOOO..'],
    sunflower: ['...OOO...', '..OSSSO..', '.OSSsSSO.', 'OSSsTsSSO', 'OSsTtTsSO', 'OSSsTsSSO',
                '.OSSsSSO.', '..OSSSO..', '...OGO...', '.OOLGO...', 'OLLGGO...', '.OOOGO...',
                '...OGOO..', '...OGLLO.', '...OGOO..', '...OGO...'],
    fence: ['.OO....OO...', 'OFFO..OFFO..', 'OFFOOOOFFOOO', 'OFFFFFFFFFFF', 'OFfOOOOFfOOO',
            'OFFFFFFFFFFF', 'OFfOOOOFfOOO', 'OFFO..OFFO..', 'OOOO..OOOO..']
  };
  const SMALL = {
    grass: ['..O...O..', '.OLO.OLO.', '.OGO.OGO.', 'O.OGOGO.O', 'OLOGGGOLO', 'OGGGGGGGO', '.OOOOOOO.'],
    flower: ['.O.O.', 'OPOPO', '.OWO.', 'OPOPO', '.OGO.', 'OLGO.', '.OGO.'],
    blue: ['.O.O.', 'OBOBO', '.OSO.', 'OBOBO', '.OGO.', '.OGLO', '.OGO.'],
    shroom: ['..OOOO..', '.ORRWRO.', 'ORWRRRRO', 'OOOOOOOO', '..OWWO..', '..OWWO..', '..OOOO..'],
    rock: ['..OOOO..', '.OKKKkO.', 'OKKKKkkO', 'OkKKkkkO', '.OOOOOO.']
  };
  const VINE = ['.OO.', 'OGLO', '.OGO', 'OLGO', 'OGO.', 'OGOO', '.OGLO', '.OGO.', 'OLGO.', 'OGO..',
                'OPO..', '.O...'];
  const BUTTERFLY = ['O...O', 'PO.OP', 'pPOPp', '.OWO.', 'PO.OP'];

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
    #hl-nature img { position:absolute; image-rendering:pixelated; animation:hlGrow .8s steps(6) both; filter:drop-shadow(0 3px 0 rgba(0,0,0,.35)); }
    #hl-nature img.fly { animation:hlFly 3.2s ease-in-out infinite alternate, hlFlap .3s steps(2) infinite; transform-origin:center; }
    @keyframes hlFly { from { translate:0 0; } to { translate:60px -40px; } }
    @keyframes hlFlap { 50% { scale:.55 1; } }
    #hl-nature img.down { transform-origin:top center; animation-name:hlHang; filter:none; }
    #hl-nature img.up { transform-origin:bottom center; }
    #hl-nature.wither img, #hl-nature.wither img.fly { animation:hlWither .5s steps(4) both !important; }
    @keyframes hlGrow { from { transform:scaleY(0); } to { transform:scaleY(1); } }
    @keyframes hlHang { from { transform:scaleY(0); } to { transform:scaleY(1); } }
    @keyframes hlWither { to { transform:scaleY(0); opacity:0; } }
    @media (prefers-reduced-motion: reduce) { #hl-nature img { animation:none !important; } }`;
  document.head.appendChild(css);

  let layer = null;
  const rand = (a, b) => a + Math.random() * (b - a);
  const pick = a => a[Math.floor(Math.random() * a.length)];

  function place(name, rows, x, y, mode, delay, px) {
    const sp = sprite(name, rows), img = document.createElement('img');
    img.src = sp.url; img.alt = '';
    img.className = mode;
    const w = sp.w * px, h = sp.h * px;
    img.style.width = w + 'px'; img.style.height = h + 'px';
    img.style.left = Math.round(x - w / 2) + 'px';
    img.style.top = Math.round(mode === 'down' ? y : mode === 'fly' ? y - h / 2 : y - h + px) + 'px';
    img.style.animationDelay = delay + 's';
    layer.appendChild(img);
  }

  /* a cozy little patch: one big piece + small things around it */
  function cluster(x, y, big, d0, spread = 50) {
    const PX = 5;
    if (big) { const n = pick(Object.keys(BIG)); place(n, BIG[n], x, y, 'up', d0, PX); }
    const k = Math.ceil(rand(2, 5));
    for (let i = 0; i < k; i++) {
      const n = pick(Object.keys(SMALL));
      place(n, SMALL[n], x + rand(-spread, spread), y, 'up', d0 + rand(0.2, 1), PX);
    }
  }

  function grow() {
    layer = document.createElement('div'); layer.id = 'hl-nature';
    document.body.appendChild(layer);
    const sx = scrollX, sy = scrollY, W = document.documentElement.clientWidth;
    const spots = [];
    /* long seams: patches hugging the left and right sides */
    document.querySelectorAll('.grid-header, footer, .hero, section').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.width < W * 0.6) return;
      const y = sy + (el.classList.contains('hero') ? r.bottom : r.top);
      spots.push([sx + rand(10, 40), y, true, 50], [sx + W - rand(10, 40), y, true, 50]);
    });
    /* boxes: small patches on a top corner */
    document.querySelectorAll('.section-card, .card, .stat').forEach(el => {
      if (Math.random() > 0.45) return;
      const r = el.getBoundingClientRect();
      const left = Math.random() < 0.5;
      spots.push([sx + (left ? r.left + 30 : r.right - 30), sy + r.top, false, 30]);
    });
    spots.slice(0, 30).forEach(([x, y, big, spread]) => cluster(x, y, big, rand(0, 1.4), spread));
    /* vines on the header's sides */
    const h = document.querySelector('header');
    if (h) {
      const r = h.getBoundingClientRect();
      [rand(20, 120), rand(60, 200), W - rand(20, 120), W - rand(60, 200)].forEach(x =>
        place('vine', VINE, sx + x, sy + r.bottom - 1, 'down', rand(0, 1), 5));
    }
    /* a couple of butterflies */
    for (let i = 0; i < 3 && spots.length; i++) {
      const [x, y] = pick(spots);
      place('fly', BUTTERFLY, x + rand(-40, 40), y - rand(60, 140), 'fly', rand(0, 2), 4);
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
