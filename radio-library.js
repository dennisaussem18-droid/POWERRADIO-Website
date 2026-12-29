import { STATIONS, STORAGE_KEY, normalizeSong, playKey, mergeHistory, restoreFavorites,
  serializeFavorites, filterFavorites, mediaDetails } from './radio-library-data.js?v=20261128-music1';

import { connectLiveMediaSession } from './radio-media-session.js?v=20261128-music1';

const byId = id => document.getElementById(id);
const audio = byId('audio');
const HISTORY_POLL_MS = 20000;
const current = window.powerRadioSongs || Object.create(null);
const histories = new Map(Object.keys(STATIONS).map(station => [station, { songs: [], error: '', loading: false, fetched: 0 }]));
const lastMusic = new Map(Object.keys(STATIONS).map(station => [station, normalizeSong(current[station], station)]));
let favorites = new Map();
let persistent = true;
let historyStation = activeStation();
let wasInLibrary = false;
let noticeTimer;

function activeStation() {
  return document.querySelector('[data-station][aria-pressed="true"]')?.dataset.station || 'powerradio';
}
function savedMode() { return location.hash === '#musik/merkliste'; }
function inLibrary() { return !byId('musik').hidden; }
function node(tag, className, content) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (content != null) el.textContent = content;
  return el;
}

try { favorites = new Map(restoreFavorites(localStorage.getItem(STORAGE_KEY)).map(song => [song.key, song])); }
catch { persistent = false; }

function notice(message) {
  clearTimeout(noticeTimer);
  for (const id of ['favoriteFeedback', 'libraryNotice']) byId(id).textContent = message;
  noticeTimer = setTimeout(() => { for (const id of ['favoriteFeedback', 'libraryNotice']) byId(id).textContent = ''; }, 5500);
}

function updateFavoriteButtons() {
  document.querySelectorAll('[data-favorite-key]').forEach(button => {
    const saved = favorites.has(button.dataset.favoriteKey);
    button.setAttribute('aria-pressed', String(saved));
    button.classList.toggle('is-saved', saved);
    const label = button.querySelector('[data-favorite-label]');
    if (label) label.textContent = saved ? 'Gemerkt' : 'Merken';
    button.setAttribute('aria-label', (saved ? 'Aus Merkliste entfernen: ' : 'Song merken: ') + button.dataset.songLabel);
  });
  document.querySelectorAll('[data-saved-count]').forEach(el => { el.textContent = String(favorites.size); });
  byId('favoritesStorageHint').textContent = persistent
    ? 'Deine Merkliste wird auf diesem Gerät gespeichert.'
    : 'Dein Browser blockiert das Speichern. Die Merkliste bleibt nur für diese Sitzung erhalten.';
}

function toggleFavorite(song) {
  if (!song) return;
  const removing = favorites.has(song.key);
  if (!removing && favorites.size >= 500) { notice('Deine Merkliste ist voll. Entferne zuerst einen Titel.'); return; }
  const focusInSaved = byId('savedSongs').contains(document.activeElement);
  const oldIndex = focusInSaved ? Array.from(byId('savedSongs').querySelectorAll('button')).indexOf(document.activeElement) : -1;
  if (removing) favorites.delete(song.key);
  else favorites.set(song.key, { ...song, savedAt: new Date().toISOString() });
  try { localStorage.setItem(STORAGE_KEY, serializeFavorites(favorites.values())); persistent = true; }
  catch { persistent = false; }
  updateFavoriteButtons();
  renderFavorites();
  if (focusInSaved) {
    const buttons = byId('savedSongs').querySelectorAll('button');
    (buttons[Math.min(oldIndex, buttons.length - 1)] || byId('librarySavedTab')).focus();
  }
  notice(removing ? '„' + song.title + '“ aus der Merkliste entfernt.'
    : '„' + song.title + '“ ' + (persistent ? 'gemerkt.' : 'für diese Sitzung gemerkt.'));
}

function favoriteButton(song) {
  const button = node('button', 'song-heart');
  button.type = 'button';
  button.dataset.favoriteKey = song.key;
  button.dataset.songLabel = [song.artist, song.title].filter(Boolean).join(' – ');
  const icon = node('img', 'icon'); icon.src = './icons/heart.svg'; icon.alt = '';
  button.append(icon);
  button.addEventListener('click', () => toggleFavorite(song));
  return button;
}

function whenPlayed(value) {
  if (!value) return '';
  const date = new Date(value);
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Berlin' });
  const time = new Intl.DateTimeFormat('de-DE', { timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit' }).format(date);
  return today.format(date) === today.format(new Date()) ? time + ' Uhr'
    : new Intl.DateTimeFormat('de-DE', { timeZone: 'Europe/Berlin', day: '2-digit', month: '2-digit' }).format(date) + ' · ' + time + ' Uhr';
}

function songRow(song, saved = false) {
  const row = node('li', 'music-row');
  const copy = node('div', 'music-row-copy');
  const live = !saved && normalizeSong(current[historyStation], historyStation);
  const isCurrent = live && playKey(live) === playKey(song);
  copy.append(node('span', 'music-row-meta', saved ? STATIONS[song.station] : isCurrent ? 'LÄUFT GERADE' : whenPlayed(song.startedAt)));
  copy.append(node('strong', 'music-row-title', song.title));
  copy.append(node('span', 'music-row-artist', song.artist || 'Interpret nicht angegeben'));
  row.append(copy, favoriteButton(song));
  return row;
}

function emptyState(title, description) {
  const box = node('li', 'music-empty');
  box.append(node('strong', '', title), node('p', '', description));
  return box;
}

function renderFavorites() {
  const all = Array.from(favorites.values()).sort((a, b) => (Date.parse(b.savedAt) || 0) - (Date.parse(a.savedAt) || 0));
  const filtered = filterFavorites(all, byId('favoritesSearch').value);
  byId('savedSongs').replaceChildren(...(filtered.length ? filtered.map(song => songRow(song, true))
    : [emptyState(all.length ? 'Kein passender Titel gefunden.' : 'Deine Lieblingssongs warten noch.',
      all.length ? 'Versuche einen anderen Titel oder Interpreten.' : 'Tippe beim laufenden Song oder im Verlauf auf das Herz.')]));
  updateFavoriteButtons();
}

function previousFive(station) {
  const live = normalizeSong(current[station], station) || (!current[station] ? lastMusic.get(station) : null);
  return mergeHistory(histories.get(station)?.songs, null, station)
    .filter(song => !live || playKey(song) !== playKey(live)).slice(0, 5);
}

let homeRenderSignature = '';
function renderHomeHistory() {
  const station = activeStation();
  const state = histories.get(station);
  const list = byId('homeRecentSongs');
  const label = byId('homeRecentStation');
  const status = byId('homeRecentStatus');
  if (!list || !label || !status || !state) return;
  const songs = previousFive(station);
  const message = state.error ? 'Verlauf momentan nicht erreichbar. ' + (songs.length ? 'Letzter verfügbarer Stand.' : 'Bitte später neu versuchen.') :
    state.loading && !songs.length ? 'Letzte Songs werden geladen …' :
    songs.length === 0 ? 'Derzeit keine Musiktitel verfügbar.' :
    songs.length < 5 ? 'Aktuell ' + songs.length + ' letzte Musiktitel verfügbar.' : '';
  const signature = JSON.stringify([station, message, songs.map(playKey)]);
  if(signature === homeRenderSignature) return;
  homeRenderSignature = signature;
  label.textContent = STATIONS[station];
  status.textContent = message;
  status.hidden = !message;
  list.setAttribute('aria-busy', String(state.loading && !songs.length));
  list.replaceChildren(...songs.map(song => {
    const row = node('li','home-recent-row');
    const info = node('div','home-recent-info');
    info.append(node('strong','home-recent-title',song.title),
      node('span','home-recent-artist',song.artist || 'Interpret nicht angegeben'));
    row.append(info,favoriteButton(song));
    return row;
  }));
  updateFavoriteButtons();
}

function renderHistory() {
  const state = histories.get(historyStation);
  const songs = previousFive(historyStation);
  byId('historyStationName').textContent = STATIONS[historyStation];
  byId('historyStatus').textContent = state.error || (state.loading ? 'Songverlauf wird geladen …' : 'Die letzten 5 gespielten Songs auf ' + STATIONS[historyStation]);
  byId('historyReload').disabled = state.loading;
  byId('recentSongs').setAttribute('aria-busy', String(state.loading));
  byId('recentSongs').replaceChildren(...(songs.length ? songs.map(song => songRow(song))
    : [emptyState(state.loading ? 'Einen Moment …' : state.error ? 'Verlauf gerade nicht erreichbar.' : 'Noch keine Musiktitel verfügbar.',
      state.loading ? 'Wir laden die letzten Songs.' : state.error ? 'Versuche es gleich mit „Neu laden“ noch einmal.' : 'Nachrichten und Jingles erscheinen hier nicht.')]));
  document.querySelectorAll('[data-history-station]').forEach(button => {
    button.setAttribute('aria-pressed', String(button.dataset.historyStation === historyStation));
  });
  updateFavoriteButtons();
}

async function fetchHistory(station, force = false) {
  const state = histories.get(station);
  if (!state || state.loading || (!force && Date.now() - state.fetched < HISTORY_POLL_MS)) return;
  state.loading = true; state.error = '';
  if (station === historyStation) renderHistory();
  if (station === activeStation()) renderHomeHistory();
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  try {
    const endpoint = new URL('https://api.laut.fm/station/' + station + '/last_songs');
    endpoint.searchParams.set('_', String(Date.now()));
    const response = await fetch(endpoint.href, { signal: controller.signal, cache: 'no-store' });
    if (!response.ok) throw new Error('History unavailable');
    const data = await response.json();
    if (!Array.isArray(data)) throw new Error('Invalid history');
    state.songs = mergeHistory([...data, ...state.songs], null, station);
    state.fetched = Date.now();
  } catch { state.error = 'Die vorherigen Titel können momentan nicht geladen werden.'; }
  finally { clearTimeout(timeout); state.loading = false; if (station === historyStation) renderHistory(); if (station === activeStation()) renderHomeHistory(); }
}

function updateCurrentFavorite() {
  const song = normalizeSong(current[activeStation()], activeStation());
  const button = byId('currentFavorite');
  button.disabled = !song;
  if (song) {
    button.dataset.favoriteKey = song.key;
    button.dataset.songLabel = [song.artist, song.title].filter(Boolean).join(' – ');
    button.title = 'Diesen Musiktitel in deiner Merkliste speichern';
  } else {
    delete button.dataset.favoriteKey;
    button.classList.remove('is-saved'); button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', 'Aktuellen Song merken');
    button.querySelector('[data-favorite-label]').textContent = 'Merken';
    button.title = 'Sobald ein Musiktitel angezeigt wird, kannst du ihn merken.';
  }
  updateFavoriteButtons();
}

const mediaController = connectLiveMediaSession(audio, {
  getDetails: () => {
    const station = activeStation();
    return mediaDetails(current[station], station, new URL('./logo.png', location.href).href);
  },
  onPlayError: () => { byId('playerStatus').textContent = 'Bitte Radio in der App starten'; }
});
function updateMediaSession() { mediaController.update(); }

window.addEventListener('power-radio:song', event => {
  const { station, song } = event.detail;
  if (!STATIONS[station]) return;
  const previous = lastMusic.get(station);
  const next = normalizeSong(song, station);
  // Only an actual metadata event, not a transient request failure, completes a song.
  const changed = Boolean(song) && (previous ? !next || playKey(previous) !== playKey(next) : Boolean(next));
  if (changed && previous) {
    const state = histories.get(station);
    state.songs = mergeHistory([previous, ...state.songs], null, station);
  }
  if (song) lastMusic.set(station, next);
  current[station] = song;
  updateCurrentFavorite(); updateMediaSession();
  if (station === historyStation && inLibrary() && !savedMode()) renderHistory();
  if (station === activeStation()) {
    renderHomeHistory();
    if (changed) void fetchHistory(station, true);
  }
});
window.addEventListener('power-radio:stationchange', () => {
  historyStation = activeStation();
  updateCurrentFavorite(); updateMediaSession();
  renderHomeHistory();
  if (inLibrary() && !savedMode()) renderHistory();
  void fetchHistory(historyStation, true);
});
byId('currentFavorite').addEventListener('click', () => toggleFavorite(normalizeSong(current[activeStation()], activeStation())));
byId('favoritesSearch').addEventListener('input', renderFavorites);
byId('historyReload').addEventListener('click', () => void fetchHistory(historyStation, true));
document.querySelectorAll('[data-history-station]').forEach(button => button.addEventListener('click', () => {
  const station = button.dataset.historyStation;
  if (station !== activeStation()) document.querySelector('[data-station="' + station + '"]')?.click();
  historyStation = activeStation();
  renderHistory(); void fetchHistory(historyStation);
}));

function showLibrary() {
  const visible = inLibrary();
  if (visible && !wasInLibrary) historyStation = activeStation();
  wasInLibrary = visible;
  const saved = savedMode();
  byId('historyPanel').hidden = saved;
  byId('favoritesPanel').hidden = !saved;
  for (const [id, active] of [['libraryHistoryTab', !saved], ['librarySavedTab', saved]]) {
    if (active) byId(id).setAttribute('aria-current', 'page'); else byId(id).removeAttribute('aria-current');
  }
  if (visible && !saved) { renderHistory(); void fetchHistory(historyStation); }
  if (visible && saved) renderFavorites();
}
window.addEventListener('hashchange', showLibrary);
window.addEventListener('storage', event => {
  if (event.key !== STORAGE_KEY && event.key !== null) return;
  favorites = new Map(restoreFavorites(event.key === null ? null : event.newValue).map(song => [song.key, song]));
  renderFavorites(); updateCurrentFavorite();
});
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) { updateMediaSession(); renderHomeHistory(); void fetchHistory(activeStation(), true); if (inLibrary() && !savedMode() && historyStation !== activeStation()) void fetchHistory(historyStation, true); }
});
setInterval(() => { if (!document.hidden) { void fetchHistory(activeStation(), true); if (inLibrary() && !savedMode() && historyStation !== activeStation()) void fetchHistory(historyStation, true); } }, HISTORY_POLL_MS);
renderFavorites(); updateCurrentFavorite(); renderHomeHistory(); showLibrary();
// Warm independent station histories for instant, correctly scoped switching.
for (const station of Object.keys(STATIONS)) void fetchHistory(station);
