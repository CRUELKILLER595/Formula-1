import { useEffect, useMemo, useState } from 'react';
import './Compare.css';
import { compareDrivers, compareTeams, getDrivers, getTeams, resolveAssetUrl } from '../services/api';
import { getTeamColor } from '../utils/teamColors';

function EntityCard({ entity, type, side }) {
    const image = type === 'drivers'
        ? resolveAssetUrl(entity?.imageurl || entity?.imageUrl)
        : resolveAssetUrl(entity?.carImageUrl || entity?.imageUrl || entity?.logoUrl);
    const teamColor = getTeamColor(type === 'drivers' ? entity?.team : entity);
    return (
        <article className="compare-entity-card" style={{ '--team-color': teamColor }}>
            <span className="compare-side-label">{side}</span>
            {image ? <img src={image} alt={entity?.name || 'Selected entity'} onError={(event) => { event.currentTarget.style.display = 'none'; }} /> : <div className="compare-image-placeholder">{(entity?.name || '?').slice(0, 1)}</div>}
            <h3>{entity?.name || 'Unknown'}</h3>
            <p>{type === 'drivers' ? (entity?.team || entity?.nationality || 'Driver') : (entity?.nationality || 'Constructor')}</p>
        </article>
    );
}

function MetricTable({ rows, firstName, secondName }) {
    if (!Array.isArray(rows) || !rows.length) return null;
    return (
        <div className="compare-metric-table-wrap">
            <table className="compare-metric-table">
                <thead><tr><th>Statistic</th><th>{firstName}</th><th>{secondName}</th></tr></thead>
                <tbody>{rows.map((row, index) => {
                    const metric = row.Statistic || row.statistic || row.metric || row.name || `Metric ${index + 1}`;
                    const keys = Object.keys(row).filter((key) => !['Statistic', 'statistic', 'metric', 'name'].includes(key));
                    return <tr key={`${metric}-${index}`}><th>{metric}</th><td>{row[firstName] ?? row[keys[0]] ?? '—'}</td><td>{row[secondName] ?? row[keys[1]] ?? '—'}</td></tr>;
                })}</tbody>
            </table>
        </div>
    );
}

function scalarValue(value) {
    if (Array.isArray(value)) return value.join(', ');
    if (value && typeof value === 'object') return null;
    if (value === null || value === undefined || value === '') return null;
    return String(value);
}

export default function Compare() {
    const [compareType, setCompareType] = useState('drivers');
    const [drivers, setDrivers] = useState([]);
    const [teams, setTeams] = useState([]);
    const [first, setFirst] = useState('');
    const [second, setSecond] = useState('');
    const [comparison, setComparison] = useState(null);
    const [loadingOptions, setLoadingOptions] = useState(true);
    const [loadingComparison, setLoadingComparison] = useState(false);
    const [error, setError] = useState('');

    useEffect(() => {
        let active = true;
        Promise.all([getDrivers(), getTeams()])
            .then(([driverData, teamData]) => {
                if (!active) return;
                setDrivers(Array.isArray(driverData) ? driverData : []);
                setTeams(Array.isArray(teamData) ? teamData : []);
            })
            .catch((err) => { if (active) setError(err.message || 'Unable to load comparison options.'); })
            .finally(() => { if (active) setLoadingOptions(false); });
        return () => { active = false; };
    }, []);

    const options = compareType === 'drivers' ? drivers : teams;
    const firstEntity = useMemo(() => options.find((item) => String(item.id) === first), [options, first]);
    const secondEntity = useMemo(() => options.find((item) => String(item.id) === second), [options, second]);

    function changeType(type) {
        setCompareType(type);
        setFirst('');
        setSecond('');
        setComparison(null);
        setError('');
    }

    async function handleCompare(event) {
        event.preventDefault();
        if (!first || !second) { setError('Select two different entries to compare.'); return; }
        if (first === second) { setError('Choose two different entries.'); return; }
        setLoadingComparison(true);
        setError('');
        setComparison(null);
        try {
            const data = compareType === 'drivers'
                ? await compareDrivers(first, second)
                : await compareTeams(first, second);
            setComparison(data);
        } catch (err) {
            setError(err.message || 'Comparison failed. Please try again.');
        } finally {
            setLoadingComparison(false);
        }
    }

    const firstRecord = comparison?.driver1 || comparison?.team1 || firstEntity;
    const secondRecord = comparison?.driver2 || comparison?.team2 || secondEntity;
    const comparisonRows = comparison?.comparison_df;
    const teamFields = ['nationality', 'formationYear', 'joinedF1', 'championships', 'wins', 'podiums', 'currentDrivers'];
    const teamRows = compareType === 'teams' && comparison ? teamFields.map((key) => ({
        label: key.replace(/([A-Z])/g, ' $1').replace(/^./, (c) => c.toUpperCase()),
        first: scalarValue(firstRecord?.[key]),
        second: scalarValue(secondRecord?.[key]),
    })).filter((row) => row.first !== null || row.second !== null) : [];

    return (
        <main className="compare-page">
            <header className="compare-header">
                <p className="eyebrow">HEAD TO HEAD</p>
                <h1>Compare</h1>
                <p>Put drivers and constructors side by side. Let the numbers tell the story.</p>
            </header>

            <section className="compare-panel">
                <div className="compare-tabs" role="tablist" aria-label="Comparison type">
                    <button type="button" role="tab" aria-selected={compareType === 'drivers'} className={compareType === 'drivers' ? 'active-tab' : ''} onClick={() => changeType('drivers')}>Drivers</button>
                    <button type="button" role="tab" aria-selected={compareType === 'teams'} className={compareType === 'teams' ? 'active-tab' : ''} onClick={() => changeType('teams')}>Constructors</button>
                </div>
                <form onSubmit={handleCompare}>
                    <div className="compare-selectors">
                        <label><span>First {compareType === 'drivers' ? 'driver' : 'constructor'}</span>
                            <select value={first} onChange={(event) => setFirst(event.target.value)} disabled={loadingOptions}>
                                <option value="">Select {compareType === 'drivers' ? 'driver' : 'constructor'}</option>
                                {options.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                            </select>
                        </label>
                        <span className="compare-versus">VS</span>
                        <label><span>Second {compareType === 'drivers' ? 'driver' : 'constructor'}</span>
                            <select value={second} onChange={(event) => setSecond(event.target.value)} disabled={loadingOptions}>
                                <option value="">Select {compareType === 'drivers' ? 'driver' : 'constructor'}</option>
                                {options.map((item) => <option key={item.id} value={item.id} disabled={String(item.id) === first}>{item.name}</option>)}
                            </select>
                        </label>
                    </div>
                    <button className="compare-button" type="submit" disabled={loadingOptions || loadingComparison || !first || !second}>
                        {loadingComparison ? 'Comparing...' : 'Compare now'}
                    </button>
                </form>
            </section>

            {error && <p className="page-error" role="alert">{error}</p>}

            {comparison && firstRecord && secondRecord && (
                <section className="comparison-result">
                    <div className="comparison-result-heading"><p className="eyebrow">THE MATCH-UP</p><h2>Head-to-head breakdown</h2></div>
                    <div className="compare-entity-grid">
                        <EntityCard entity={firstRecord} type={compareType} side="CONTENDER 01" />
                        <div className="compare-vs-divider">VS</div>
                        <EntityCard entity={secondRecord} type={compareType} side="CONTENDER 02" />
                    </div>
                    {compareType === 'drivers' && <MetricTable rows={comparisonRows} firstName={firstRecord.name} secondName={secondRecord.name} />}
                    {compareType === 'teams' && teamRows.length > 0 && (
                        <div className="compare-metric-table-wrap"><table className="compare-metric-table"><thead><tr><th>Statistic</th><th>{firstRecord.name}</th><th>{secondRecord.name}</th></tr></thead><tbody>{teamRows.map((row) => <tr key={row.label}><th>{row.label}</th><td>{row.first || '—'}</td><td>{row.second || '—'}</td></tr>)}</tbody></table></div>
                    )}
                </section>
            )}
        </main>
    );
}
