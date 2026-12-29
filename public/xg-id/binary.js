/* Binary rain background — 0/1 digits always flowing top to bottom.
   Mostly green with occasional red streams; gentle speed.
   Lightweight canvas animation (throttled ~30fps, DPR capped, pauses only on hidden tab). */
(function () {
  'use strict';

  var canvas = document.getElementById('binaryRain');
  if (!canvas) return;
  var ctx = canvas.getContext('2d');
  if (!ctx) return;

  var FONT_STACK = '"Space Grotesk", ui-monospace, "Courier New", monospace';
  var CHARS = '01';
  var RED_CHANCE = 0.15;

  var w = 0;
  var h = 0;
  var dpr = 1;
  var fontSize = 14;
  var rowH = 17.5;
  var colW = 18;
  var columns = 0;
  var drops = [];
  var speeds = [];
  var isRed = [];

  var rafId = null;
  var lastTs = 0;
  var FRAME_MS = 33; // ~30 fps: smooth downward flow, still light on CPU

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

  function trailColor(red, alpha) {
    return red
      ? 'rgba(255,72,98,' + alpha.toFixed(2) + ')'
      : 'rgba(55,255,139,' + alpha.toFixed(2) + ')';
  }

  function headColor(red) {
    var hot = Math.random() < 0.2;
    if (red) return hot ? '#ffe1e6' : '#ff6b81';
    return hot ? '#e6fff0' : '#7dffb0';
  }

  function primeTrails() {
    applyFont();
    for (var i = 0; i < columns; i++) {
      var x = i * colW + 2;
      var headY = drops[i] * rowH;
      var red = isRed[i];
      for (var k = 1; k <= 20; k++) {
        var yy = headY - k * rowH;
        if (yy < -rowH) {
          yy += h + rowH * 2;
        }
        if (yy < -rowH) continue;
        var alpha = Math.max(0.02, 0.62 - k * 0.028);
        ctx.fillStyle = trailColor(red, alpha);
        ctx.fillText(randomChar(), x, yy);
      }
      ctx.fillStyle = headColor(red);
      ctx.fillText(randomChar(), x, headY);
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
    isRed = new Array(columns);
    for (var i = 0; i < columns; i++) {
      drops[i] = Math.floor(Math.random() * Math.ceil(h / rowH));
      speeds[i] = rand(0.28, 0.70);
      isRed[i] = Math.random() < RED_CHANCE;
    }

    ctx.fillStyle = '#030014';
    ctx.fillRect(0, 0, w, h);
    primeTrails();
  }

  function draw() {
    // Soft fade leaves the trailing 0/1 digits behind each falling head.
    ctx.fillStyle = 'rgba(3,0,20,0.11)';
    ctx.fillRect(0, 0, w, h);
    applyFont();

    for (var i = 0; i < columns; i++) {
      var x = i * colW + 2;
      var y = drops[i] * rowH;
      var ch = randomChar();
      var red = isRed[i];

      ctx.fillStyle = headColor(red);
      ctx.fillText(ch, x, y);

      drops[i] += speeds[i];

      if (drops[i] * rowH > h + rowH) {
        // Immediately restart at the top so every column keeps flowing non-stop.
        drops[i] = -Math.floor(Math.random() * 10);
        speeds[i] = rand(0.28, 0.70);
        isRed[i] = Math.random() < RED_CHANCE;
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

  function start() {
    if (rafId !== null || document.hidden) return;
    lastTs = 0;
    rafId = requestAnimationFrame(loop);
  }

  var resizeTimer = null;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      setup();
      start();
    }, 150);
  }, { passive: true });

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) start();
  });

  setup();
  start();
})();
