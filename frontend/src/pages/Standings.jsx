import { useEffect, useMemo, useState } from 'react';
import './Standings.css';
import { GetDriverStandings, GetTeamStandings, getDrivers, getTeams } from '../services/api';
import { getTeamColor, getTeamName } from '../utils/teamColors';

function Podium({ records, type, driverTeams }) {
    if (!records.length) return null;
    const ordered = [records[1], records[0], records[2]].filter(Boolean);
    return (
        <div className={`podium podium-${type}`}>
            {ordered.map((record) => {
                const driverId = record.driver_id || record.id;
                const driverProfile = type === 'drivers' ? driverTeams?.get(String(driverId)) : null;
                const teamName = record.team || record.constructor || record.teamName || driverProfile?.team || driverProfile?.constructor;
                const color = getTeamColor(type === 'teams' ? record : teamName || record.name);
                return (
                    <article className={`podium-card podium-position-${record.position}`} key={record.id || record.driver_id || record.constructor_id || record.position} style={{ '--team-color': color }}>
                        <span className="podium-rank">{record.position}</span>
                        <strong>{record.name || record.Name}</strong>
                        <span>{record.points ?? 0} points</span>
                    </article>
                );
            })}
        </div>
    );
}

function StandingsTable({ rows, kind, driverTeams }) {
    const isDriver = kind === 'driver';
    return (
        <div className="standings-table-wrap">
            <table className="standings-table">
                <thead><tr>
                    <th>Pos</th>
                    <th>{isDriver ? 'Driver' : 'Constructor'}</th>
                    {isDriver && <th>Team</th>}
                    <th>Wins</th>
                    <th>Points</th>
                </tr></thead>
                <tbody>
                    {rows.map((row, index) => {
                        const driverId = row.driver_id || row.id;
                        const driver = driverTeams.get(String(driverId));
                        const teamName = isDriver ? (row.team || driver?.team || driver?.constructor) : (row.name || row.Name);
                        const name = row.name || row.Name || teamName;
                        const color = getTeamColor(teamName);
                        const key = row.constructor_id || row.driver_id || row.id || `${name}-${index}`;
                        return (
                            <tr key={key} style={{ '--team-color': color }}>
                                <td><span className={`rank-pill rank-${row.position}`}>{row.position || index + 1}</span></td>
                                <td className="standing-name">{name}</td>
                                {isDriver && <td><span className="team-name-chip"><i />{teamName || 'Not listed'}</span></td>}
                                <td>{row.wins ?? 0}</td>
                                <td className="standing-points">{row.points ?? 0}</td>
                            </tr>
                        );
                    })}
                </tbody>
            </table>
        </div>
    );
}

export default function Standings() {
    const [year, setYear] = useState('2026');
    const [driverStandings, setDriverStandings] = useState([]);
    const [teamStandings, setTeamStandings] = useState([]);
    const [drivers, setDrivers] = useState([]);
    const [teams, setTeams] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError('');
        Promise.all([GetDriverStandings(year), GetTeamStandings(year), getDrivers(), getTeams()])
            .then(([driverData, teamData, driverProfiles, teamProfiles]) => {
                if (!Array.isArray(driverData) || !Array.isArray(teamData)) throw new Error('Unexpected standings API response.');
                if (!active) return;
                setDriverStandings(driverData);
                setTeamStandings(teamData);
                setDrivers(Array.isArray(driverProfiles) ? driverProfiles : []);
                setTeams(Array.isArray(teamProfiles) ? teamProfiles : []);
            })
            .catch((err) => { if (active) setError(err.message || 'Unable to load standings.'); })
            .finally(() => { if (active) setLoading(false); });
        return () => { active = false; };
    }, [year]);

    const driverTeams = useMemo(() => {
        const map = new Map();
        drivers.forEach((driver) => {
            [driver.id, driver.code, driver.driver_id, driver.driverId].filter(Boolean).forEach((id) => map.set(String(id), driver));
        });
        return map;
    }, [drivers]);

    const constructors = useMemo(() => {
        const map = new Map();
        teams.forEach((team) => {
            const color = getTeamColor(team);
            [team.id, team.constructor_id, team.constructorId, team.name].filter(Boolean).forEach((key) => map.set(String(key).toLowerCase(), { ...team, teamColor: color }));
        });
        return map;
    }, [teams]);

    const enrichedTeams = teamStandings.map((team) => {
        const reference = constructors.get(String(team.constructor_id || team.id || team.name || '').toLowerCase()) || team;
        return { ...team, teamColor: getTeamColor(reference) };
    });

    return (
        <main className="standings-page">
            <header className="standings-header">
                <div>
                    <p className="eyebrow">THE CHAMPIONSHIP BATTLE</p>
                    <h1>Leaderboards</h1>
                    <p>Track every point across the driver and constructor championships.</p>
                </div>
                <label className="year-control">
                    <span>Season</span>
                    <select className="year-select" value={year} onChange={(event) => setYear(event.target.value)}>
                        {['2026', '2025', '2024', '2023', '2022', '2021', '2020'].map((item) => <option key={item}>{item}</option>)}
                    </select>
                </label>
            </header>

            {loading && <p className="page-status">Loading championship data...</p>}
            {error && <p className="page-error" role="alert">{error}</p>}

            {!loading && !error && (
                <>
                    <section className="leaderboard-section">
                        <div className="leaderboard-section-heading"><div><p className="eyebrow">INDIVIDUAL CHAMPIONSHIP</p><h2>Driver standings</h2></div><span>{driverStandings.length} drivers</span></div>
                        <Podium records={driverStandings.slice(0, 3)} type="drivers" driverTeams={driverTeams} />
                        {driverStandings.length ? <StandingsTable rows={driverStandings} kind="driver" driverTeams={driverTeams} /> : <p className="page-status">No driver standings available for {year}.</p>}
                    </section>

                    <section className="leaderboard-section">
                        <div className="leaderboard-section-heading"><div><p className="eyebrow">CONSTRUCTOR CHAMPIONSHIP</p><h2>Team standings</h2></div><span>{teamStandings.length} teams</span></div>
                        <Podium records={enrichedTeams.slice(0, 3)} type="teams" driverTeams={driverTeams} />
                        {enrichedTeams.length ? <StandingsTable rows={enrichedTeams} kind="team" driverTeams={driverTeams} /> : <p className="page-status">No constructor standings available for {year}.</p>}
                    </section>
                </>
            )}
        </main>
    );
}
