import { useEffect, useMemo, useState } from 'react';
import './Standings.css';
import { GetDriverStandings, GetTeamStandings, getTeams } from '../services/api';
import { getTeamColor } from '../utils/teamColors';

function getDriverTeamLabel(record) {
    const stints = Array.isArray(record?.team_history) ? record.team_history : [];
    if (stints.length) {
        return stints
            .map((stint) => stint.constructor_name || stint.constructor_id)
            .filter(Boolean)
            .join(' → ');
    }

    if (Array.isArray(record?.team_names) && record.team_names.length) {
        return record.team_names.join(' / ');
    }

    return record?.team_display || record?.team || record?.team_name || '';
}

function getDriverTeamColorSource(record) {
    const firstStint = Array.isArray(record?.team_history)
        ? record.team_history[0]
        : null;
    return firstStint?.constructor_id || firstStint?.constructor_name || getDriverTeamLabel(record);
}

function Podium({ records, type }) {
    if (!records.length) return null;

    const ordered = [records[1], records[0], records[2]].filter(Boolean);
    return (
        <div className={`podium podium-${type}`}>
            {ordered.map((record) => {
                const teamSource = type === 'drivers'
                    ? getDriverTeamColorSource(record)
                    : record;
                const color = getTeamColor(teamSource || record.name);

                return (
                    <article
                        className={`podium-card podium-position-${record.position}`}
                        key={record.id || record.driver_id || record.constructor_id || record.position}
                        style={{ '--team-color': color }}
                    >
                        <span className="podium-rank">{record.position}</span>
                        <strong>{record.name || record.Name}</strong>
                        <span>{record.points ?? 0} points</span>
                    </article>
                );
            })}
        </div>
    );
}

function StandingsTable({ rows, kind, constructors }) {
    const isDriver = kind === 'driver';

    return (
        <div className="standings-table-wrap">
            <table className="standings-table">
                <thead>
                    <tr>
                        <th>Pos</th>
                        <th>{isDriver ? 'Driver' : 'Constructor'}</th>
                        {isDriver && <th>Team (season)</th>}
                        <th>Wins</th>
                        <th>Points</th>
                    </tr>
                </thead>
                <tbody>
                    {rows.map((row, index) => {
                        const name = row.name || row.Name || row.driver_name || row.constructor_name || 'Unknown';
                        const teamLabel = isDriver ? getDriverTeamLabel(row) : '';
                        const teamColorSource = isDriver
                            ? getDriverTeamColorSource(row)
                            : (constructors.get(String(row.constructor_id || row.id || row.name || '').toLowerCase()) || row);
                        const color = getTeamColor(teamColorSource || name);
                        const key = row.constructor_id || row.driver_id || row.id || `${name}-${index}`;
                        const stintTitle = Array.isArray(row.team_history)
                            ? row.team_history.map((stint) => {
                                const label = stint.constructor_name || stint.constructor_id || 'Unknown';
                                return `${label} (Rounds ${stint.from_round}-${stint.to_round})`;
                            }).join('; ')
                            : '';

                        return (
                            <tr key={key} style={{ '--team-color': color }}>
                                <td><span className={`rank-pill rank-${row.position}`}>{row.position || index + 1}</span></td>
                                <td className="standing-name">{name}</td>
                                {isDriver && (
                                    <td>
                                        <span className="team-name-chip" title={stintTitle || undefined}>
                                            <i />
                                            {teamLabel || 'Not recorded'}
                                        </span>
                                    </td>
                                )}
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
    const [teams, setTeams] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let active = true;
        setLoading(true);
        setError('');

        Promise.all([
            GetDriverStandings(year),
            GetTeamStandings(year),
            getTeams(),
        ])
            .then(([driverData, teamData, teamProfiles]) => {
                if (!Array.isArray(driverData) || !Array.isArray(teamData)) {
                    throw new Error('Unexpected standings API response.');
                }
                if (!active) return;
                setDriverStandings(driverData);
                setTeamStandings(teamData);
                setTeams(Array.isArray(teamProfiles) ? teamProfiles : []);
            })
            .catch((err) => {
                if (active) {
                    setError(err.message || 'Unable to load standings.');
                    setDriverStandings([]);
                    setTeamStandings([]);
                }
            })
            .finally(() => {
                if (active) setLoading(false);
            });

        return () => { active = false; };
    }, [year]);

    const constructors = useMemo(() => {
        const map = new Map();
        teams.forEach((team) => {
            const color = getTeamColor(team);
            [team.id, team.constructor_id, team.constructorId, team.name]
                .filter(Boolean)
                .forEach((key) => map.set(String(key).toLowerCase(), { ...team, teamColor: color }));
        });
        return map;
    }, [teams]);

    const enrichedTeams = teamStandings.map((team) => {
        const reference = constructors.get(
            String(team.constructor_id || team.id || team.name || '').toLowerCase()
        ) || team;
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
                        {['2026', '2025', '2024', '2023', '2022', '2021', '2020'].map((item) => (
                            <option key={item}>{item}</option>
                        ))}
                    </select>
                </label>
            </header>

            {loading && <p className="page-status">Loading championship data...</p>}
            {error && <p className="page-error" role="alert">{error}</p>}

            {!loading && !error && (
                <>
                    <section className="leaderboard-section">
                        <div className="leaderboard-section-heading">
                            <div><p className="eyebrow">INDIVIDUAL CHAMPIONSHIP</p><h2>Driver standings</h2></div>
                            <span>{driverStandings.length} drivers</span>
                        </div>
                        <Podium records={driverStandings.slice(0, 3)} type="drivers" />
                        {driverStandings.length
                            ? <StandingsTable rows={driverStandings} kind="driver" constructors={constructors} />
                            : <p className="page-status">No driver standings available for {year}.</p>}
                    </section>

                    <section className="leaderboard-section">
                        <div className="leaderboard-section-heading">
                            <div><p className="eyebrow">CONSTRUCTOR CHAMPIONSHIP</p><h2>Team standings</h2></div>
                            <span>{teamStandings.length} teams</span>
                        </div>
                        <Podium records={enrichedTeams.slice(0, 3)} type="teams" />
                        {enrichedTeams.length
                            ? <StandingsTable rows={enrichedTeams} kind="team" constructors={constructors} />
                            : <p className="page-status">No constructor standings available for {year}.</p>}
                    </section>
                </>
            )}
        </main>
    );
}
