/* Binary rain background — green 0/1 digits flowing top to bottom.
   Lightweight canvas animation (throttled ~22fps, DPR capped, pauses on hidden tab). */
(function () {
  'use strict';

  var canvas = document.getElementById('binaryRain');
  if (!canvas) return;
  var ctx = canvas.getContext('2d');
  if (!ctx) return;

  var prefersReduced = false;
  try {
    prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  } catch (e) {}

  var FONT_STACK = '"Space Grotesk", ui-monospace, "Courier New", monospace';
  var CHARS = '01';

  var w = 0;
  var h = 0;
  var dpr = 1;
  var fontSize = 14;
  var rowH = 17.5;
  var colW = 18;
  var columns = 0;
  var drops = [];
  var speeds = [];

  var rafId = null;
  var lastTs = 0;
  var FRAME_MS = 45; // ~22 fps: smooth flow without heavy CPU usage

  function rand(min, max) {
    return Math.random() * (max - min) + min;
  }

  function randomChar() {
    return CHARS[(Math.random() * 2) | 0];
  }

  function applyFont() {
    ctx.font = '600 ' + fontSize + 'px ' + FONT_STACK;
    ctx.textBaseline = 'top';
  }

  function primeTrails() {
    applyFont();
    for (var i = 0; i < columns; i++) {
      var x = i * colW + 2;
      var headY = drops[i] * rowH;
      for (var k = 1; k <= 14; k++) {
        var yy = headY - k * rowH;
        if (yy < -rowH) continue;
        var alpha = Math.max(0.02, 0.55 - k * 0.038);
        ctx.fillStyle = 'rgba(55,255,139,' + alpha.toFixed(2) + ')';
        ctx.fillText(randomChar(), x, yy);
      }
      ctx.fillStyle = Math.random() < 0.18 ? '#e6fff0' : '#7dffb0';
      ctx.fillText(randomChar(), x, headY);
    }
  }

  function drawStatic() {
    ctx.fillStyle = '#030014';
    ctx.fillRect(0, 0, w, h);
    applyFont();
    for (var i = 0; i < columns; i++) {
      var x = i * colW + 2;
      for (var y = 0; y < h; y += rowH) {
        if (Math.random() < 0.55) {
          ctx.fillStyle = 'rgba(55,255,139,' + rand(0.12, 0.5).toFixed(2) + ')';
          ctx.fillText(randomChar(), x, y);
        }
      }
    }
  }

  function setup() {
    w = window.innerWidth || document.documentElement.clientWidth || 1;
    h = window.innerHeight || document.documentElement.clientHeight || 1;
    dpr = Math.min(window.devicePixelRatio || 1, 1.5);

    canvas.width = Math.max(1, Math.floor(w * dpr));
    canvas.height = Math.max(1, Math.floor(h * dpr));
    canvas.style.width = w + 'px';
    canvas.style.height = h + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    fontSize = w < 600 ? 13 : 14;
    rowH = fontSize * 1.25;
    colW = w < 600 ? 16 : 18;
    columns = Math.ceil(w / colW);

    drops = new Array(columns);
    speeds = new Array(columns);
    for (var i = 0; i < columns; i++) {
      drops[i] = Math.floor(Math.random() * Math.ceil(h / rowH));
      speeds[i] = rand(0.35, 1.15);
    }

    ctx.fillStyle = '#030014';
    ctx.fillRect(0, 0, w, h);

    if (prefersReduced) {
      drawStatic();
    } else {
      primeTrails();
    }
  }

  function draw() {
    // Soft fade leaves the green trailing digits behind each falling head.
    ctx.fillStyle = 'rgba(3,0,20,0.14)';
    ctx.fillRect(0, 0, w, h);
    applyFont();

    for (var i = 0; i < columns; i++) {
      var x = i * colW + 2;
      var y = drops[i] * rowH;
      var ch = randomChar();

      ctx.fillStyle = Math.random() < 0.18 ? '#e6fff0' : '#7dffb0';
      ctx.fillText(ch, x, y);

      drops[i] += speeds[i];

      if (drops[i] * rowH > h + rowH && Math.random() > 0.975) {
        drops[i] = -Math.floor(Math.random() * 8);
        speeds[i] = rand(0.35, 1.2);
      }
    }
  }

  function loop(ts) {
    if (document.hidden) {
      rafId = null;
      return;
    }
    if (!lastTs) lastTs = ts;
    if (ts - lastTs >= FRAME_MS) {
      lastTs = ts;
      draw();
    }
    rafId = requestAnimationFrame(loop);
  }

  var resizeTimer = null;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      setup();
      if (!prefersReduced && rafId === null && !document.hidden) {
        lastTs = 0;
        rafId = requestAnimationFrame(loop);
      }
    }, 150);
  }, { passive: true });

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && !prefersReduced && rafId === null) {
      lastTs = 0;
      rafId = requestAnimationFrame(loop);
    }
  });

  setup();
  if (!prefersReduced) {
    rafId = requestAnimationFrame(loop);
  }
})();
