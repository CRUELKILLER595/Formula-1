import imageManifest from '../data/driverImageQueries.json';

export const CURRENT_DRIVER_RECORDS = imageManifest.current_24_drivers || [];
export const LEGACY_DRIVER_RECORDS = imageManifest.legacy_24_drivers || [];

export function normalizeDriverName(value = '') {
    return String(value)
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, ' ')
        .trim();
}

export function slugifyDriverName(value = '') {
    return normalizeDriverName(value).replace(/\s+/g, '-');
}

export function legacyDriverRouteId(record) {
    return `legacy-${slugifyDriverName(record.name)}`;
}

const currentByName = new Map(
    CURRENT_DRIVER_RECORDS.map((record) => [normalizeDriverName(record.name), record])
);

export function getCurrentDriverImageRecord(name) {
    const normalized = normalizeDriverName(name);
    const exact = currentByName.get(normalized);
    if (exact) return exact;
    // Some data sources include a middle name or suffix (for example, Andrea Kimi Antonelli).
    return CURRENT_DRIVER_RECORDS.find((record) => {
        const candidate = normalizeDriverName(record.name);
        return normalized.endsWith(` ${candidate}`)
            || candidate.endsWith(` ${normalized}`)
            || normalized.startsWith(`${candidate} `)
            || candidate.startsWith(`${normalized} `);
    }) || null;
}

export function getLegacyDriverByRouteId(routeId) {
    if (!String(routeId || '').startsWith('legacy-')) return null;
    const slug = String(routeId).slice('legacy-'.length);
    return LEGACY_DRIVER_RECORDS.find((record) => slugifyDriverName(record.name) === slug) || null;
}

export function getLegacyChampionshipCount(notes = '') {
    const text = String(notes);
    const multi = text.match(/(\d+)\s*x\s*world\s+champion/i);
    if (multi) return Number(multi[1]);
    return /\bworld champion\b/i.test(text) ? 1 : 0;
}
