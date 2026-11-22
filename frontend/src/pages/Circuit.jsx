import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { getCircuit } from '../services/api';
import './Circuit.css';

const configuredApiBase = import.meta.env.VITE_API_BASE_URL;
const API_BASE = (
    configuredApiBase !== undefined
        ? configuredApiBase
        : (import.meta.env.DEV ? 'http://127.0.0.1:5000' : '')
).replace(/\/$/, '');

function formatValue(value, fallback = 'Not available') {
    if (value === null || value === undefined || value === '') return fallback;
    return value;
}

function Circuit() {
    const { id } = useParams();
    const [circuit, setCircuit] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');

    useEffect(() => {
        let cancelled = false;

        async function loadCircuit() {
            setLoading(true);
            setError('');
            setCircuit(null);

            try {
                const data = await getCircuit(id);
                if (!cancelled) setCircuit(data);
            } catch (err) {
                if (!cancelled) {
                    setError(err?.message || 'Unable to load this circuit. Please try again.');
                }
            } finally {
                if (!cancelled) setLoading(false);
            }
        }

        loadCircuit();
        return () => {
            cancelled = true;
        };
    }, [id]);

    const imageUrl = useMemo(() => {
        const rawImagePath = circuit?.imageUrl?.trim();
        if (!rawImagePath) return '';
        if (/^https?:\/\//i.test(rawImagePath)) return rawImagePath;
        return `${API_BASE}${rawImagePath.startsWith('/') ? '' : '/'}${rawImagePath}`;
    }, [circuit]);

    if (loading) {
        return (
            <main className="circuit-state-page">
                <div className="circuit-state-card" role="status">Loading circuit details...</div>
            </main>
        );
    }

    if (error || !circuit) {
        return (
            <main className="circuit-state-page">
                <div className="circuit-state-card" role="alert">
                    <h1>Unable to load circuit</h1>
                    <p>{error || 'The requested circuit could not be found.'}</p>
                    <Link to="/circuits" className="circuit-back-link">Back to circuits</Link>
                </div>
            </main>
        );
    }

    const facts = [
        ['Location', circuit.location],
        ['Country', circuit.country],
        ['First Grand Prix', circuit.firstGrandPrix],
        ['Length', circuit.length],
        ['Turns', circuit.turns],
        ['Race laps', circuit.laps],
        ['Race distance', circuit.raceDistance],
        ['Lap record', circuit.lapRecord],
        ['Current champion', circuit.currentChampion],
        ['Most wins', circuit.mostWinsDriver],
    ].filter(([, value]) => value !== null && value !== undefined && value !== '');

    return (
        <main className="circuit-detail-page">
            <Link to="/circuits" className="circuit-back-link">
                <span aria-hidden="true">←</span> All circuits
            </Link>

            <section className="circuit-hero" aria-labelledby="circuit-title">
                <div className="circuit-visual-column">
                    <div className="circuit-image-frame">
                        {imageUrl ? (
                            <img
                                src={imageUrl}
                                className="circuit-detail-image"
                                alt={`${circuit.name} circuit layout`}
                                onError={(event) => {
                                    event.currentTarget.style.display = 'none';
                                    event.currentTarget.parentElement.classList.add('image-unavailable');
                                }}
                            />
                        ) : (
                            <div className="circuit-image-placeholder">Circuit layout unavailable</div>
                        )}
                        <span className="circuit-image-caption">TRACK LAYOUT</span>
                    </div>
                </div>

                <div className="circuit-information">
                    <p className="circuit-eyebrow">FORMULA 1 CIRCUIT GUIDE</p>
                    <h1 id="circuit-title" className="circuit-title">{circuit.name}</h1>
                    {circuit.summary ? (
                        <p className="circuit-summary">{circuit.summary}</p>
                    ) : (
                        <p className="circuit-summary circuit-muted">Circuit overview is not available yet.</p>
                    )}

                    <div className="circuit-facts" aria-label="Circuit information">
                        {facts.map(([label, value]) => (
                            <div className="circuit-fact" key={label}>
                                <span className="circuit-fact-label">{label}</span>
                                <span className="circuit-fact-value">{formatValue(value)}</span>
                            </div>
                        ))}
                    </div>
                </div>
            </section>
        </main>
    );
}

export default Circuit;
