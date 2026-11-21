import "./Team.css";
import { useParams } from "react-router-dom";
import { useEffect, useState } from "react";
import { getTeam, resolveAssetUrl } from "../services/api";

function Team() {
    const { id } = useParams();
    const [team, setTeam] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;
        setLoading(true);
        setError("");
        setTeam(null);

        getTeam(id)
            .then((data) => {
                if (!cancelled) {
                    if (!data) throw new Error("Team record was not found.");
                    setTeam(data);
                }
            })
            .catch((err) => {
                if (!cancelled) setError(err.message || "Unable to load this team.");
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => { cancelled = true; };
    }, [id]);

    if (loading) return <p className="page-status">Loading team...</p>;
    if (error) return <p className="page-error" role="alert">{error}</p>;
    if (!team) return <p className="page-status">Team information is unavailable.</p>;

    const image = resolveAssetUrl(team.carImageUrl || team.imageUrl || team.logoUrl);
    const currentDrivers = Array.isArray(team.currentDrivers) ? team.currentDrivers : [];

    return (
        <div className="team-page">
            {image && (
                <img
                    src={image}
                    className="team-image"
                    alt={team.name || "Formula One team"}
                    onError={(event) => { event.currentTarget.style.display = "none"; }}
                />
            )}

            <div className="team-content">
                <h1>{team.name || "Team profile"}</h1>
                <p className="team-summary">{team.summary || "No team summary is available."}</p>

                <div className="team-stats">
                    <h3>Country</h3>
                    <p>{team.nationality || "Not available"}</p>

                    <h3>Motto</h3>
                    <p>{team.slogan || "Not available"}</p>

                    <h3>Formation year</h3>
                    <p>{team.formationYear ?? "Not available"}</p>

                    <h3>Joined F1</h3>
                    <p>{team.joinedF1 ?? "Not available"}</p>

                    <h3>Current drivers</h3>
                    {currentDrivers.length ? (
                        <ul>
                            {currentDrivers.map((driver, index) => (
                                <li key={`${driver}-${index}`}>{driver}</li>
                            ))}
                        </ul>
                    ) : (
                        <p>Driver information is not available.</p>
                    )}
                </div>
            </div>
        </div>
    );
}

export default Team;
