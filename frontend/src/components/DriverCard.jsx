import { Link } from 'react-router-dom';
import { resolveAssetUrl } from '../services/api';
import { getTeamColor } from '../utils/teamColors';

export default function DriverCard({ driver }) {
    const driverId = driver?.id || driver?.code || driver?.driver_id || driver?.driverId;
    const image = resolveAssetUrl(driver?.imageurl || driver?.imageUrl);
    const color = getTeamColor(driver?.team);
    const content = (
        <article className="driver-card" style={{ '--team-color': color }}>
            {image && <img src={image} alt={driver?.name || 'Formula One driver'} loading="lazy" onError={(event) => { event.currentTarget.style.display = 'none'; }} />}
            <div className="driver-info">
                <h2>{driver?.name || 'Unknown driver'}</h2>
                <p><span className="team-color-dot" />{driver?.team || 'Team information unavailable'}</p>
            </div>
        </article>
    );
    return driverId ? <Link to={`/drivers/${encodeURIComponent(driverId)}`} className="driver-link">{content}</Link> : content;
}
