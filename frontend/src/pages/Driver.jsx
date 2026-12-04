import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import './Driver.css';
import Elochart from '../components/Elochart';
import { getDriver, resolveAssetUrl } from '../services/api';
import { getTeamColor } from '../utils/teamColors';
import yukiPortrait from '../assets/drivers/Yuki_Tsunoda_Fullbody.png';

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
                    <p className="driver-profile-summary">{driver.summary || 'No biography is available for this driver.'}</p>
                    <div className="driver-profile-stat-grid">
                        {[
                            ['Grand Prix entered', driver.grand_prix_entered],
                            ['Career points', driver.career_points ?? driver.points],
                            ['World championships', driver.championships],
                            ['Race wins', driver.wins],
                            ['Podiums', driver.podiums],
                            ['Pole positions', driver.pole_positions ?? driver.poles],
                            ['Fastest laps', driver.fastest_laps],
                            ['TrackSide ELO', driver.elo],
                        ].filter(([, value]) => value !== null && value !== undefined && value !== '')
                          .map(([label, value]) => (
                            <article key={label}><span>{label}</span><strong>{value}</strong></article>
                          ))}
                    </div>
                    <dl className="driver-facts">
                        {driver.nationality && <div><dt>Nationality</dt><dd>{driver.nationality}</dd></div>}
                        {driver.date_of_birth && <div><dt>Date of birth</dt><dd>{driver.date_of_birth}</dd></div>}
                        {driver.number !== null && driver.number !== undefined && <div><dt>Race number</dt><dd>{driver.number}</dd></div>}
                    </dl>
                </div>
            </section>

            <section className="graph-section">
                <div className="profile-section-heading"><p className="eyebrow">TRACKSIDE PERFORMANCE</p><h2>ELO history</h2></div>
                <Elochart history={driver.elo_history || {}} />
            </section>
        </main>
    );
}
