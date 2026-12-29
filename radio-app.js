(() => {
  'use strict';
  const pages = new Set(['live', 'powerRadioTV', 'programm', 'regionalnews', 'wunschbox', 'musik']);
  const names = {live:'Radio',powerRadioTV:'TV',programm:'Programm',regionalnews:'News',wunschbox:'Wunschbox',musik:'Deine Musik'};
  let currentRoute = 'live';
  let tvStarted = false;
  const byId = id => document.getElementById(id);
  const tidy = value => String(value || '').replace(/\s*(?:[–—-]\s*)?\d{8}-\d+\b/g, '').trim();

  function syncPlayer() {
    const pop = selectedStation === 'powerradio-pop';
    const title = byId(pop ? 'popSong' : 'song').textContent;
    const name = pop ? 'POWER RADIO POP' : 'POWER RADIO';
    byId('currentTitle').textContent = title;
    byId('currentListeners').textContent = byId(pop ? 'popListeners' : 'listeners').textContent;
    byId('stationHeading').textContent = name;
    byId('stationGenre').textContent = pop ? 'Pop · Rock · Hip-Hop · 24/7' : 'Dein Sound. Deine Region.';
    byId('compactStation').textContent = name;
    byId('compactTitle').textContent = title;
    byId('mainPreview').classList.toggle('is-selected', !pop);
    byId('popPreview').classList.toggle('is-selected', pop);
    document.body.classList.toggle('pop-active', pop);
    const plan = stationPlans.find(p => p.station === selectedStation);
    const now = Date.now();
    const current = plan?.events.filter(e => e.t <= now && (e.end === null || e.end > now)).at(-1);
    const known = plan?.state === 'ok' || current?.special;
    byId('homeCurrent').textContent = plan?.state === 'loading' ? 'Sendeplan wird geladen …' : !known ? 'Sendeplan nicht verfügbar' : current ? tidy(current.name) : 'Musikmix auf ' + name;
    byId('homeCurrentRange').textContent = known && current ? localTime(current.t) + (Number.isFinite(current.end) ? ' – ' + localTime(current.end) : '') + ' Uhr' : '';
    byId('homeNext').textContent = tidy(byId(pop ? 'popNext' : 'mainNext').textContent);
    byId('homeCountdown').textContent = byId(pop ? 'popCountdown' : 'mainCountdown').textContent;
    const playing = !audio.paused;
    byId('compactPlay').classList.toggle('is-playing', playing);
    byId('compactPlay').setAttribute('aria-label', playing ? 'Radio pausieren' : 'Radio starten');
  }

  const observer = new MutationObserver(syncPlayer);
  for (const id of ['song','popSong','listeners','popListeners','mainNext','popNext','mainCountdown','popCountdown']) observer.observe(byId(id), {childList:true,characterData:true,subtree:true});
  document.querySelectorAll('[data-station]').forEach(button => button.addEventListener('click', syncPlayer));
  document.querySelectorAll('[data-switch]').forEach(button => button.addEventListener('click', () => {
    document.querySelector('[data-station="' + button.dataset.switch + '"]').click();
    byId('stationHeading').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth',block:'center'});
  }));
  audio.addEventListener('play',syncPlayer);
  audio.addEventListener('pause',syncPlayer);
  byId('compactPlay').addEventListener('click', () => byId('play').click());
  byId('volume').addEventListener('input', event => byId('volumeValue').textContent = event.target.value + ' %');

  async function startTV() {
    if (tvStarted) return;
    tvStarted = true;
    document.querySelectorAll('#powerRadioTV iframe[data-src]').forEach(frame => {frame.src=frame.dataset.src;});
    try {
      await new Promise((resolve,reject) => {
        if(window.Twitch?.Player){resolve();return;}
        const script=document.createElement('script');
        script.src='https://player.twitch.tv/js/embed/v1.js';
        script.onload=resolve;
        script.onerror=reject;
        document.head.append(script);
      });
    } catch {
      byId('prTvStatus').textContent='Twitch ist momentan nicht erreichbar · POWER RADIO Liveanzeige.';
    }
    try { await import('./power-radio-tv.js?v=20261229-offline-regio3'); }
    catch {
      tvStarted=false;
      byId('prTvStatus').textContent='Twitch nicht erreichbar · POWER RADIO Liveanzeige. Öffne TV später erneut, um Twitch zu prüfen.';
    }
  }

  function closeExpanded() {
    document.querySelectorAll('.mv-large').forEach(tile => {
      tile.classList.remove('mv-large');
      tile.querySelector('.mv-expand').setAttribute('aria-expanded','false');
    });
  }

  function showRoute(isNavigation = false) {
    let hash;try{hash=decodeURIComponent(location.hash.slice(1)).split('/')[0]}catch{hash='live'}
    if(hash==='main'){byId('main').focus();return;}
    const route=pages.has(hash)?hash:'live';
    const previousRoute=currentRoute;currentRoute=route;
    closeExpanded();
    document.querySelectorAll('[data-page]').forEach(page => {page.hidden=page.dataset.page!==route;});
    document.querySelectorAll('[data-nav]').forEach(link => {
      if(link.dataset.nav===(route==='musik'?'live':route))link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    });
    document.body.dataset.route=route;
    byId('compactPlayer').hidden=route==='live';
    document.title=names[route]+' · POWER RADIO';
    if(isNavigation&&route!==previousRoute){window.scrollTo({top:0,behavior:'instant'});byId(route).querySelector('h1')?.focus({preventScroll:true});}
    if(route==='powerRadioTV')void startTV();
    syncPlayer();
  }

  document.querySelectorAll('.mv-tile').forEach(tile => {
    const button=tile.querySelector('.mv-expand');
    button.setAttribute('aria-expanded','false');
    const toggle = () => {
      const expand=!tile.classList.contains('mv-large');
      closeExpanded();
      tile.classList.toggle('mv-large',expand);
      button.setAttribute('aria-expanded',String(expand));
      button.setAttribute('aria-label',expand?'Vergrößerung schließen':'Bild vergrößern');
    };
    button.addEventListener('click',toggle);
    tile.addEventListener('dblclick',event=>{if(!event.target.closest('button,a,iframe'))toggle();});
  });
  document.addEventListener('keydown',event=>{if(event.key==='Escape')closeExpanded();});
  window.addEventListener('hashchange',()=>showRoute(true));
  byId('main').setAttribute('tabindex','-1');
  showRoute();
})();

