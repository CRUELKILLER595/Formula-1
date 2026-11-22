const configuredApiBase = import.meta.env.VITE_API_BASE_URL;
const API_BASE_URL = (
    configuredApiBase !== undefined
        ? configuredApiBase
        : (import.meta.env.DEV ? "http://127.0.0.1:5000" : "")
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
        withId(item, ["code", "driver_id", "driverId"])
    );
};

export const getDriver = async (id) => {
    const data = await request(`/api/drivers/${encodeURIComponent(id)}`);
    return unwrapItem(data, ["driver"], id, ["code", "driver_id", "driverId"]);
};

// TEAMS
export const getTeams = async () => {
    const data = await request("/api/teams");
    return unwrapList(data, ["teams"]).map((item) =>
        withId(item, ["constructor_id", "constructorId", "team_id", "teamId"])
    );
};

export const getTeam = async (id) => {
    const data = await request(`/api/teams/${encodeURIComponent(id)}`);
    return unwrapItem(data, ["team"], id, ["constructor_id", "constructorId", "team_id", "teamId"]);
};

// CIRCUITS
export const getCircuits = async () => {
    const data = await request("/api/circuits");
    return unwrapList(data, ["circuits"]).map((item) =>
        withId(item, ["circuit_id", "circuitId"])
    );
};

export const getCircuit = async (id) => {
    const data = await request(`/api/circuits/${encodeURIComponent(id)}`);
    return unwrapItem(data, ["circuit"], id, ["circuit_id", "circuitId"]);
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
