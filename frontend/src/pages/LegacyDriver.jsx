import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import DriverQueryGallery from '../components/DriverQueryGallery';
import DriverStoredGallery from '../components/DriverStoredGallery';
import { searchCommonsImages } from '../services/commonsImages';
import { getDriverMedia } from '../services/driverMedia';
import { getLegacyDriverCareerStats } from '../services/legacyDriverStats';
import {
    getLegacyChampionshipCount,
    getLegacyDriverByRouteId,
    slugifyDriverName,
} from '../utils/driverArchive';
import './LegacyDriver.css';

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

function LegacyPortrait({ name, image, credit, onError, loading }) {
    return (
        <div className="legacy-driver-photo-column">
            <div className="legacy-driver-photo-frame">
                {image ? (
                    <img src={image} alt={`${name} historical Formula One portrait`} onError={onError} />
                ) : (
                    <span>{(name || 'F1').split(/\s+/).map((part) => part[0]).slice(0, 2).join('')}</span>
                )}
                <span className="legacy-driver-stamp">LEGACY ARCHIVE</span>
            </div>
            {loading && <p className="legacy-driver-photo-credit">Searching the archive for a portrait…</p>}
            {credit && (
                <p className="legacy-driver-photo-credit">
                    Photo by {credit.attribution || credit.author || 'TrackSide archive'}
                    {credit.sourceUrl && <> · <a href={credit.sourceUrl} target="_blank" rel="noreferrer">Source</a></>}
                    {credit.licenseUrl && <> · <a href={credit.licenseUrl} target="_blank" rel="noreferrer">{credit.license || 'Licence'}</a></>}
                </p>
            )}
        </div>
    );
}

export default function LegacyDriver() {
    const { id } = useParams();
    const legacyRecord = useMemo(() => getLegacyDriverByRouteId(id), [id]);
    const mediaSlug = slugifyDriverName(legacyRecord?.name || '');

    const [driverMedia, setDriverMedia] = useState(null);
    const [commonsImage, setCommonsImage] = useState(null);
    const [career, setCareer] = useState(null);
    const [careerLoading, setCareerLoading] = useState(false);
    const [careerError, setCareerError] = useState('');
    const [mediaLoading, setMediaLoading] = useState(false);
    const [storedPortraitFailed, setStoredPortraitFailed] = useState(false);
    const [commonsPortraitFailed, setCommonsPortraitFailed] = useState(false);

    useEffect(() => {
        let cancelled = false;
        setDriverMedia(null);
        setStoredPortraitFailed(false);
        if (!mediaSlug) return undefined;

        setMediaLoading(true);
        getDriverMedia('legacy', mediaSlug)
            .then((record) => { if (!cancelled) setDriverMedia(record); })
            .catch(() => { if (!cancelled) setDriverMedia(null); })
            .finally(() => { if (!cancelled) setMediaLoading(false); });

        return () => { cancelled = true; };
    }, [mediaSlug]);

    const profileQuery = legacyRecord?.search_queries?.profile_picture || '';
    useEffect(() => {
        let cancelled = false;
        setCommonsImage(null);
        setCommonsPortraitFailed(false);
        if (!legacyRecord || driverMedia?.profileImage?.url && !storedPortraitFailed || !profileQuery) {
            return undefined;
        }

        searchCommonsImages(profileQuery, 1)
            .then((images) => { if (!cancelled) setCommonsImage(images[0] || null); })
            .catch(() => { if (!cancelled) setCommonsImage(null); });

        return () => { cancelled = true; };
    }, [legacyRecord, driverMedia?.profileImage?.url, storedPortraitFailed, profileQuery]);

    useEffect(() => {
        let cancelled = false;
        setCareer(null);
        setCareerError('');
        if (!legacyRecord) return undefined;

        setCareerLoading(true);
        getLegacyDriverCareerStats(legacyRecord.name)
            .then((stats) => { if (!cancelled) setCareer(stats); })
            .catch((requestError) => {
                if (!cancelled) setCareerError(requestError?.message || 'Historical career data could not be loaded.');
            })
            .finally(() => { if (!cancelled) setCareerLoading(false); });

        return () => { cancelled = true; };
    }, [legacyRecord]);

    if (!legacyRecord) {
        return (
            <main className="legacy-driver-state">
                <p>This legacy driver could not be found in the TrackSide archive.</p>
                <Link to="/drivers/legacy">← Back to legacy drivers</Link>
            </main>
        );
    }

    const storedPortrait = driverMedia?.profileImage?.url && !storedPortraitFailed
        ? driverMedia.profileImage.url
        : '';
    const heroImage = storedPortrait || (!commonsPortraitFailed ? commonsImage?.url || '' : '');
    const heroCredit = storedPortrait ? driverMedia?.profileImage : commonsImage;
    const careerTeams = career?.career_teams || [];
    const legacyStats = [
        ['Grand Prix entered', career?.grand_prix_entered],
        ['Career points', career?.career_points],
        ['World championships', getLegacyChampionshipCount(legacyRecord.notes)],
        ['Race wins', career?.wins],
        ['Podiums', career?.podiums],
        ['Pole positions', career?.pole_positions],
        ['Fastest laps', career?.fastest_laps],
    ].filter(([, value]) => hasValue(value));
    const galleryImages = Array.isArray(driverMedia?.galleryImages) ? driverMedia.galleryImages : [];
    const galleryQueries = legacyRecord.search_queries?.non_profile_related_images_5 || [];
    const legacySummary = `A historic Formula One driver preserved in TrackSide’s legacy archive. ${legacyRecord.notes || 'Historical Formula One driver'}.`;

    return (
        <main className="legacy-driver-profile-page">
            <Link className="legacy-driver-back" to="/drivers/legacy">← All legacy drivers</Link>

            <section className="legacy-driver-profile-hero">
                <LegacyPortrait
                    name={legacyRecord.name}
                    image={heroImage}
                    credit={heroCredit}
                    loading={mediaLoading && !heroImage}
                    onError={() => {
                        if (storedPortrait) setStoredPortraitFailed(true);
                        else setCommonsPortraitFailed(true);
                    }}
                />

                <div className="legacy-driver-profile-info">
                    <p className="legacy-driver-eyebrow">TRACKSIDE / FORMULA ONE LEGACY</p>
                    <h1>{legacyRecord.name}</h1>
                    <p className="legacy-driver-team-line"><span />Formula One · Legacy driver</p>
                    <p className="legacy-driver-summary">{legacySummary}</p>

                    <div className="legacy-driver-stat-grid" aria-label="Historical career statistics">
                        {legacyStats.map(([label, value]) => (
                            <article key={label}>
                                <span>{label}</span>
                                <strong>{displayValue(value)}</strong>
                            </article>
                        ))}
                    </div>

                    {careerLoading && <p className="legacy-driver-status">Loading historical race and qualifying records…</p>}
                    {careerError && <p className="legacy-driver-status is-error">Career data is temporarily unavailable. The archive profile and gallery remain available.</p>}

                    <dl className="legacy-driver-facts">
                        {career?.nationality && <div><dt>Nationality</dt><dd>{career.nationality}</dd></div>}
                        {career?.date_of_birth && <div><dt>Date of birth</dt><dd>{career.date_of_birth}</dd></div>}
                        {careerTeams.length > 0 && <div><dt>Career teams</dt><dd>{careerTeams.join(' · ')}</dd></div>}
                        {career?.first_season && (
                            <div><dt>F1 seasons</dt><dd>{career.first_season}{career.last_season && career.last_season !== career.first_season ? ` – ${career.last_season}` : ''}</dd></div>
                        )}
                    </dl>
                </div>
            </section>

            {galleryImages.length > 0 ? (
                <DriverStoredGallery driverName={legacyRecord.name} images={galleryImages} />
            ) : (
                <DriverQueryGallery driverName={legacyRecord.name} queries={galleryQueries} excludeUrls={[heroImage]} />
            )}
        </main>
    );
}
