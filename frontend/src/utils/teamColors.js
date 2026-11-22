const BRAND_COLORS = [
    { keys: ['mclaren'], color: '#ff8000' },
    { keys: ['mercedes'], color: '#27f4d2' },
    { keys: ['redbull', 'redbullracing'], color: '#3671c6' },
    { keys: ['ferrari'], color: '#e8002d' },
    { keys: ['williams'], color: '#64c4ff' },
    { keys: ['astonmartin'], color: '#229971' },
    { keys: ['alpine'], color: '#ff87bc' },
    { keys: ['haas'], color: '#b6babd' },
    { keys: ['racingbulls', 'rbf1', 'alphatauri', 'tororosso'], color: '#6692ff' },
    { keys: ['audi', 'sauber', 'kicksauber'], color: '#f50537' },
    { keys: ['cadillac'], color: '#d7b56d' },
];

function normalize(value) {
    return String(value || '').toLowerCase().replace(/[^a-z0-9]/g, '');
}

export function getTeamColor(team) {
    if (team && typeof team === 'object') {
        const explicit = team.teamColor || team.team_color || team.color || team.colour || team.brandColor || team.liveryColor;
        if (typeof explicit === 'string' && /^(#[0-9a-f]{3,8}|rgb\(|hsl\()/i.test(explicit.trim())) {
            return explicit.trim();
        }
    }

    const values = typeof team === 'string'
        ? [team]
        : [team?.id, team?.constructor_id, team?.constructorId, team?.name, team?.team];
    const haystack = values.map(normalize).filter(Boolean).join(' ');

    return BRAND_COLORS.find(({ keys }) => keys.some((key) => haystack.includes(key)))?.color || '#8995a5';
}

export function getTeamName(record) {
    if (typeof record === 'string') return record;
    return record?.team || record?.constructor || record?.constructor_name || record?.teamName || record?.name || 'Team unavailable';
}
