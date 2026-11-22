import { Link } from 'react-router-dom';
import { resolveAssetUrl } from '../services/api';
import { getTeamColor } from '../utils/teamColors';
import { getTeamNationality } from '../utils/teamMeta';

export default function TeamCard({ team }) {
    const teamName = team?.name || team?.Name || 'Unknown team';
    const teamId = team?.id || team?.constructor_id || team?.constructorId || team?.team_id || team?.teamId;
    const image = resolveAssetUrl(team?.logoUrl || team?.imageUrl || team?.imageurl);
    const color = getTeamColor(team);
    const nationality = getTeamNationality(team);
    const initials = teamName.split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase();

    const content = (
        <article className="team-card" style={{ '--team-color': color }}>
            <div className="team-logo-stage">
                {image ? (
                    <img
                        src={image}
                        alt={`${teamName} logo`}
                        loading="lazy"
                        onError={(event) => {
                            event.currentTarget.style.display = 'none';
                            event.currentTarget.parentElement?.classList.add('logo-failed');
                        }}
                    />
                ) : null}
                <span aria-hidden="true">{initials}</span>
            </div>
            <div className="team-info">
                <h2>{teamName}</h2>
                <p><span className="team-color-dot" />{nationality}</p>
            </div>
        </article>
    );

    return teamId ? <Link to={`/teams/${encodeURIComponent(teamId)}`} className="team-link">{content}</Link> : content;
}
