import { useMemo, useState } from 'react';
import DriverDirectoryCard from '../components/DriverDirectoryCard';
import DriverDirectoryHeader from '../components/DriverDirectoryHeader';
import { LEGACY_DRIVER_RECORDS, normalizeDriverName } from '../utils/driverArchive';
import './LegacyDrivers.css';

function matchesSearch(driver, search) {
    if (!search) return true;
    const searchable = [driver?.name, driver?.team, driver?.notes, driver?.nationality]
        .filter(Boolean)
        .join(' ');
    return normalizeDriverName(searchable).includes(normalizeDriverName(search));
}

export default function LegacyDrivers() {
    const [search, setSearch] = useState('');
    const filteredDrivers = useMemo(
        () => LEGACY_DRIVER_RECORDS.filter((driver) => matchesSearch(driver, search)),
        [search]
    );
    const count = filteredDrivers.length.toString().padStart(2, '0');

    return (
        <main className="drivers-directory-page legacy-drivers-page">
            <DriverDirectoryHeader
                activeScope="legacy"
                title="Legacy drivers"
                eyebrow="TRACKSIDE / THE HALL OF FAME"
                intro="Revisit the champions, race winners and defining personalities who helped build Formula One history."
                search={search}
                onSearch={setSearch}
            />

            <section className="drivers-directory-section drivers-directory-panel legacy-directory-section">
                <div className="drivers-section-heading">
                    <div>
                        <p className="eyebrow">THE HALL OF FAME</p>
                        <h2>Formula One legends</h2>
                        <p>Historical profiles, career records and curated archive galleries.</p>
                    </div>
                    <span className="drivers-section-count">{count} <small>LEGENDS</small></span>
                </div>

                {filteredDrivers.length ? (
                    <div className="drivers-directory-grid">
                        {filteredDrivers.map((driver) => (
                            <DriverDirectoryCard
                                key={driver.name}
                                driver={driver}
                                legacy
                                mediaName={driver.name}
                                imageQuery={driver.search_queries?.profile_picture || ''}
                            />
                        ))}
                    </div>
                ) : (
                    <p className="drivers-directory-state">No legacy drivers match that search.</p>
                )}
            </section>
        </main>
    );
}
