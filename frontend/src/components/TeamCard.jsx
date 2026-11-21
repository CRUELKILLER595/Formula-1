import { Link } from "react-router-dom";
import { resolveAssetUrl } from "../services/api";

function TeamCard({ team }) {
    const teamId = team?.id || team?.constructor_id || team?.constructorId ||
        team?.team_id || team?.teamId;
    const image = resolveAssetUrl(team?.logoUrl || team?.imageUrl || team?.imageurl);

    const content = (
        <div className="team-card">
            {image && (
                <img
                    src={image}
                    alt={team?.name || "Formula One team"}
                    onError={(event) => {
                        event.currentTarget.style.display = "none";
                    }}
                />
            )}
            <div className="team-info">
                <h2>{team?.name || "Unknown team"}</h2>
            </div>
        </div>
    );

    return teamId
        ? <Link to={`/teams/${encodeURIComponent(teamId)}`} className="team-link">{content}</Link>
        : content;
}

export default TeamCard;
