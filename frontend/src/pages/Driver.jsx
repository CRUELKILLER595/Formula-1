import { useEffect, useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import './Driver.css';
import Elochart from '../components/Elochart';
import MediaGallery from '../components/MediaGallery';
import { getDriver, resolveAssetUrl } from '../services/api';
import { getTeamColor } from '../utils/teamColors';
import yukiPortrait from '../assets/drivers/Yuki_Tsunoda_Fullbody.png';

const YUKI_GALLERY = [
    { url: yukiPortrait, caption: 'Yuki Tsunoda · AI-generated full-body team portrait', attribution: 'Generated for TrackSide', license: 'AI-generated' },
    { url: 'https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b2/FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg/1280px-FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg', caption: 'Yuki Tsunoda driving the Red Bull RB21 · 2025 Austrian Grand Prix', attribution: 'Lukas Raich · CC BY-SA 4.0', sourceUrl: 'https://commons.wikimedia.org/wiki/File:FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg' },
    { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/5/54/Yuki_Tsunoda_2025.png/960px-Yuki_Tsunoda_2025.png', caption: 'Yuki Tsunoda · 2025 interview portrait', attribution: 'GOLDNRUSH PODCAST · CC BY 3.0', sourceUrl: 'https://commons.wikimedia.org/wiki/File:Yuki_Tsunoda_2025.png' },
];

function normalizeGallery(items, excludedUrls = []) {
    if (!Array.isArray(items)) return [];
    const canonical = (value) => String(value || '').trim().replace(/[?#].*$/, '').toLowerCase();
    const excluded = new Set(excludedUrls.map(canonical).filter(Boolean));
    const seen = new Set();
    return items.map((item, index) => typeof item === 'string' ? { url: item, caption: `Photo ${index + 1}` } : item)
        .filter((item) => item && (item.url || item.imageUrl || item.src || item.storageUrl))
        .map((item) => ({ ...item, url: item.url || item.imageUrl || item.src || item.storageUrl }))
        .filter((item) => {
            const key = canonical(item.url);
            if (!key || excluded.has(key) || seen.has(key)) return false;
            seen.add(key);
            return true;
        });
}

function hasUsefulBiography(value) {
    const text = String(value || '').trim();
    if (text.length < 45) return false;
    return !/may refer to|not available|no biography|unknown driver|placeholder/i.test(text);
}

export default function Driver() {
    const { id } = useParams();
    const [driver, setDriver] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let cancelled = false;
        setLoading(true); setError(''); setDriver(null);
        getDriver(id).then((data) => {
            if (!cancelled) {
                if (!data) throw new Error('Driver record was not found.');
                setDriver(data);
            }
        }).catch((err) => { if (!cancelled) setError(err.message || 'Unable to load this driver.'); })
            .finally(() => { if (!cancelled) setLoading(false); });
        return () => { cancelled = true; };
    }, [id]);

    const isYuki = /^(tsu|yuki.?tsunoda)$/i.test(String(id || '').replace(/[_-]/g, '')) || /yuki tsunoda/i.test(driver?.name || '');
    const mainImage = isYuki ? yukiPortrait : resolveAssetUrl(driver?.imageurl || driver?.imageUrl);
    const gallery = useMemo(() => {
        const stored = normalizeGallery(driver?.galleryImages || driver?.photoGallery || driver?.images, [mainImage]);
        if (stored.length) return stored;
        if (isYuki) return YUKI_GALLERY;
        return []; // Never show the hero portrait a second time as a gallery photo.
    }, [driver, isYuki, mainImage]);
    const accent = getTeamColor(driver?.team);

    if (loading) return <p className="page-status">Loading driver...</p>;
    if (error) return <p className="page-error" role="alert">{error}</p>;
    if (!driver) return <p className="page-status">Driver information is unavailable.</p>;

    return (
        <main className="driver-profile-page" style={{ '--profile-accent': accent }}>
            <section className="driver-profile-hero">
                <div className="driver-profile-image">
                    {mainImage ? <img src={mainImage} alt={driver.name || 'Formula One driver'} onError={(event) => { event.currentTarget.style.display = 'none'; }} /> : <span>{(driver.name || 'F1').slice(0, 1)}</span>}
                </div>
                <div className="driver-profile-info">
                    <p className="eyebrow">DRIVER PROFILE</p>
                    <h1>{driver.name || 'Driver profile'}</h1>
                    <p className="driver-team-line"><span />{driver.team || 'Team not listed'}</p>
                    {hasUsefulBiography(driver.summary) && <p className="driver-profile-summary">{driver.summary}</p>}
                    <div className="driver-profile-stat-grid">
                        <article><span>Championships</span><strong>{driver.championships ?? '—'}</strong></article>
                        <article><span>Wins</span><strong>{driver.wins ?? '—'}</strong></article>
                        <article><span>Podiums</span><strong>{driver.podiums ?? '—'}</strong></article>
                        <article><span>ELO rating</span><strong>{driver.elo ?? '—'}</strong></article>
                    </div>
                    <dl className="driver-facts">
                        <div><dt>Nationality</dt><dd>{driver.nationality || 'Not available'}</dd></div>
                        <div><dt>Fastest laps</dt><dd>{driver.fastest_laps ?? 'Not available'}</dd></div>
                        <div><dt>Pole positions</dt><dd>{driver.pole_positions ?? 'Not available'}</dd></div>
                    </dl>
                </div>
            </section>

            <MediaGallery images={gallery} title={`${driver.name || 'Driver'} photo gallery`} />

            <section className="graph-section">
                <div className="profile-section-heading"><p className="eyebrow">TRACKSIDE PERFORMANCE</p><h2>ELO history</h2></div>
                <Elochart history={driver.elo_history || {}} />
            </section>
        </main>
    );
}
