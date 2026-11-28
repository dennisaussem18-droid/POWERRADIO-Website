export function connectLiveMediaSession(audio, {
  getDetails, onPlayError = () => {},
  session = globalThis.navigator?.mediaSession,
  Metadata = globalThis.MediaMetadata
}) {
  if (!session) return { update() {} };
  let started = false;
  let signature = '';
  function update() {
    if (!started) return;
    try {
      const details = getDetails();
      const next = JSON.stringify(details);
      if (typeof Metadata === 'function' && next !== signature) {
        session.metadata = new Metadata(details);
        signature = next;
      }
      session.playbackState = audio.error ? 'none' : audio.paused ? 'paused' : 'playing';
    } catch { /* Browsers with partial support keep their normal audio controls. */ }
  }
  const handlers = {
    play: async () => { try { await audio.play(); } catch { onPlayError(); } },
    pause: () => audio.pause(),
    stop: () => audio.pause()
  };
  for (const [action, handler] of Object.entries(handlers)) {
    try { session.setActionHandler(action, handler); } catch { /* Optional action. */ }
  }
  for (const action of ['previoustrack', 'nexttrack', 'seekbackward', 'seekforward', 'seekto']) {
    try { session.setActionHandler(action, null); } catch { /* Live radio cannot seek. */ }
  }
  audio.addEventListener('play', () => { started = true; update(); });
  for (const event of ['pause', 'error', 'emptied', 'ended']) audio.addEventListener(event, update);
  return { update };
}
