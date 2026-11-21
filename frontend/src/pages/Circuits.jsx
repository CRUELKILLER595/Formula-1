import "./Circuits.css";
import CircuitCard from "../components/CircuitCard";
import { getCircuits } from "../services/api";
import { useEffect, useState } from "react";

function Circuits() {
    const [search, setSearch] = useState("");
    const [circuits, setCircuits] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;

        getCircuits()
            .then((data) => {
                if (!cancelled) setCircuits(Array.isArray(data) ? data : []);
            })
            .catch((err) => {
                if (!cancelled) setError(err.message || "Unable to load circuits.");
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => { cancelled = true; };
    }, []);

    const filteredCircuits = circuits.filter((circuit) =>
        String(circuit?.name || "").toLowerCase().includes(search.toLowerCase())
    );

    return (
        <div className="circuits">
            <h1>Circuits</h1>
            <p className="subtitle">Explore the Formula One circuit database</p>

            <input
                type="text"
                placeholder="Search circuits"
                className="search-bar"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
            />

            {loading && <p className="page-status">Loading circuits...</p>}
            {error && <p className="page-error" role="alert">{error}</p>}
            {!loading && !error && filteredCircuits.length === 0 && (
                <p className="page-status">No circuits found.</p>
            )}

            <div className="circuit-grid">
                {filteredCircuits.map((circuit, index) => (
                    <CircuitCard
                        key={circuit.id || circuit.circuit_id || circuit.name || index}
                        circuit={circuit}
                    />
                ))}
            </div>
        </div>
    );
}

export default Circuits;
