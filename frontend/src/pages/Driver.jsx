import "./Driver.css";
import { useParams } from "react-router-dom";
import { useEffect, useState } from "react";
import { getDriver, resolveAssetUrl } from "../services/api";
import Elochart from "../components/Elochart";

function Driver() {
    const { id } = useParams();
    const [driver, setDriver] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;
        setLoading(true);
        setError("");
        setDriver(null);

        getDriver(id)
            .then((data) => {
                if (!cancelled) {
                    if (!data) throw new Error("Driver record was not found.");
                    setDriver(data);
                }
            })
            .catch((err) => {
                if (!cancelled) setError(err.message || "Unable to load this driver.");
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => { cancelled = true; };
    }, [id]);

    if (loading) return <p className="page-status">Loading driver...</p>;
    if (error) return <p className="page-error" role="alert">{error}</p>;
    if (!driver) return <p className="page-status">Driver information is unavailable.</p>;

    const image = resolveAssetUrl(driver.imageurl || driver.imageUrl);

    return (
        <>
            <div className="driver-page">
                {image && (
                    <img
                        src={image}
                        className="driver-image"
                        alt={driver.name || "Formula One driver"}
                        onError={(event) => { event.currentTarget.style.display = "none"; }}
                    />
                )}

                <div className="driver-content">
                    <h1>{driver.name || "Driver profile"}</h1>

                    <div className="driver-summary">
                        <h2>About</h2>
                        <p>{driver.summary || "No biography is available for this driver."}</p>
                    </div>

                    <div className="driver-stats">
                        <h3>Country</h3>
                        <p>{driver.nationality || "Not available"}</p>

                        <h3>Team</h3>
                        <p>{driver.team || "Not available"}</p>

                        <h3>Championships</h3>
                        <p>{driver.championships ?? "Not available"}</p>

                        <h3>Podiums</h3>
                        <p>{driver.podiums ?? "Not available"}</p>

                        <h3>ELO Rating</h3>
                        <p>{driver.elo ?? "Not available"}</p>
                    </div>
                </div>
            </div>

            <div className="graph-section">
                <h2>ELO History</h2>
                <Elochart history={driver.elo_history || {}} />
            </div>
        </>
    );
}

export default Driver;
