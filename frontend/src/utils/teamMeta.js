const TEAM_NATIONALITIES = {
    alpine: "French",
    "aston martin": "British",
    audi: "German",
    cadillac: "American",
    ferrari: "Italian",
    "haas f1 team": "American",
    haas: "American",
    mclaren: "British",
    mercedes: "German",
    "red bull racing": "Austrian",
    "racing bulls": "Italian",
    williams: "British",
};

const normalizeName = (value) => String(value || "").trim().toLowerCase().replace(/\s+/g, " ");
const INVALID_NATIONALITIES = new Set(["", "constructor", "formula one constructor", "unknown", "n/a", "not available", "not verified"]);

export function getTeamNationality(team) {
    const stored = String(team?.nationality || "").trim();
    if (stored && !INVALID_NATIONALITIES.has(stored.toLowerCase())) return stored;
    const name = normalizeName(team?.name || team?.Name || team?.id);
    return TEAM_NATIONALITIES[name] || "Nationality not verified";
}
