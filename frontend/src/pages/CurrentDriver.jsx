import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import Elochart from '../components/Elochart';
import DriverStoredGallery from '../components/DriverStoredGallery';
import { getDriver, resolveAssetUrl } from '../services/api';
import { getDriverMedia } from '../services/driverMedia';
import { getCurrentDriverImageRecord, slugifyDriverName } from '../utils/driverArchive';
import { getTeamColor } from '../utils/teamColors';
import './CurrentDriver.css';
import './CurrentDriverMedia.css';

function displayValue(value) {
    if (typeof value === 'number') {
        return Number.isInteger(value)
            ? value.toLocaleString('en-US')
            : value.toLocaleString('en-US', { maximumFractionDigits: 2 });
    }
    return value;
}

function hasValue(value) {
    return value !== null && value !== undefined && value !== '';
}

function hasNumericHistory(history) {
    if (!history || typeof history !== 'object' || Array.isArray(history)) return false;
    return Object.values(history).some((value) => Number.isFinite(Number(value)));
}

function CurrentPortrait({ name, image, credit, onError }) {
    return (
        <div className="current-driver-photo-column">
            <div className="current-driver-photo-frame">
                {image ? (
                    <img src={image} alt={`${name} Formula One driver portrait`} onError={onError} />
                ) : (
                    <span className="current-driver-photo-placeholder" aria-hidden="true">
                        {(name || 'F1').split(/\s+/).map((part) => part[0]).slice(0, 2).join('')}
                    </span>
                )}
            </div>
            {credit && (
                <p className="current-driver-photo-credit">
                    Photo by {credit.attribution || credit.author || 'TrackSide media'}
                    {credit.sourceUrl && <> · <a href={credit.sourceUrl} target="_blank" rel="noreferrer">Source</a></>}
                    {credit.licenseUrl && <> · <a href={credit.licenseUrl} target="_blank" rel="noreferrer">{credit.license || 'Licence'}</a></>}
                </p>
            )}
        </div>
    );
}

export default function CurrentDriver() {
    const { id } = useParams();
    const [driver, setDriver] = useState(null);
    const [driverMedia, setDriverMedia] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [imageUrlFailed, setImageUrlFailed] = useState(false);
    const [mediaPortraitFailed, setMediaPortraitFailed] = useState(false);

    useEffect(() => {
        let cancelled = false;
        setLoading(true);
        setError('');
        setDriver(null);
        setDriverMedia(null);
        setImageUrlFailed(false);
        setMediaPortraitFailed(false);

        getDriver(id)
            .then((record) => {
                if (!record) throw new Error('Driver record was not found.');
                if (!cancelled) setDriver(record);
            })
            .catch((requestError) => {
                if (!cancelled) setError(requestError?.message || 'Unable to load this driver.');
            })
            .finally(() => { if (!cancelled) setLoading(false); });

        return () => { cancelled = true; };
    }, [id]);

    const imageRecord = useMemo(
        () => driver ? getCurrentDriverImageRecord(driver.name) : null,
        [driver]
    );
    const mediaSlug = slugifyDriverName(imageRecord?.name || driver?.name || '');

    useEffect(() => {
        let cancelled = false;
        setDriverMedia(null);
        if (!mediaSlug) return undefined;

        getDriverMedia('current', mediaSlug)
            .then((record) => { if (!cancelled) setDriverMedia(record); })
            .catch(() => { if (!cancelled) setDriverMedia(null); });

        return () => { cancelled = true; };
    }, [mediaSlug]);

    const firestoreImageUrl = resolveAssetUrl(driver?.imageurl || '');
    const storedPortraitUrl = driverMedia?.profileImage?.url || '';
    // Firestore drivers.imageurl is always the primary image. The driver_media
    // portrait is a recovery fallback only when imageurl is missing or fails.
    const primaryImageIsUsable = Boolean(firestoreImageUrl && !imageUrlFailed);
    const fallbackImageIsUsable = Boolean(!primaryImageIsUsable && storedPortraitUrl && !mediaPortraitFailed);
    const heroImage = primaryImageIsUsable
        ? firestoreImageUrl
        : (fallbackImageIsUsable ? storedPortraitUrl : '');
    const heroCredit = fallbackImageIsUsable ? driverMedia?.profileImage : null;

    const currentStats = useMemo(() => {
        if (!driver) return [];
        return [
            ['Grand Prix entered', driver.grand_prix_entered],
            ['Career points', driver.career_points ?? driver.points],
            ['World championships', driver.championships],
            ['Race wins', driver.wins],
            ['Podiums', driver.podiums],
            ['Pole positions', driver.pole_positions ?? driver.poles],
            ['Fastest laps', driver.fastest_laps],
            ['TrackSide ELO', driver.elo],
        ].filter(([, value]) => hasValue(value));
    }, [driver]);

    const history = driver?.elo_history || driver?.eloHistory || {};
    const hasEloHistory = hasNumericHistory(history);
    const galleryImages = Array.isArray(driverMedia?.galleryImages) ? driverMedia.galleryImages : [];
    const accent = getTeamColor(driver?.team);

    if (loading) {
        return <main className="current-driver-state"><p>Loading current driver profile…</p></main>;
    }
    if (error || !driver) {
        return (
            <main className="current-driver-state">
                <p role="alert">{error || 'Driver information is unavailable.'}</p>
                <Link to="/drivers/current">← Back to current drivers</Link>
            </main>
        );
    }

    const handleImageError = () => {
        if (primaryImageIsUsable) setImageUrlFailed(true);
        else setMediaPortraitFailed(true);
    };

    return (
        <main className="current-driver-profile-page" style={{ '--profile-accent': accent }}>
            <Link className="current-driver-back" to="/drivers/current">← All current drivers</Link>

            <section className="current-driver-profile-hero">
                <CurrentPortrait
                    name={driver.name}
                    image={heroImage}
                    credit={heroCredit}
                    onError={handleImageError}
                />

                <div className="current-driver-profile-info">
                    <p className="current-driver-eyebrow">DRIVER PROFILE</p>
                    <h1>{driver.name}</h1>
                    <p className="current-driver-team-line"><span />{driver.team || 'Team not listed'}</p>
                    <p className="current-driver-summary">
                        {driver.summary || 'No biography is available for this driver.'}
                    </p>

                    <div className="current-driver-stat-grid" aria-label="Driver statistics">
                        {currentStats.map(([label, value]) => (
                            <article key={label}>
                                <span>{label}</span>
                                <strong>{displayValue(value)}</strong>
                            </article>
                        ))}
                    </div>

                    <dl className="current-driver-facts">
                        {driver.nationality && <div><dt>Nationality</dt><dd>{driver.nationality}</dd></div>}
                        {driver.date_of_birth && <div><dt>Date of birth</dt><dd>{driver.date_of_birth}</dd></div>}
                        {hasValue(driver.number) && <div><dt>Race number</dt><dd>{driver.number}</dd></div>}
                    </dl>
                </div>
            </section>

            {hasEloHistory && (
                <section className="current-driver-elo-section">
                    <div className="current-driver-section-heading">
                        <p>TRACKSIDE PERFORMANCE</p>
                        <h2>ELO history</h2>
                    </div>
                    <Elochart history={history} />
                </section>
            )}

            <section className="current-driver-media-section">
                {galleryImages.length > 0 ? (
                    <DriverStoredGallery driverName={driver.name} images={galleryImages} />
                ) : (
                    <div className="current-driver-gallery-empty">
                        <p className="current-driver-eyebrow">IN THE FRAME</p>
                        <h2>{driver.name} · Photo gallery</h2>
                        <p>No additional media has been added to this driver's gallery yet.</p>
                    </div>
                )}
            </section>
        </main>
    );
}
