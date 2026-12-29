/* XG Thunder — ID Confirmation (new site logic)
   Uses the same /api/convert and /api/settings endpoints as the main tool.
   Tokens (access / JWT) are never rendered on screen — only public player info. */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };

  /* ---------------- Gate: Yes, Continue ---------------- */
  var gate = $('gateScreen');
  var main = $('mainScreen');
  var yesBtn = $('yesContinueBtn');

  if (yesBtn && gate && main) {
    yesBtn.addEventListener('click', function () {
      if (yesBtn.disabled) return;
      yesBtn.disabled = true;
      gate.classList.add('leaving');
      setTimeout(function () {
        gate.classList.add('gone');
        main.classList.remove('hidden');
        window.scrollTo(0, 0);
      }, 400);
    });
  }

  /* ---------------- Site settings (logo + provider links) ---------------- */
  fetch('/api/settings', { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (s) {
      if (!s) return;
      if (s.logo) {
        var logos = document.querySelectorAll('.site-logo');
        for (var i = 0; i < logos.length; i++) logos[i].src = s.logo;
      }
      (s.platforms || []).forEach(function (p) {
        var a = $('platform-' + p.id);
        if (a) {
          if (p.link) a.href = p.link;
          if (p.name) a.title = p.name;
        }
      });
    })
    .catch(function () {});

  /* ---------------- Input handling ---------------- */
  var tokenInp = $('tokenInp');
  var clearBtn = $('clearBtn');
  var genBtn = $('genBtn');
  var GEN_HTML = 'GENERATE ACCESS <i class="fas fa-arrow-right" style="font-size:12px"></i>';
  var currentResult = null;

  if (tokenInp) {
    tokenInp.addEventListener('input', function () {
      clearBtn.style.display = tokenInp.value.length ? 'block' : 'none';
    });
    tokenInp.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') {
        e.preventDefault();
        processToken();
      }
    });
  }

  if (clearBtn) {
    clearBtn.addEventListener('click', function () {
      tokenInp.value = '';
      clearBtn.style.display = 'none';
      tokenInp.focus();
    });
  }

  function extractEatToken(input) {
    if (input.indexOf('eat=') !== -1) {
      var match = input.match(/[?&]eat=([^&]+)/);
      if (match && match[1]) {
        try { return decodeURIComponent(match[1]); } catch (e) { return match[1]; }
      }
    }
    return input;
  }

  function showError(title, message) {
    $('errTitle').textContent = title;
    $('errMsg').textContent = message;
    $('errorBox').classList.remove('hidden');
  }

  function hideError() {
    $('errorBox').classList.add('hidden');
  }

  function hidePlayer() {
    currentResult = null;
    $('playerCard').classList.add('hidden');
  }

  /* ---------------- 5-step verification animation (display only) ---------------- */
  var stepsBox = $('verifySteps');
  var stepEls = document.querySelectorAll('#stepsList .vstep');
  var stepsCount = $('stepsCount');
  var stepsProgress = $('stepsProgress');
  var stepTimer = null;
  var stepTotal = stepEls.length || 5;
  var stepActive = -1;
  var stepDone = 0;
  var STEP_MS = 780;

  function paintSteps() {
    for (var i = 0; i < stepEls.length; i++) {
      var el = stepEls[i];
      var icon = el.querySelector('.vstep-state i');
      el.classList.remove('active', 'done');
      if (i < stepDone) {
        el.classList.add('done');
        if (icon) icon.className = 'fas fa-check';
      } else if (i === stepActive) {
        el.classList.add('active');
        if (icon) icon.className = 'fas fa-spinner fa-spin';
      } else if (icon) {
        icon.className = 'far fa-circle';
      }
    }
    if (stepsCount) {
      var shown = stepActive >= 0 ? stepActive + 1 : stepDone;
      stepsCount.textContent = Math.min(stepTotal, shown) + '/' + stepTotal;
    }
    if (stepsProgress) {
      var pct = stepActive >= 0
        ? ((stepActive + 0.55) / stepTotal) * 100
        : (stepDone / stepTotal) * 100;
      stepsProgress.style.width = pct + '%';
    }
  }

  function stopStepTimer() {
    if (stepTimer) { clearInterval(stepTimer); stepTimer = null; }
  }

  function startSteps() {
    if (!stepsBox) return;
    stopStepTimer();
    stepsBox.classList.remove('hidden', 'leaving');
    stepActive = 0;
    stepDone = 0;
    paintSteps();
    stepTimer = setInterval(function () {
      if (stepActive < 0) { stopStepTimer(); return; }
      if (stepActive >= stepTotal - 1) {
        // Hold on the final step until the real API response arrives.
        stopStepTimer();
        return;
      }
      stepDone = stepActive + 1;
      stepActive++;
      paintSteps();
    }, STEP_MS);
  }

  function abortSteps() {
    stopStepTimer();
    if (!stepsBox) return;
    stepsBox.classList.add('hidden');
    stepsBox.classList.remove('leaving');
  }

  function finishSteps() {
    return new Promise(function (resolve) {
      if (!stepsBox || stepsBox.classList.contains('hidden')) { resolve(); return; }
      stopStepTimer();

      function tick() {
        if (stepActive < 0) {
          // All steps marked done -> fade the panel out.
          setTimeout(function () {
            stepsBox.classList.add('leaving');
            setTimeout(function () {
              stepsBox.classList.add('hidden');
              stepsBox.classList.remove('leaving');
              resolve();
            }, 240);
          }, 420);
          return;
        }
        stepDone = stepActive + 1;
        if (stepDone < stepTotal) {
          stepActive = stepDone;
          paintSteps();
          setTimeout(tick, 170);
        } else {
          stepActive = -1;
          paintSteps();
          setTimeout(tick, 170);
        }
      }
      tick();
    });
  }

  /* ---------------- Convert EAT -> player info only ---------------- */
  async function processToken() {
    var input = tokenInp.value.trim();
    if (!input) { tokenInp.focus(); return; }

    var eatToken = extractEatToken(input);

    hideError();
    hidePlayer();

    genBtn.disabled = true;
    genBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> GENERATING...';
    startSteps();

    try {
      var response = await fetch(
        '/api/convert?eat=' + encodeURIComponent(eatToken) + '&src=' + encodeURIComponent(input.slice(0, 900))
      );
      var result = await response.json();

      if (result && result.error && String(result.error).indexOf('401') !== -1) {
        abortSteps();
        showError('Invalid Token', 'Wrong or expired eat token. Please login again.');
        return;
      }

      if (!result || (!result.access_token && !result.jwt_token)) {
        abortSteps();
        showError('Conversion Failed', (result && result.error) || 'Wrong or expired eat token. Please login again.');
        return;
      }

      await finishSteps();
      currentResult = result;
      renderPlayer(result);
      $('playerCard').classList.remove('hidden');
    } catch (err) {
      abortSteps();
      showError('Network Error', 'Failed to connect. Make sure server is running.');
    } finally {
      genBtn.disabled = false;
      genBtn.innerHTML = GEN_HTML;
    }
  }

  function renderPlayer(r) {
    var name = r.nickname || ('User ' + (r.account_id || ''));
    var uid = r.account_id || '-';
    var level = (r.level !== null && r.level !== undefined && r.level !== '') ? r.level : '-';
    var avatarUrl = r.avatar_url || (r.headPic ? 'https://ffitems.devhubx.org/items/' + r.headPic : '');
    var bannerUrl = r.banner_bg || (r.bannerId ? 'https://ffitems.devhubx.org/items/' + r.bannerId : '');

    var bg = $('bannerBg');
    if (bannerUrl) {
      bg.onerror = function () { bg.style.display = 'none'; };
      bg.src = bannerUrl;
      bg.style.display = 'block';
    } else {
      bg.removeAttribute('src');
      bg.style.display = 'none';
    }

    var av = $('bannerAvatar');
    if (avatarUrl) {
      av.onerror = function () { av.style.display = 'none'; };
      av.src = avatarUrl;
      av.style.display = 'block';
    } else {
      av.removeAttribute('src');
      av.style.display = 'none';
    }

    $('bannerName').textContent = name;
    $('bannerLevel').textContent = 'LEVEL ' + level;
    $('pName').textContent = name;
    $('pUid').textContent = uid;
    $('pLevel').textContent = level;
  }

  /* ---------------- Confirm My ID -> empty second page ---------------- */
  var confirmBtn = $('confirmBtn');
  if (confirmBtn) {
    confirmBtn.addEventListener('click', function () {
      if (!currentResult) return;
      try {
        /* Only public profile info is carried forward — never tokens. */
        sessionStorage.setItem('xgConfirmedId', JSON.stringify({
          nickname: currentResult.nickname || '',
          account_id: currentResult.account_id || '',
          level: currentResult.level,
          headPic: currentResult.headPic || '',
          bannerId: currentResult.bannerId || ''
        }));
      } catch (e) {}
      window.location.href = '/xg-id/confirm';
    });
  }

  if (genBtn) {
    genBtn.addEventListener('click', processToken);
  }
})();
