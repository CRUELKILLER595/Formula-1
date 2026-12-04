const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000"
).replace(/\/$/, "");

async function request(path, options = {}) {
    const response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        headers: {
            ...(options.body ? { "Content-Type": "application/json" } : {}),
            ...(options.headers || {}),
        },
    });

    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
        ? await response.json()
        : await response.text();

    if (!response.ok) {
        const message = typeof data === "object" && data !== null
            ? (data.error || data.message || `Request failed (${response.status})`)
            : (data || `Request failed (${response.status})`);
        throw new Error(message);
    }

    return data;
}

function firstDefined(object, keys) {
    for (const key of keys) {
        const value = object?.[key];
        if (value !== undefined && value !== null && String(value).trim() !== "") {
            return value;
        }
    }
    return undefined;
}


function numericCount(value) {
    if (typeof value === "number" && Number.isFinite(value)) return value;
    if (typeof value === "string" && /^\s*\d+\s*$/.test(value)) return Number(value.trim());
    return undefined;
}

// Firestore currently contains a few legacy camelCase/snake_case variants.
// Normalize aliases at the API boundary so every page reads one canonical shape.
function normalizeDriver(record) {
    if (!record || typeof record !== "object") return record;
    const normalized = { ...record };
    const grandPrixEntered = firstDefined(record, ["grand_prix_entered", "grandPrixEntered"]);
    const careerPoints = firstDefined(record, ["career_points", "points"]);
    const polePositions = firstDefined(record, ["pole_positions", "poles"]);
    const fastestLaps = firstDefined(record, ["fastest_laps", "fastestLapsCount", "fastestLapCount"]);
    // `fastestLaps` in the ALB record is a lap-time string (e.g. 1:12.400),
    // not a career count. Only accept a numeric value from that legacy key.
    const fastestLapsCount = fastestLaps !== undefined
        ? numericCount(fastestLaps)
        : numericCount(record.fastestLaps);

    if (grandPrixEntered !== undefined) normalized.grand_prix_entered = grandPrixEntered;
    if (careerPoints !== undefined) {
        normalized.career_points = careerPoints;
        if (normalized.points === undefined) normalized.points = careerPoints;
    }
    if (polePositions !== undefined) normalized.pole_positions = polePositions;
    if (fastestLapsCount !== undefined) normalized.fastest_laps = fastestLapsCount;
    if (normalized.imageurl === undefined && record.imageUrl !== undefined) normalized.imageurl = record.imageUrl;
    return normalized;
}

function normalizeTeam(record) {
    if (!record || typeof record !== "object") return record;
    const normalized = { ...record };
    if (normalized.constructor_id === undefined) normalized.constructor_id = firstDefined(record, ["constructorId", "team_id", "teamId"]);
    if (normalized.imageUrl === undefined) normalized.imageUrl = firstDefined(record, ["imageurl", "logoUrl"]);
    return normalized;
}

function normalizeCircuit(record) {
    if (!record || typeof record !== "object") return record;
    const normalized = { ...record };
    const aliases = {
        circuit_id: ["circuitId"], imageUrl: ["imageurl"], firstGrandPrix: ["first_grand_prix"],
        raceDistance: ["race_distance"], lapRecord: ["lap_record"],
        currentChampion: ["current_champion"], mostWinsDriver: ["most_wins_driver"]
    };
    for (const [canonical, alternatives] of Object.entries(aliases)) {
        if (normalized[canonical] === undefined) {
            const value = firstDefined(record, alternatives);
            if (value !== undefined) normalized[canonical] = value;
        }
    }
    return normalized;
}

function unwrapList(payload, collectionKeys) {
    if (Array.isArray(payload)) return payload;

    const containers = [
        payload,
        payload?.data,
        payload?.result,
    ];

    for (const container of containers) {
        if (!container || typeof container !== "object") continue;

        for (const key of collectionKeys) {
            if (Array.isArray(container[key])) return container[key];
        }

        if (Array.isArray(container.items)) return container.items;
    }

    return [];
}

function withId(item, idKeys) {
    if (!item || typeof item !== "object") return item;

    const id = firstDefined(item, ["id", ...idKeys]);
    return id === undefined ? item : { ...item, id: String(id) };
}

function unwrapItem(payload, itemKeys, fallbackId, idKeys) {
    let item = payload;

    if (payload && typeof payload === "object") {
        for (const container of [payload, payload.data, payload.result]) {
            if (!container || typeof container !== "object") continue;
            const candidate = itemKeys
                .map((key) => container[key])
                .find((value) => value && typeof value === "object" && !Array.isArray(value));
            if (candidate) {
                item = candidate;
                break;
            }
        }

        if (item === payload && payload.data && typeof payload.data === "object" && !Array.isArray(payload.data)) {
            item = payload.data;
        }
    }

    if (!item || typeof item !== "object" || Array.isArray(item)) return null;

    const id = firstDefined(item, ["id", ...idKeys]) ?? fallbackId;
    return id === undefined ? item : { ...item, id: String(id) };
}

export function resolveAssetUrl(path) {
    if (typeof path !== "string" || !path.trim()) return "";

    let cleaned = path.trim().replace(/^["']|["']$/g, "");
    if (/^https?:\/\//i.test(cleaned)) return cleaned;

    if (!cleaned.startsWith("/")) cleaned = `/${cleaned}`;
    return `${API_BASE_URL}${cleaned}`;
}

// DRIVERS
export const getDrivers = async () => {
    const data = await request("/api/drivers");
    return unwrapList(data, ["drivers"]).map((item) =>
        normalizeDriver(withId(item, ["code", "driver_id", "driverId"]))
    );
};

export const getDriver = async (id) => {
    const data = await request(`/api/drivers/${encodeURIComponent(id)}`);
    return normalizeDriver(unwrapItem(data, ["driver"], id, ["code", "driver_id", "driverId"]));
};

// TEAMS
export const getTeams = async () => {
    const data = await request("/api/teams");
    return unwrapList(data, ["teams"]).map((item) =>
        normalizeTeam(withId(item, ["constructor_id", "constructorId", "team_id", "teamId"]))
    );
};

export const getTeam = async (id) => {
    const data = await request(`/api/teams/${encodeURIComponent(id)}`);
    return normalizeTeam(unwrapItem(data, ["team"], id, ["constructor_id", "constructorId", "team_id", "teamId"]));
};

// CIRCUITS
export const getCircuits = async () => {
    const data = await request("/api/circuits");
    return unwrapList(data, ["circuits"]).map((item) =>
        normalizeCircuit(withId(item, ["circuit_id", "circuitId"]))
    );
};

export const getCircuit = async (id) => {
    const data = await request(`/api/circuits/${encodeURIComponent(id)}`);
    return normalizeCircuit(unwrapItem(data, ["circuit"], id, ["circuit_id", "circuitId"]));
};

// SCHEDULE
export const getSchedule = (year) => request(`/api/schedule/${year}`);

// STANDINGS
export const GetDriverStandings = (year) =>
    request(`/api/standings/drivers/${year}`);

export const GetTeamStandings = (year) =>
    request(`/api/standings/constructors/${year}`);

// NEWS
export const getNews = () => request("/api/news");

export const getArticle = (id) =>
    request(`/api/news/${encodeURIComponent(id)}`);

// COMPARISON
export const compareDrivers = (driver1, driver2) =>
    request(`/api/compare/drivers/${encodeURIComponent(driver1)}/${encodeURIComponent(driver2)}`);

export const compareTeams = (team1, team2) =>
    request(`/api/compare/teams/${encodeURIComponent(team1)}/${encodeURIComponent(team2)}`);
