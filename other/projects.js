/* Shared project list — used by index.html (stats) and pages/web.html (grid). */
const PROJECTS = [
  {
    file:     'hplay.html',
    href:     'https://iwohost.github.io/hplaysite/',
    external: true,
    topColor: '#23845a',
    icon:     'other/logo/Hplay.png',
    title:    'Hplay',
    tags:     ['music', 'app'],
    desc:     'A music player for Android with a click wheel, for the music already on your phone. Spin to scroll, vinyl that spins in your covers\' colours, a home screen widget, and Your Year, Wrapped. Free, no account, nothing leaves your phone. In beta.'
  },
  {
    file:  'dither-lab.html',
    icon:  'other/logo/Dither.png',
    title: 'Dither Lab',
    tags:  ['visual', 'image'],
    desc:  'A specialized image processing tool used for applying various dithering algorithms to images. Users can upload photos, adjust parameters like exposure and quantization, and choose from multiple color palettes to create retro-style, pixelated artwork.'
  },
  {
    file:  'checklist.html',
    icon:  'other/logo/CheckList.png',
    title: 'Checklist',
    tags:  ['productivity', 'utility'],
    desc:  'A task management and checklist application designed with a high-contrast "Share Tech Mono" aesthetic. It features a countdown timer for items, customizable "default hours" for cooldown periods, and includes a confetti animation that triggers when tasks are completed.'
  },
  {
    file:  'text-animator-v4.html',
    icon:  'other/logo/Texter.png',
    title: 'Text Animator',
    tags:  ['visual', 'creative'],
    desc:  'A web-based utility for creating animated text videos. It provides a sidebar for entering text and customizing its appearance—including font style, color, and background—and supports exporting the final animation as a video file (WebM/MP4).'
  },
  {
    file:  'gatekeeper.html',
    icon:  'other/logo/Kepper.png',
    title: 'Link Gatekeeper',
    tags:  ['utility', 'fun'],
    desc:  'A link-sharing tool that makes recipients earn their way in. Paste any URL, get a shareable link — whoever opens it gets a random challenge: a countdown timer, a typewriter oath, or a binary decryption puzzle.'
  },
  {
    file:  'gap-relativity-enhanced.html',
    icon:  'other/logo/GapViz.png',
    title: 'Live Gap Visualizer',
    tags:  ['data', 'visual'],
    desc:  'How many days did you actually share with someone? Enter names and birth dates and find out. Overlap percentages, decade breakdowns, every lifespan on the same axis side by side. You open it to test it and end up staring at it for twenty minutes.'
  },
  {
    file:  'voicesynth.html',
    icon:  'other/logo/Voice_Synth.png',
    title: 'VoxSynth',
    tags:  ['audio', 'creative'],
    desc:  'A browser-based voice synthesizer that lets you record your own phonemes once and speak anything with them forever. Uses the Web Audio API to schedule syllables on a precise timeline with pitch shifting, jitter, overlap control, and beat interval tuning — producing a Mii-style babble effect from your own recorded voice.'
  },
  {
    file:  'flagmark.html',
    icon:  'other/logo/Flag_plac.png',
    title: 'FlagMark Poster Generator',
    tags:  ['visual', 'creative'],
    desc:  'A flag poster tool that analyzes colors, layout, and geometry to render every design as a technical print sheet. It produces a polished poster with color swatches, dimension arrows, grid overlays, and a clear infographic-style presentation.',
  },
  {
    file:  'burnnote.html',
    icon:  'other/logo/DataBurner.png',
    title: 'Burn Notes',
    tags:  ['utility'],
    desc:  'Write something. Encode it into a link. Send it. When the expiry hits, it\'s gone. No server, no logs, nothing to intercept. Everything happens in your browser. It looks like a terminal and acts like a secret.',
  },
  {
    file:  'signal-noise-radio.html',
    icon:  'other/logo/Radio.png',
    title: 'Lo-Fi <q> randome </q> Radio',
    tags:  ['audio'],
    desc:  'A client-side, procedurally generated lo-fi radio station that runs entirely in the browser without files, streams, or servers. It synthesizes music in real time using the Web Audio API layering bass lines, melodies, chord progressions, rain, hiss, and crackle and lets users shape the sound through nine live controls. Because all audio is computed locally from mathematical synthesis, no two sessions ever sound the same.',
  },
  {
    file:  'focus-room.html',
    title: 'Focus Guy',
    tags:  ['productivity', 'audio'],
    desc:  'A cozy concentration space with a Pomodoro timer, checklist, notes, ambient sounds (rain, café, forest), a YouTube music player with lo-fi presets, and rotating quotes. Everything persists in localStorage so your tasks and notes are there when you come back.',
  },
  {
    file:  'qr-forge.html',
    title: 'Dope QR',
    tags:  ['visual', 'utility', 'fun'],
    desc:  'A dope ass QR code generator. Like, a really dope ass QR code generator. You type something, it makes a dope ass QR code. Gradient dots, glowing eyes, chromatic aberration, seven dot shapes, eight presets — all in service of making the dopest ass QR code you have ever seen in your life. It scans. It glows. It is, without question, a dope ass QR code generator.',
  },

  {
    file:  'terminal.html',
    title: 'HostLab Terminal',
    tags:  ['utility', 'fun'],
    desc:  'A terminal interface for HostLab tools — usable three ways. Open it here in the browser and type commands. Install the Python CLI and run hostlab from your own terminal. Or skip installs entirely and curl the live API from any machine. Type hostlab install inside to see how.',
  },

  {
    file:  'analog-horror.html',
    icon:  'other/logo/HLab_Logo.png',
    title: 'VHS Processor',
    tags:  ['visual', 'video', 'audio'],
    desc:  'Transform any video into authentic analog horror. Upload a clip and the tool adds VHS tracking errors, CRT scanlines, tape noise, chromatic aberration, head-switching artifacts, and a found footage timestamp — all locally in your browser with no upload. Silence detection drives reactive static via Web Audio API.'
  },

  {
    href:  'backrooms.html',
    file:  'backrooms.html',
    title: 'The Backrooms',
    tags:  ['visual', 'fun', 'creative'],
    desc:  'Infinite, procedurally generated backrooms. Endless in every direction — drift back and the same rooms are there. Drag to pan with fling momentum, scroll or +/− to zoom. No menu, no character. Just the rooms.',
  },

  {
    file:  'talia.html',
    title: 'Talia',
    tags:  ['visual', 'creative', 'utility'],
    desc:  'Custom card deck maker. Pips 2–10 and corner indices draw themselves — you just upload artwork for faces (Jack, Queen, King, Ace). Supports font selection, 4-colour pips, jokers, custom card backs, and exports the whole deck to a print-ready PDF on one sheet.',
  },

  {
    file:  'dot420.html',
    title: '.420',
    tags:  ['image', 'utility', 'fun'],
    desc:  'Every file exactly 420,000 bytes — not a guideline, a law. Drop an image, watch the engine race WebP against JPEG across six resolutions, crown the winner by SSIM score, and pad the leftovers with a secret stash and a tiny Bytebeat hum. Proudly lossy. Suspiciously good.',
  },

  {
    file:  'dj-queue.html',
    title: 'The Wall — DJ Queue',
    tags:  ['audio', 'fun', 'utility'],
    desc:  'A party song-request wall. Guests scrawl track requests up on a torn-paper board, stamp them up or riot them down, and once a request earns enough upvotes it gets auto-promoted to the DJ\'s live queue. Room codes let anyone join from their phone — no accounts, no app.',
  },

  {
    file:  'porch-light-radio.html',
    title: 'Porch Light Radio',
    tags:  ['audio', 'fun', 'creative'],
    desc:  'An endless lofi tune that writes itself, playing over a pixel farm that keeps living while the tab is open. The farmer buys seeds, raises animals, digs in the mine, pays his taxes and maybe falls in love — and the band follows whatever he is doing. Seasons turn, the journal fills up, nothing repeats.',
  },

  {
    file:  'tie-cutout.html',
    title: 'Tie Cutout Generator',
    tags:  ['creative', 'visual', 'utility'],
    desc:  'A real tie shape, split across printer pages. Pick a pattern — stripes, plaid, your own photo, even 3D cube illusions — set the length and width, then print, cut, overlap the glue tabs and tape. Or switch it to a panel and make something far bigger than a sheet: 1×1, 2×3, 4×5 pages, each tile labelled and tabbed so it goes back together. Try it on a mannequin before you waste the paper. Exports a print-ready PDF.',
  },

  {
    file:  'szesc-komor.html',
    title: 'Sześć komór',
    tags:  ['fun', 'audio'],
    desc:  'Russian roulette as a pass-the-phone party game, in Polish. One revolver, one phone: load the cylinder, spin it, hold the phone to your head and shake to pull the trigger. Blank means you pass it on, live means you are out. Low-res 3D, a voice that calls the rounds, and one re-spin per turn if your nerve goes.',
  },

  {
    file:  'wormhole-transit.html',
    title: 'Wormhole Transit',
    tags:  ['fun', 'visual'],
    desc:  'Press the button in the transit chamber and the room gets torn apart — alarm, sirens, the walls spaghettify into a WebGL event horizon — then spits you out at a random corner of the good web. Twenty hand-picked destinations, no repeats until the pool runs dry.',
  },

  {
    href:  'minken/',
    file:  'minken',
    title: 'MINKEN',
    tags:  ['fun', 'audio'],
    desc:  'Gra w zombie na całą wieś, na telefonach z GPS.',
  },

  {
    file:  'top-10.html',
    title: 'top 10',
    tags:  ['fun'],
    desc:  'Pass-the-phone party game for 3 to 50, in Polish. Everyone gets a secret number on a scale, the captain reads out a prompt — best excuse for skipping school, worst thing in the fridge after a party — and you answer so your answer matches your number. Then the captain guesses who held what. Forty-two prompts, your own if you want, torn-paper and sticky-tape look.',
  },

  /* ────────────────────────────────────────────
     ADD NEW PROJECTS BELOW THIS LINE:
     {
       file:  'your-file.html',
       title: 'Your Title',
       desc:  'Your description here.'
     },
  ──────────────────────────────────────────── */
];
