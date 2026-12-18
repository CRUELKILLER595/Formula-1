const COMMONS_API = 'https://commons.wikimedia.org/w/api.php';
const CACHE_PREFIX = 'trackside-commons-image-search-v1:';
const CACHE_TTL = 1000 * 60 * 60 * 24 * 14;
const memoryCache = new Map();

function readCache(key) {
    if (memoryCache.has(key)) return memoryCache.get(key);
    try {
        const raw = window.localStorage.getItem(`${CACHE_PREFIX}${key}`);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        if (!parsed || Date.now() - parsed.savedAt > CACHE_TTL || !Array.isArray(parsed.images)) {
            window.localStorage.removeItem(`${CACHE_PREFIX}${key}`);
            return null;
        }
        memoryCache.set(key, parsed.images);
        return parsed.images;
    } catch {
        return null;
    }
}

function writeCache(key, images) {
    memoryCache.set(key, images);
    try {
        window.localStorage.setItem(`${CACHE_PREFIX}${key}`, JSON.stringify({ savedAt: Date.now(), images }));
    } catch {
        // Search still works when storage is disabled or full.
    }
}

function plainText(value = '') {
    return String(value)
        .replace(/<[^>]*>/g, ' ')
        .replace(/&nbsp;/gi, ' ')
        .replace(/&amp;/gi, '&')
        .replace(/&quot;/gi, '"')
        .replace(/&#39;/gi, "'")
        .replace(/&lt;/gi, '<')
        .replace(/&gt;/gi, '>')
        .replace(/\s+/g, ' ')
        .trim();
}

function toImageRecord(page, query) {
    const imageInfo = page?.imageinfo?.[0];
    if (!imageInfo) return null;
    if (imageInfo.mime && !String(imageInfo.mime).startsWith('image/')) return null;

    const metadata = imageInfo.extmetadata || {};
    const title = String(page.title || '').replace(/^File:/, '');
    const license = plainText(metadata.LicenseShortName?.value || 'See source page');
    const author = plainText(
        metadata.Artist?.value || metadata.Credit?.value || imageInfo.user || 'Author not listed'
    );

    return {
        id: String(page.pageid || title),
        title,
        url: imageInfo.thumburl || imageInfo.url || '',
        sourceUrl: imageInfo.descriptionurl || `https://commons.wikimedia.org/wiki/${encodeURIComponent(page.title || '')}`,
        author,
        license,
        licenseUrl: metadata.LicenseUrl?.value || imageInfo.descriptionurl || '',
        query,
    };
}

export async function searchCommonsImages(query, limit = 2) {
    const cleanQuery = String(query || '').trim();
    if (!cleanQuery) return [];

    const key = `${cleanQuery.toLowerCase()}|${Math.max(1, Math.min(5, limit))}`;
    const cached = readCache(key);
    if (cached) return cached;

    const params = new URLSearchParams({
        action: 'query',
        generator: 'search',
        gsrsearch: cleanQuery,
        gsrnamespace: '6',
        gsrlimit: String(Math.max(1, Math.min(5, limit))),
        prop: 'imageinfo',
        iiprop: 'url|mime|extmetadata',
        iiurlwidth: '1280',
        format: 'json',
        formatversion: '2',
        origin: '*',
    });

    const response = await fetch(`${COMMONS_API}?${params.toString()}`, {
        headers: { Accept: 'application/json' },
    });
    if (!response.ok) throw new Error(`Wikimedia Commons search failed (${response.status}).`);

    const payload = await response.json();
    const pages = Array.isArray(payload?.query?.pages) ? payload.query.pages : [];
    const seen = new Set();
    const images = pages
        .map((page) => toImageRecord(page, cleanQuery))
        .filter((image) => image && image.url && image.sourceUrl && !seen.has(image.url) && seen.add(image.url));

    writeCache(key, images);
    return images;
}
