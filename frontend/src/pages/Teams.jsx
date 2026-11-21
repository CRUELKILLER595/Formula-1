import "./Teams.css";
import TeamCard from "../components/TeamCard";
import { getTeams } from "../services/api";
import { useEffect, useState } from "react";

function Teams() {
    const [teams, setTeams] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;

        getTeams()
            .then((data) => {
                if (!cancelled) setTeams(Array.isArray(data) ? data : []);
            })
            .catch((err) => {
                if (!cancelled) setError(err.message || "Unable to load teams.");
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => { cancelled = true; };
    }, []);

    return (
        <div className="teams">
            <h1>Teams</h1>
            <p className="subtitle">Formula One teams</p>

            {loading && <p className="page-status">Loading teams...</p>}
            {error && <p className="page-error" role="alert">{error}</p>}
            {!loading && !error && teams.length === 0 && (
                <p className="page-status">No teams are available.</p>
            )}

            <div className="teams-grid">
                {teams.map((team, index) => (
                    <TeamCard
                        key={team.id || team.constructor_id || team.name || index}
                        team={team}
                    />
                ))}
            </div>
        </div>
    );
}

export default Teams;
