import { useEffect, useMemo, useState } from 'react';
import { getDrivers } from '../services/api';
import DriverDirectoryCard from '../components/DriverDirectoryCard';
import DriverDirectoryHeader from '../components/DriverDirectoryHeader';
import {
    CURRENT_DRIVER_RECORDS,
    getCurrentDriverImageRecord,
    normalizeDriverName,
} from '../utils/driverArchive';
import './CurrentDrivers.css';
import './CurrentDriversImages.css';

const CURRENT_ORDER = new Map(
    CURRENT_DRIVER_RECORDS.map((record, index) => [normalizeDriverName(record.name), index])
);

function matchesSearch(driver, search) {
    if (!search) return true;
    const searchable = [driver?.name, driver?.team, driver?.notes, driver?.nationality]
        .filter(Boolean)
        .join(' ');
    return normalizeDriverName(searchable).includes(normalizeDriverName(search));
}

export default function CurrentDrivers() {
    const [search, setSearch] = useState('');
    const [drivers, setDrivers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let cancelled = false;
        getDrivers()
            .then((records) => {
                if (cancelled) return;
                const rows = Array.isArray(records) ? records : [];
                setDrivers([...rows].sort((a, b) => {
                    const aImageRecord = getCurrentDriverImageRecord(a?.name);
                    const bImageRecord = getCurrentDriverImageRecord(b?.name);
                    const aOrder = (aImageRecord && CURRENT_ORDER.get(normalizeDriverName(aImageRecord.name)))
                        ?? Number.MAX_SAFE_INTEGER;
                    const bOrder = (bImageRecord && CURRENT_ORDER.get(normalizeDriverName(bImageRecord.name)))
                        ?? Number.MAX_SAFE_INTEGER;
                    return aOrder - bOrder || String(a?.name || '').localeCompare(String(b?.name || ''));
                }));
            })
            .catch((requestError) => {
                if (!cancelled) setError(requestError?.message || 'Unable to load current drivers.');
            })
            .finally(() => { if (!cancelled) setLoading(false); });

        return () => { cancelled = true; };
    }, []);

    const filteredDrivers = useMemo(
        () => drivers.filter((driver) => matchesSearch(driver, search)),
        [drivers, search]
    );
    const count = loading ? '…' : filteredDrivers.length.toString().padStart(2, '0');

    return (
        <main className="drivers-directory-page current-drivers-page">
            <DriverDirectoryHeader
                activeScope="current"
                title="Current drivers"
                eyebrow="TRACKSIDE / THE 2026 GRID"
                intro="Meet the drivers competing in the current Formula One season. Their portraits and statistics come from TrackSide's existing driver database."
                search={search}
                onSearch={setSearch}
            />

            <section className="drivers-directory-section drivers-directory-panel">
                <div className="drivers-section-heading">
                    <div>
                        <p className="eyebrow">THE 2026 GRID</p>
                        <h2>Current drivers</h2>
                    </div>
                    <span className="drivers-section-count">{count} <small>DRIVERS</small></span>
                </div>

                {loading ? (
                    <p className="drivers-directory-state">Loading the current driver lineup…</p>
                ) : error ? (
                    <p className="drivers-directory-error" role="alert">{error}</p>
                ) : filteredDrivers.length ? (
                    <div className="drivers-directory-grid">
                        {filteredDrivers.map((driver) => (
                            <DriverDirectoryCard
                                key={driver.id || driver.code || driver.name}
                                driver={driver}
                                legacy={false}
                            />
                        ))}
                    </div>
                ) : (
                    <p className="drivers-directory-state">No current drivers match that search.</p>
                )}
            </section>
        </main>
    );
}
