import { Link } from "react-router-dom";

function TeamCard({ team }) {

    const url = `http://127.0.0.1:5000${team.logoUrl.trim()}`;

    return (

        <Link
            to={`/teams/${team.id}`}
            className="team-link"
        >

            <div className="team-card">

                <img
                    src={url}
                    alt={team.name}
                />

                <div className="team-info">

                    <h2>{team.name}</h2>

                </div>

            </div>

        </Link>

    );

}

export default TeamCard;
