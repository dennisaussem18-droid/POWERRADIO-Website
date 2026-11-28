(() => {
  'use strict';

  // Crop the official, privacy-filtered player page, keeping its rendering intact.
  // Its iframe uses a fixed 1280 x 1800 CSS viewport. The visible camera rectangle
  // was measured from the provider's .video-box at that viewport, including fonts.
  document.querySelectorAll('[data-camera-crop]').forEach(tile => {
    const viewport = tile.querySelector('.mv-live-viewport');
    const crop = tile.querySelector('.mv-live-crop');
    const frame = crop.querySelector('iframe');
    const imageButton = crop.querySelector('.mv-camera-open');
    const expandButton = tile.querySelector('.mv-expand');
    const sourceWidth = Number(crop.dataset.sourceWidth);
    const sourceLeft = Number(crop.dataset.sourceLeft);
    const sourceTop = Number(crop.dataset.sourceTop);
    let wasFullscreen = false;
    let exitPending = false;

    function fitCamera() {
      const expanded = tile.classList.contains('mv-large');
      document.body.classList.toggle('camera-expanded', Boolean(document.querySelector('[data-camera-crop].mv-large')));
      const availableWidth = viewport.clientWidth;
      if (!availableWidth) return;
      const width = expanded
        ? Math.min(availableWidth, viewport.clientHeight * 16 / 9)
        : availableWidth;
      if (!width) return;
      crop.style.width = width + 'px';
      frame.style.transform = 'scale(' + width / sourceWidth + ') translate(-' + sourceLeft + 'px,-' + sourceTop + 'px)';
      imageButton.setAttribute('aria-expanded', String(expanded));
      imageButton.setAttribute('aria-label', expanded ? 'Kamerabild schließen' : 'Livebild vergrößern');
    }

    function exitCameraFullscreen() {
      if (document.fullscreenElement !== tile || exitPending) return;
      exitPending = true;
      Promise.resolve(document.exitFullscreen()).catch(() => {}).finally(() => { exitPending = false; });
    }

    // radio-app.js owns the expanded view. Run after its click handler so the
    // same close button, Escape handling and route changes keep working.
    expandButton.addEventListener('click', () => {
      fitCamera();
      if (tile.classList.contains('mv-large')) {
        if (document.fullscreenEnabled && tile.requestFullscreen) {
          try {
            Promise.resolve(tile.requestFullscreen()).then(() => {
              if (!tile.classList.contains('mv-large')) exitCameraFullscreen();
              fitCamera();
            }).catch(() => {}); // The existing expanded view is the fallback.
          } catch { /* The expanded view remains usable without native fullscreen. */ }
        }
      } else exitCameraFullscreen();
    });

    imageButton.addEventListener('click', () => expandButton.click());
    document.addEventListener('fullscreenchange', () => {
      const active = document.fullscreenElement === tile;
      if (wasFullscreen && !active && tile.classList.contains('mv-large')) expandButton.click();
      wasFullscreen = active;
      fitCamera();
    });

    new MutationObserver(() => {
      if (!tile.classList.contains('mv-large')) exitCameraFullscreen();
      fitCamera();
    }).observe(tile, { attributes: true, attributeFilter: ['class'] });

    if (window.ResizeObserver) new ResizeObserver(fitCamera).observe(viewport);
    window.addEventListener('resize', fitCamera);
    frame.addEventListener('load', fitCamera);
    fitCamera();
  });
})();
