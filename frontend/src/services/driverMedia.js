const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5000'
).replace(/\/$/, '');

export async function getDriverMedia(scope, slug) {
    const safeScope = String(scope || '').toLowerCase();
    const safeSlug = String(slug || '').toLowerCase();
    if (!['current', 'legacy'].includes(safeScope) || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(safeSlug)) {
        return null;
    }

    const response = await fetch(
        `${API_BASE_URL}/api/driver-media/${encodeURIComponent(safeScope)}/${encodeURIComponent(safeSlug)}`
    );

    if (response.status === 404) return null;
    if (!response.ok) {
        throw new Error(`Could not load saved driver images (${response.status}).`);
    }

    const payload = await response.json();
    return payload && typeof payload === 'object' ? payload : null;
}
