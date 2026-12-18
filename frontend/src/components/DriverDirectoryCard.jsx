import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { searchCommonsImages } from '../services/commonsImages';
import { getDriverMedia } from '../services/driverMedia';
import { legacyDriverRouteId, slugifyDriverName } from '../utils/driverArchive';
import { resolveAssetUrl } from '../services/api';
import './DriverDirectoryCard.css';

// Use the clearest existing gallery portraits for these three legacy directory cards.
// This affects directory cards only; the profile page and Firestore records remain unchanged.
const LEGACY_CARD_PORTRAIT_OVERRIDES = {
    "james-hunt": "gallery-5",
    "niki-lauda": "gallery-4",
    "nigel-mansell": "gallery-5",
};

function getLegacyCardPortrait(media, slug, overrideFailed = false) {
    const overrideRole = LEGACY_CARD_PORTRAIT_OVERRIDES[slug];

    if (overrideRole) {
        if (overrideFailed) return null;
        const order = Number(overrideRole.split("-")[1]);
        return (media?.galleryImages || []).find(
            (image) => image?.role === overrideRole || Number(image?.order) === order
        ) || null;
    }

    return media?.profileImage || null;
}


export default function DriverDirectoryCard({ driver, legacy = false, imageQuery = '', mediaName = '' }) {
    const hostRef = useRef(null);
    const [shouldLoad, setShouldLoad] = useState(false);
    const [storedMedia, setStoredMedia] = useState(null);
    const [commonsImage, setCommonsImage] = useState(null);
    const [fallbackFailed, setFallbackFailed] = useState(false);
    const [legacyOverrideFailed, setLegacyOverrideFailed] = useState(false);

    const name = driver?.name || 'Formula One driver';
    const lookupName = mediaName || name;
    const mediaSlug = slugifyDriverName(lookupName);
    const hrefId = legacy ? legacyDriverRouteId(driver) : (driver?.id || driver?.code || driver?.driver_id);
    const currentImagePath = driver?.imageurl || ''; // Firestore's canonical current-driver portrait field.
    const currentImageUrl = currentImagePath ? resolveAssetUrl(currentImagePath) : '';
    const detail = legacy ? (driver?.notes || 'Formula One legacy') : (driver?.team || 'Current driver');

    useEffect(() => {
        if (typeof IntersectionObserver === 'undefined') {
            setShouldLoad(true);
            return undefined;
        }

        const observer = new IntersectionObserver((entries) => {
            if (entries.some((entry) => entry.isIntersecting)) {
                setShouldLoad(true);
                observer.disconnect();
            }
        }, { rootMargin: '260px' });

        if (hostRef.current) observer.observe(hostRef.current);
        return () => observer.disconnect();
    }, []);

    // Current-grid portraits come directly from the Firestore driver's imageurl field.
    // The separate driver_media collection is intentionally only used for legacy archive portraits.
    useEffect(() => {
        let cancelled = false;
        if (!shouldLoad || !legacy || !mediaSlug) return undefined;

        setLegacyOverrideFailed(false);
        getDriverMedia('legacy', mediaSlug)
            .then((record) => { if (!cancelled) setStoredMedia(record); })
            .catch(() => { if (!cancelled) setStoredMedia(null); });

        return () => { cancelled = true; };
    }, [shouldLoad, legacy, mediaSlug]);

    useEffect(() => {
        let cancelled = false;
        const storedCardPortrait = getLegacyCardPortrait(storedMedia, mediaSlug, legacyOverrideFailed);
        if (!shouldLoad || !legacy || !imageQuery || storedCardPortrait?.url) return undefined;

        searchCommonsImages(imageQuery, 1)
            .then((images) => { if (!cancelled) setCommonsImage(images[0] || null); })
            .catch(() => { if (!cancelled) setCommonsImage(null); });

        return () => { cancelled = true; };
    }, [legacy, shouldLoad, imageQuery, storedMedia, mediaSlug, legacyOverrideFailed]);

    const storedLegacyPortrait = legacy
        ? getLegacyCardPortrait(storedMedia, mediaSlug, legacyOverrideFailed)
        : null;
    const image = legacy
        ? (storedLegacyPortrait?.url || commonsImage?.url || '')
        : (!fallbackFailed ? currentImageUrl : '');
    const imageCredit = legacy
        ? (storedLegacyPortrait?.attribution || (commonsImage?.license ? commonsImage.license : ''))
        : '';
    const href = legacy ? `/drivers/legacy/${hrefId}` : `/drivers/current/${hrefId}`;

    return (
        <Link
            ref={hostRef}
            to={href}
            className={`driver-directory-card${legacy ? ' is-legacy' : ' is-current'}`}
        >
            <div className="driver-directory-card-visual">
                {image ? (
                    <img
                        src={image}
                        alt={`${name} Formula One portrait`}
                        loading="lazy"
                        onError={() => {
                            if (legacy && LEGACY_CARD_PORTRAIT_OVERRIDES[mediaSlug] && storedLegacyPortrait?.url) {
                                setLegacyOverrideFailed(true);
                            } else if (legacy && storedLegacyPortrait?.url) {
                                setStoredMedia((current) => ({ ...current, profileImage: null }));
                            } else if (legacy && commonsImage) {
                                setCommonsImage(null);
                            } else {
                                setFallbackFailed(true);
                            }
                        }}
                    />
                ) : (
                    <div className="driver-directory-placeholder" aria-hidden="true">
                        <span>{name.split(/\s+/).map((part) => part[0]).slice(0, 2).join('')}</span>
                    </div>
                )}
                <span className="driver-directory-tag">{legacy ? 'LEGACY' : 'CURRENT'}</span>
                {imageCredit && <span className="driver-directory-credit">{imageCredit}</span>}
            </div>
            <div className="driver-directory-card-info">
                <div>
                    <p>{detail}</p>
                    <h3>{name}</h3>
                </div>
                <span className="driver-directory-arrow" aria-hidden="true">↗</span>
            </div>
        </Link>
    );
}
