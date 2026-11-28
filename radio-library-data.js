export const STATIONS = Object.freeze({
  powerradio: 'POWER RADIO',
  'powerradio-pop': 'POWER RADIO POP'
});
export const STORAGE_KEY = 'power-radio:saved-songs:v1';

export function text(value, max = 400) {
  return typeof value === 'string' ? value.replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max) : '';
}

export function songKey(artist, title) {
  const fold = value => text(value).normalize('NFKC').toLocaleLowerCase('de-DE');
  return JSON.stringify([fold(artist), fold(title)]);
}

function dateValue(value) {
  const ms = typeof value === 'number' ? value : Date.parse(value);
  return Number.isFinite(ms) && ms > 0 ? new Date(ms).toISOString() : null;
}

export function normalizeSong(raw, station) {
  if (!raw || typeof raw !== 'object' || !STATIONS[station]) return null;
  const type = text(raw.type).toLowerCase();
  if (type && type !== 'song') return null;
  const title = text(raw.title || raw.name);
  const artist = text(typeof raw.artist === 'string' ? raw.artist : raw.artist?.name);
  if (!title || (!artist && type !== 'song')) return null;
  // Station-produced clips can be uploaded as type "song" in radioadmin.
  const broadcastArtist = artist.normalize('NFKC').toLocaleLowerCase('de-DE').replace(/[\s-]+/g, '');
  if (['powerradio', 'powerradiopop', 'laut.fm', 'wdr2'].includes(broadcastArtist)) return null;
  return { key: songKey(artist, title), title, artist, station,
    startedAt: dateValue(raw.started_at || raw.startedAt), savedAt: dateValue(raw.savedAt) };
}

export function playKey(song) {
  return JSON.stringify([song.station, song.startedAt, song.key]);
}

export function mergeHistory(items, current, station) {
  const seen = new Set();
  const result = [];
  for (const raw of [current, ...(Array.isArray(items) ? items.slice(0, 200) : [])]) {
    const song = normalizeSong(raw, station);
    if (!song || seen.has(playKey(song))) continue;
    seen.add(playKey(song));
    result.push(song);
  }
  result.sort((a, b) => (Date.parse(b.startedAt) || 0) - (Date.parse(a.startedAt) || 0));
  return result.slice(0, 25);
}

export function restoreFavorites(json) {
  if (!json) return [];
  let data;
  try { data = JSON.parse(json); } catch { return []; }
  if (!data || data.version !== 1 || !Array.isArray(data.items)) return [];
  const seen = new Set();
  const result = [];
  for (const raw of data.items.slice(0, 500)) {
    const song = normalizeSong(raw, raw?.station);
    if (!song || seen.has(song.key)) continue;
    seen.add(song.key);
    result.push(song);
  }
  return result.sort((a, b) => (Date.parse(b.savedAt) || 0) - (Date.parse(a.savedAt) || 0));
}

export function serializeFavorites(items) {
  return JSON.stringify({ version: 1, items: Array.from(items).slice(0, 500) });
}

export function filterFavorites(items, query) {
  const term = text(query).normalize('NFKC').toLocaleLowerCase('de-DE');
  return items.filter(song => (song.artist + ' ' + song.title).normalize('NFKC').toLocaleLowerCase('de-DE').includes(term));
}

export function mediaDetails(raw, station, artwork) {
  const name = STATIONS[station] || STATIONS.powerradio;
  const title = text(raw?.title || raw?.name) || 'Livestream';
  const artist = text(typeof raw?.artist === 'string' ? raw.artist : raw?.artist?.name) || name;
  return { title, artist, album: name + ' · Live', artwork: [{ src: artwork, type: 'image/png' }] };
}
