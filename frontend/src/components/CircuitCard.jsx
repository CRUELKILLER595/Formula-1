import { Link } from "react-router-dom";
import { resolveAssetUrl } from "../services/api";

function CircuitCard({ circuit }) {
    const circuitId = circuit?.id || circuit?.circuit_id || circuit?.circuitId;
    const image = resolveAssetUrl(circuit?.imageUrl || circuit?.imageurl);

    const content = (
        <div className="circuit-card">
            {image && (
                <img
                    src={image}
                    alt={circuit?.name || "Formula One circuit"}
                    onError={(event) => {
                        event.currentTarget.style.display = "none";
                    }}
                />
            )}
            <div className="circuit-info">
                <h2>{circuit?.name || "Unknown circuit"}</h2>
                <p>{circuit?.location || circuit?.country || ""}</p>
            </div>
        </div>
    );

    return circuitId
        ? <Link to={`/circuits/${encodeURIComponent(circuitId)}`} className="circuit-link">{content}</Link>
        : content;
}

export default CircuitCard;
