import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import './Driver.css';
import Elochart from '../components/Elochart';
import DriverQueryGallery from '../components/DriverQueryGallery';
import DriverStoredGallery from '../components/DriverStoredGallery';
import { getDriver, resolveAssetUrl } from '../services/api';
import { searchCommonsImages } from '../services/commonsImages';
import { getLegacyDriverCareerStats } from '../services/legacyDriverStats';
import { getTeamColor } from '../utils/teamColors';
import { getDriverMedia } from '../services/driverMedia';
import yukiPortrait from '../assets/drivers/Yuki_Tsunoda_Fullbody.png';
import {
    getCurrentDriverImageRecord,
    getLegacyChampionshipCount,
    getLegacyDriverByRouteId,
    slugifyDriverName,
} from '../utils/driverArchive';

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

function ProfilePhoto({
    name,
    image,
    imageFailed = false,
    onError,
    isLegacy = false,
    visibleCredit,
    imageLoading = false,
    className = '',
}) {
    return (
        <div className={className}>
            <div className="driver-profile-image">
                {image ? (
                    <img src={image} alt={`${name || 'Formula One driver'} portrait`} onError={onError} />
                ) : (
                    <span>{(name || 'F1').split(/\s+/).map((part) => part[0]).slice(0, 2).join('')}</span>
                )}
                {isLegacy && <span className="driver-archive-stamp">LEGACY ARCHIVE</span>}
            </div>
            {visibleCredit && (
                <p className="driver-profile-image-credit">
                    Photo by {visibleCredit.attribution || visibleCredit.author || 'TrackSide media'}
                    {visibleCredit.sourceUrl && <> · <a href={visibleCredit.sourceUrl} target="_blank" rel="noreferrer">Source</a></>}
                    {visibleCredit.licenseUrl && <> · <a href={visibleCredit.licenseUrl} target="_blank" rel="noreferrer">{visibleCredit.license}</a></>}
                    {!visibleCredit.licenseUrl && visibleCredit.license && <> · {visibleCredit.license}</>}
                </p>
            )}
            {!image && imageLoading && (
                <p className="driver-profile-image-credit">Searching Commons for a portrait…</p>
            )}
            {imageFailed && !image && (
                <p className="driver-profile-image-credit">Portrait unavailable.</p>
            )}
        </div>
    );
}

function DriverGallery({ name, media, queries, excludeUrls = [] }) {
    if (Array.isArray(media?.galleryImages) && media.galleryImages.length > 0) {
        return <DriverStoredGallery driverName={name || 'Driver'} images={media.galleryImages} />;
    }
    if (Array.isArray(queries) && queries.length > 0) {
        return (
            <DriverQueryGallery
                driverName={name || 'Driver'}
                queries={queries}
                excludeUrls={excludeUrls}
            />
        );
    }
    return null;
}

function CurrentDriverProfile({
    driver,
    name,
    accent,
    heroImage,
    heroImageFailed,
    visibleProfileCredit,
    profileImageLoading,
    onHeroImageError,
    currentStats,
    history,
    hasEloHistory,
    driverMedia,
    galleryQueries,
    profileImage,
    storedProfileImage,
}) {
    return (
        <main className="current-driver-profile-page" style={{ '--profile-accent': accent }}>
            <Link className="driver-profile-back" to="/drivers/current">← Current drivers</Link>

            {/* Restored current-driver layout: portrait and details side by side. */}
            <section className="current-driver-profile-hero">
                <ProfilePhoto
                    className="current-driver-photo-wrap"
                    name={name}
                    image={heroImage}
                    visibleCredit={visibleProfileCredit}
                    imageLoading={profileImageLoading}
                    imageFailed={heroImageFailed}
                    onError={onHeroImageError}
                />

                <div className="driver-profile-info current-driver-profile-info">
                    <p className="eyebrow">DRIVER PROFILE</p>
                    <h1>{name || 'Driver profile'}</h1>
                    <p className="driver-team-line"><span />{driver.team || 'Team not listed'}</p>
                    <p className="driver-profile-summary">
                        {driver.summary || 'No biography is available for this driver.'}
                    </p>

                    <div className="driver-profile-stat-grid" aria-label="Driver statistics">
                        {currentStats.map(([label, value]) => (
                            <article key={label}>
                                <span>{label}</span>
                                <strong>{displayValue(value)}</strong>
                            </article>
                        ))}
                    </div>

                    <dl className="driver-facts">
                        {driver.nationality && (
                            <div><dt>Nationality</dt><dd>{driver.nationality}</dd></div>
                        )}
                        {driver.date_of_birth && (
                            <div><dt>Date of birth</dt><dd>{driver.date_of_birth}</dd></div>
                        )}
                        {hasValue(driver.number) && (
                            <div><dt>Race number</dt><dd>{driver.number}</dd></div>
                        )}
                    </dl>
                </div>
            </section>

            {hasEloHistory && (
                <section className="graph-section current-driver-elo-section">
                    <div className="profile-section-heading">
                        <p className="eyebrow">TRACKSIDE PERFORMANCE</p>
                        <h2>ELO history</h2>
                    </div>
                    <Elochart history={history} />
                </section>
            )}

            {/* Current-driver gallery intentionally sits below the ELO chart. */}
            <DriverGallery
                name={name}
                media={driverMedia}
                queries={galleryQueries}
                excludeUrls={[profileImage?.url, storedProfileImage?.url]}
            />
        </main>
    );
}

function LegacyDriverProfile({
    name,
    accent,
    heroImage,
    heroImageFailed,
    visibleProfileCredit,
    profileImageLoading,
    onHeroImageError,
    legacySummary,
    legacyStats,
    legacyCareerLoading,
    legacyCareerError,
    legacyCareer,
    careerTeams,
    driverMedia,
    galleryQueries,
    profileImage,
    storedProfileImage,
}) {
    return (
        <main className="driver-profile-page legacy-driver-profile" style={{ '--profile-accent': accent }}>
            <Link className="driver-profile-back" to="/drivers/legacy">← Legacy drivers</Link>

            {/* Keep the newer archive-style profile layout for historical drivers. */}
            <section className="driver-profile-hero">
                <ProfilePhoto
                    className="driver-profile-image-wrap"
                    name={name}
                    image={heroImage}
                    visibleCredit={visibleProfileCredit}
                    imageLoading={profileImageLoading}
                    imageFailed={heroImageFailed}
                    onError={onHeroImageError}
                    isLegacy
                />

                <div className="driver-profile-info">
                    <p className="eyebrow">TRACKSIDE / FORMULA ONE LEGACY</p>
                    <h1>{name || 'Driver profile'}</h1>
                    <p className="driver-team-line"><span />Formula One · Legacy driver</p>
                    <p className="driver-profile-summary">{legacySummary}</p>

                    <div className="driver-profile-stat-grid" aria-label="Historical career statistics">
                        {legacyStats.map(([label, value]) => (
                            <article key={label}>
                                <span>{label}</span>
                                <strong>{displayValue(value)}</strong>
                            </article>
                        ))}
                    </div>

                    {legacyCareerLoading && (
                        <p className="driver-career-status" role="status">
                            Loading historical race and qualifying records…
                        </p>
                    )}
                    {legacyCareerError && (
                        <p className="driver-career-status is-error" role="status">
                            Career data is temporarily unavailable. The archive profile and image gallery are still available.
                        </p>
                    )}

                    <dl className="driver-facts">
                        {legacyCareer?.nationality && (
                            <div><dt>Nationality</dt><dd>{legacyCareer.nationality}</dd></div>
                        )}
                        {legacyCareer?.date_of_birth && (
                            <div><dt>Date of birth</dt><dd>{legacyCareer.date_of_birth}</dd></div>
                        )}
                        {careerTeams.length > 0 && (
                            <div><dt>Career teams</dt><dd>{careerTeams.join(' · ')}</dd></div>
                        )}
                        {legacyCareer?.first_season && (
                            <div>
                                <dt>F1 seasons</dt>
                                <dd>
                                    {legacyCareer.first_season}
                                    {legacyCareer.last_season && legacyCareer.last_season !== legacyCareer.first_season
                                        ? ` – ${legacyCareer.last_season}`
                                        : ''}
                                </dd>
                            </div>
                        )}
                    </dl>
                </div>
            </section>

            <DriverGallery
                name={name}
                media={driverMedia}
                queries={galleryQueries}
                excludeUrls={[profileImage?.url, storedProfileImage?.url]}
            />
        </main>
    );
}

export default function Driver({ scope = 'auto' }) {
    const { id } = useParams();
    // Explicit route scope is used by the split CurrentDriver / LegacyDriver pages.
    // The auto mode keeps old /drivers/:id links working during migration.
    const isLegacy = scope === 'legacy' || (scope !== 'current' && String(id || '').startsWith('legacy-'));
    const backToDrivers = isLegacy ? '/drivers/legacy' : '/drivers/current';
    const legacyRecord = useMemo(() => getLegacyDriverByRouteId(id), [id]);

    const [driver, setDriver] = useState(null);
    const [loading, setLoading] = useState(!isLegacy);
    const [error, setError] = useState('');
    const [legacyCareer, setLegacyCareer] = useState(null);
    const [legacyCareerLoading, setLegacyCareerLoading] = useState(false);
    const [legacyCareerError, setLegacyCareerError] = useState('');
    const [profileImage, setProfileImage] = useState(null);
    const [profileImageLoading, setProfileImageLoading] = useState(false);
    const [driverMedia, setDriverMedia] = useState(null);
    const [storedProfileImageFailed, setStoredProfileImageFailed] = useState(false);
    const [driverImageFailed, setDriverImageFailed] = useState(false);
    const [heroImageFailed, setHeroImageFailed] = useState(false);

    useEffect(() => {
        let cancelled = false;
        if (isLegacy) {
            setDriver(null);
            setLoading(false);
            setError('');
            return () => { cancelled = true; };
        }

        setLoading(true);
        setError('');
        setDriver(null);
        getDriver(id)
            .then((data) => {
                if (!cancelled) {
                    if (!data) throw new Error('Driver record was not found.');
                    setDriver(data);
                }
            })
            .catch((requestError) => {
                if (!cancelled) setError(requestError?.message || 'Unable to load this driver.');
            })
            .finally(() => { if (!cancelled) setLoading(false); });

        return () => { cancelled = true; };
    }, [id, isLegacy]);

    useEffect(() => {
        let cancelled = false;
        if (!legacyRecord) {
            setLegacyCareer(null);
            setLegacyCareerLoading(false);
            setLegacyCareerError('');
            return undefined;
        }

        setLegacyCareer(null);
        setLegacyCareerError('');
        setLegacyCareerLoading(true);
        getLegacyDriverCareerStats(legacyRecord.name)
            .then((stats) => { if (!cancelled) setLegacyCareer(stats); })
            .catch((requestError) => {
                if (!cancelled) setLegacyCareerError(requestError?.message || 'Historical career data could not be loaded.');
            })
            .finally(() => { if (!cancelled) setLegacyCareerLoading(false); });

        return () => { cancelled = true; };
    }, [legacyRecord]);

    const currentImageRecord = !isLegacy && driver ? getCurrentDriverImageRecord(driver.name) : null;
    const mediaName = isLegacy ? legacyRecord?.name : (currentImageRecord?.name || driver?.name);
    const mediaScope = isLegacy ? 'legacy' : 'current';
    const mediaSlug = slugifyDriverName(mediaName || '');
    const currentDriverImagePath = !isLegacy
        ? (driver?.imageurl || driver?.imageUrl || driver?.photo || '')
        : '';
    const currentDriverImageUrl = currentDriverImagePath ? resolveAssetUrl(currentDriverImagePath) : '';
    const profileQuery = isLegacy
        ? legacyRecord?.search_queries?.profile_picture
        : currentImageRecord?.search_queries?.profile_picture_reference;

    useEffect(() => {
        let cancelled = false;
        setDriverMedia(null);
        setStoredProfileImageFailed(false);
        if (!mediaSlug) return undefined;

        getDriverMedia(mediaScope, mediaSlug)
            .then((record) => { if (!cancelled) setDriverMedia(record); })
            .catch(() => { if (!cancelled) setDriverMedia(null); });

        return () => { cancelled = true; };
    }, [mediaScope, mediaSlug]);

    useEffect(() => {
        let cancelled = false;
        setProfileImage(null);
        const usableDriverImageUrl = !isLegacy && currentDriverImageUrl && !driverImageFailed;
        if (usableDriverImageUrl || (driverMedia?.profileImage?.url && !storedProfileImageFailed) || !profileQuery) {
            setProfileImageLoading(false);
            return undefined;
        }

        setProfileImageLoading(true);
        searchCommonsImages(profileQuery, 1)
            .then((images) => { if (!cancelled) setProfileImage(images[0] || null); })
            .catch(() => { if (!cancelled) setProfileImage(null); })
            .finally(() => { if (!cancelled) setProfileImageLoading(false); });

        return () => { cancelled = true; };
    }, [profileQuery, isLegacy, currentDriverImageUrl, driverImageFailed, driverMedia?.profileImage?.url, storedProfileImageFailed]);

    const name = isLegacy ? legacyRecord?.name : driver?.name;
    const accent = isLegacy ? '#c5a56a' : getTeamColor(driver?.team);
    const isYuki = !isLegacy && /^(tsu|yuki.?tsunoda)$/i.test(String(id || '').replace(/[_-]/g, ''));
    const storedProfileImage = driverMedia?.profileImage || null;
    const usableDriverImageUrl = !isLegacy && currentDriverImageUrl && !driverImageFailed;
    const yukiFallbackImage = isYuki ? yukiPortrait : '';
    // Current drivers use the original Firestore drivers.imageurl portrait first.
    // The driver_media profile image and Commons search remain as fallback sources.
    const heroImage = usableDriverImageUrl
        ? currentDriverImageUrl
        : ((storedProfileImage?.url && !storedProfileImageFailed ? storedProfileImage.url : '')
            || profileImage?.url
            || (!heroImageFailed ? yukiFallbackImage : ''));
    const visibleProfileCredit = usableDriverImageUrl
        ? null
        : ((storedProfileImage?.url && !storedProfileImageFailed) ? storedProfileImage : profileImage);

    const handleHeroImageError = () => {
        if (usableDriverImageUrl) setDriverImageFailed(true);
        else if (storedProfileImage?.url && !storedProfileImageFailed) setStoredProfileImageFailed(true);
        else if (profileImage?.url) setProfileImage(null);
        else setHeroImageFailed(true);
    };

    const currentStats = useMemo(() => {
        if (!driver || isLegacy) return [];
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
    }, [driver, isLegacy]);

    const legacyStats = useMemo(() => {
        if (!legacyRecord) return [];
        return [
            ['Grand Prix entered', legacyCareer?.grand_prix_entered],
            ['Career points', legacyCareer?.career_points],
            ['World championships', getLegacyChampionshipCount(legacyRecord.notes)],
            ['Race wins', legacyCareer?.wins],
            ['Podiums', legacyCareer?.podiums],
            ['Pole positions', legacyCareer?.pole_positions],
            ['Fastest laps', legacyCareer?.fastest_laps],
        ].filter(([, value]) => hasValue(value));
    }, [legacyRecord, legacyCareer]);

    useEffect(() => {
        setHeroImageFailed(false);
        setStoredProfileImageFailed(false);
        setDriverImageFailed(false);
    }, [id, scope]);

    const galleryQueries = isLegacy
        ? (legacyRecord?.search_queries?.non_profile_related_images_5 || [])
        : (currentImageRecord?.search_queries?.non_profile_related_images_5 || []);

    const history = driver?.elo_history || driver?.eloHistory || {};
    const hasEloHistory = history && typeof history === 'object' && Object.keys(history).length > 0;

    if (loading) return <main className="driver-state"><p className="page-status">Loading driver profile…</p></main>;
    if (error) return <main className="driver-state"><p className="page-error" role="alert">{error}</p><Link to={backToDrivers}>← Back to drivers</Link></main>;
    if (isLegacy && !legacyRecord) return <main className="driver-state"><p className="page-status">This legacy driver could not be found in the TrackSide archive.</p><Link to={backToDrivers}>← Back to drivers</Link></main>;
    if (!isLegacy && !driver) return <main className="driver-state"><p className="page-status">Driver information is unavailable.</p><Link to={backToDrivers}>← Back to drivers</Link></main>;

    if (isLegacy) {
        const careerTeams = legacyCareer?.career_teams || [];
        const legacySummary = `A historic Formula One driver preserved in TrackSide’s legacy archive. ${legacyRecord?.notes || 'Historical Formula One driver'}.`;

        return (
            <LegacyDriverProfile
                name={name}
                accent={accent}
                heroImage={heroImage}
                heroImageFailed={heroImageFailed}
                visibleProfileCredit={visibleProfileCredit}
                profileImageLoading={profileImageLoading}
                onHeroImageError={handleHeroImageError}
                legacySummary={legacySummary}
                legacyStats={legacyStats}
                legacyCareerLoading={legacyCareerLoading}
                legacyCareerError={legacyCareerError}
                legacyCareer={legacyCareer}
                careerTeams={careerTeams}
                driverMedia={driverMedia}
                galleryQueries={galleryQueries}
                profileImage={profileImage}
                storedProfileImage={storedProfileImage}
            />
        );
    }

    return (
        <CurrentDriverProfile
            driver={driver}
            name={name}
            accent={accent}
            heroImage={heroImage}
            heroImageFailed={heroImageFailed}
            visibleProfileCredit={visibleProfileCredit}
            profileImageLoading={profileImageLoading}
            onHeroImageError={handleHeroImageError}
            currentStats={currentStats}
            history={history}
            hasEloHistory={hasEloHistory}
            driverMedia={driverMedia}
            galleryQueries={galleryQueries}
            profileImage={profileImage}
            storedProfileImage={storedProfileImage}
        />
    );
}
