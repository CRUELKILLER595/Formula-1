import legacyDriverRefs from '../data/legacyDriverRefs.json';

const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000'
).replace(/\/$/, '');
const CACHE_PREFIX = 'trackside-legacy-career-v1:';
const CACHE_TTL = 1000 * 60 * 60 * 24 * 30;
const memoryCache = new Map();

function readPersistentCache(driverRef) {
    if (memoryCache.has(driverRef)) return memoryCache.get(driverRef);
    try {
        const raw = window.localStorage.getItem(`${CACHE_PREFIX}${driverRef}`);
        if (!raw) return null;
        const entry = JSON.parse(raw);
        if (!entry?.savedAt || Date.now() - entry.savedAt > CACHE_TTL || !entry.stats) {
            window.localStorage.removeItem(`${CACHE_PREFIX}${driverRef}`);
            return null;
        }
        memoryCache.set(driverRef, entry.stats);
        return entry.stats;
    } catch {
        return null;
    }
}

function savePersistentCache(driverRef, stats) {
    memoryCache.set(driverRef, stats);
    try {
        window.localStorage.setItem(
            `${CACHE_PREFIX}${driverRef}`,
            JSON.stringify({ savedAt: Date.now(), stats })
        );
    } catch {
        // The fetched statistics remain available in memory for this page session.
    }
}

export async function getLegacyDriverCareerStats(driverName) {
    const driverRef = legacyDriverRefs[driverName];
    if (!driverRef) throw new Error(`No historical data reference is configured for ${driverName}.`);

    const cached = readPersistentCache(driverRef);
    if (cached) return cached;

    const response = await fetch(
        `${API_BASE_URL}/api/legacy-drivers/${encodeURIComponent(driverRef)}/career-stats`,
        { headers: { Accept: 'application/json' } }
    );
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
        throw new Error(payload?.error || `Historical career data request failed (${response.status}).`);
    }

    savePersistentCache(driverRef, payload);
    return payload;
}
