import './Team.css';
import './TeamDataFacts.css';
import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { getTeam, resolveAssetUrl } from '../services/api';
import { getTeamColor } from '../utils/teamColors';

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
                    <p className="team-accent-line"><span />{team.nationality || 'Formula One constructor'}</p>
                    <p className="team-summary">{team.summary || 'No team summary is available.'}</p>
                    <div className="team-profile-stats">
                        {[
                            ['Current identity', team.identitySince ?? team.formationYear],
                            ['First team entry', team.firstTeamEntry ?? team.joinedF1],
                            ['World titles', team.championships ?? team.constructorsChampionships],
                            ['Race wins', team.raceWins],
                        ].filter(([, value]) => value !== null && value !== undefined && value !== '')
                          .map(([label, value]) => <article key={label}><span>{label}</span><strong>{value}</strong></article>)}
                    </div>
                    <dl className="team-profile-facts">
                        {team.teamPrincipal && <div><dt>Team principal</dt><dd>{team.teamPrincipal}</dd></div>}
                        {team.base && <div><dt>Base</dt><dd>{team.base}</dd></div>}
                        {team.powerUnit && <div><dt>Power unit</dt><dd>{team.powerUnit}</dd></div>}
                        {team.nationality && <div><dt>Nationality</dt><dd>{team.nationality}</dd></div>}
                    </dl>
                    <div className="team-drivers-block">
                        <h2>Current drivers</h2>
                        {currentDrivers.length ? <div className="team-driver-pills">{currentDrivers.map((driver, index) => <span key={`${driver}-${index}`}>{driver}</span>)}</div> : <p>Driver information is not available.</p>}
                    </div>
                </div>
            </section>
        </main>
    );
}
