import { Link } from "react-router-dom";
import { resolveAssetUrl } from "../services/api";

function DriverCard({ driver }) {
    const driverId = driver?.id || driver?.code || driver?.driver_id || driver?.driverId;
    const image = resolveAssetUrl(driver?.imageurl || driver?.imageUrl);

    if (!driver || !driverId) {
        return (
            <article className="driver-card">
                <div className="driver-info">
                    <h2>{driver?.name || "Driver information unavailable"}</h2>
                    <p>{driver?.team || ""}</p>
                </div>
            </article>
        );
    }

    return (
        <Link to={`/drivers/${encodeURIComponent(driverId)}`} className="driver-link">
            <div className="driver-card">
                {image && (
                    <img
                        src={image}
                        alt={driver.name || "Formula One driver"}
                        onError={(event) => {
                            event.currentTarget.style.display = "none";
                        }}
                    />
                )}
                <div className="driver-info">
                    <h2>{driver.name || "Unknown driver"}</h2>
                    <p>{driver.team || "Team information unavailable"}</p>
                </div>
            </div>
        </Link>
    );
}

export default DriverCard;
