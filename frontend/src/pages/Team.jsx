import './Team.css';
import { useEffect, useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';
import { getTeam, resolveAssetUrl } from '../services/api';
import MediaGallery from '../components/MediaGallery';
import { getTeamColor } from '../utils/teamColors';
import { getTeamNationality } from '../utils/teamMeta';

const RED_BULL_GALLERY = [
    { url: 'https://thumb.wikimedia.org/wikipedia/commons/thumb/2/2f/Red_Bull_F1_Car_%2855383927464%29.jpg/1280px-Red_Bull_F1_Car_%2855383927464%29.jpg', caption: 'Red Bull Formula One car at the 2026 British Grand Prix', attribution: 'Jason Puddephatt · CC BY-SA 4.0', sourceUrl: 'https://commons.wikimedia.org/wiki/File:Red_Bull_F1_Car_(55383927464).jpg' },
    { url: 'https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b2/FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg/1280px-FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg', caption: 'Red Bull RB21 at the 2025 Austrian Grand Prix', attribution: 'Lukas Raich · CC BY-SA 4.0', sourceUrl: 'https://commons.wikimedia.org/wiki/File:FIA_F1_Austria_2025_Nr._22_Tsunoda.jpg' },
    { url: 'https://thumb.wikimedia.org/wikipedia/commons/thumb/7/7e/2024-08-24_Motorsport%2C_Formel_1%2C_Gro%C3%9Fer_Preis_der_Niederlande_2024_STP_3456_by_Stepro.jpg/1280px-2024-08-24_Motorsport%2C_Formel_1%2C_Gro%C3%9Fer_Preis_der_Niederlande_2024_STP_3456_by_Stepro.jpg', caption: 'Oracle Red Bull Racing on track at Zandvoort', attribution: 'Steffen Prößdorf · CC BY-SA 4.0', sourceUrl: 'https://commons.wikimedia.org/wiki/File:2024-08-24_Motorsport,_Formel_1,_Gro%C3%9Fer_Preis_der_Niederlande_2024_STP_3456_by_Stepro.jpg' },
];

function canonicalImageUrl(value) {
    return String(value || '').trim().replace(/[?#].*$/, '').replace(/\\/g, '/').toLowerCase();
}

function normalizeGallery(items, excludedUrls = []) {
    if (!Array.isArray(items)) return [];
    const excluded = new Set(excludedUrls.map(canonicalImageUrl).filter(Boolean));
    const seen = new Set();
    return items.map((item, index) => typeof item === 'string' ? { url: item, caption: `Photo ${index + 1}` } : item)
        .filter((item) => item && (item.url || item.imageUrl || item.src || item.storageUrl))
        .map((item) => ({ ...item, url: item.url || item.imageUrl || item.src || item.storageUrl }))
        .filter((item) => {
            const key = canonicalImageUrl(item.url);
            const isLogo = /\blogo\b/i.test(String(item.caption || item.title || item.alt || ''));
            if (!key || excluded.has(key) || seen.has(key) || isLogo) return false;
            seen.add(key);
            return true;
        });
}

export default function Team() {
    const { id } = useParams();
    const [team, setTeam] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let cancelled = false;
        setLoading(true); setError(''); setTeam(null);
        getTeam(id).then((data) => {
            if (!cancelled) {
                if (!data) throw new Error('Team record was not found.');
                setTeam(data);
            }
        }).catch((err) => { if (!cancelled) setError(err.message || 'Unable to load this team.'); })
            .finally(() => { if (!cancelled) setLoading(false); });
        return () => { cancelled = true; };
    }, [id]);

    const color = getTeamColor(team || id);
    const carImage = resolveAssetUrl(team?.carImageUrl || team?.imageUrl || team?.logoUrl);
    const gallery = useMemo(() => {
        const stored = normalizeGallery(team?.galleryImages || team?.photoGallery || team?.images, [carImage, team?.logoUrl]);
        if (stored.length) return stored;
        if (/red.?bull/i.test(`${id} ${team?.name || ''}`)) return RED_BULL_GALLERY;
        // Do not turn the hero image or a logo into a fake photo gallery.
        // The gallery stays hidden until distinct, curated photos are available.
        return [];
    }, [id, team, carImage]);

    if (loading) return <p className="page-status">Loading team...</p>;
    if (error) return <p className="page-error" role="alert">{error}</p>;
    if (!team) return <p className="page-status">Team information is unavailable.</p>;

    const currentDrivers = Array.isArray(team.currentDrivers) ? team.currentDrivers : [];
    return (
        <main className="team-profile-page" style={{ '--team-accent': color }}>
            <section className="team-profile-header">
                <div className="team-profile-visual">
                    {carImage ? <img src={carImage} alt={`${team.name || 'Team'} car or logo`} onError={(event) => { event.currentTarget.style.display = 'none'; }} /> : <span>{(team.name || 'F1').slice(0, 1)}</span>}
                </div>
                <div className="team-profile-content">
                    <p className="eyebrow">CONSTRUCTOR PROFILE</p>
                    <h1>{team.name || 'Team profile'}</h1>
                    <p className="team-accent-line"><span />{getTeamNationality(team)}</p>
                    <p className="team-summary">{team.summary || 'No team summary is available.'}</p>
                    <div className="team-profile-stats">
                        <article><span>Current identity</span><strong>{team.identitySince ?? team.formationYear ?? '—'}</strong></article>
                        <article><span>First team entry</span><strong>{team.firstTeamEntry ?? team.joinedF1 ?? '—'}</strong></article>
                        <article><span>World titles</span><strong>{team.championships ?? team.constructorsChampionships ?? '—'}</strong></article>
                    </div>
                    <div className="team-drivers-block">
                        <h2>Current drivers</h2>
                        {currentDrivers.length ? <div className="team-driver-pills">{currentDrivers.map((driver, index) => <span key={`${driver}-${index}`}>{driver}</span>)}</div> : <p>Driver information is not available.</p>}
                        {team.currentDriversNote && <p className="team-drivers-note">{team.currentDriversNote}</p>}
                    </div>
                </div>
            </section>
            <MediaGallery images={gallery} title={`${team.name || 'Team'} photo gallery`} />
        </main>
    );
}
