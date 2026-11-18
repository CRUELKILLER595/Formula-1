import "./Teams.css"
import TeamCard from "../components/TeamCard"
import { getTeams } from "../services/api"

import {
  useState,
  useEffect
} from "react"

function Teams() {

  const [teams, setTeams] = useState([])

  useEffect(() => {
    getTeams()
      .then((data) => {

        console.log("API RESPONSE:", data)

        setTeams(
          Array.isArray(data)
            ? data
            : data.teams || []
        )

      })
      .catch((error) => {
        console.error("Error fetching teams:", error)
      })
  }, [])

  return (
    <div className="teams">

      <h1>Teams</h1>

      <p className="subtitle">
        Formula One teams
      </p>

      <div className="teams-grid">

        {teams.length > 0 ? (
          teams.map((team) => (
            <TeamCard
              key={team.id}
              team={team}
            />
          ))
        ) : (
          <p>Loading teams...</p>
        )}

      </div>

    </div>
  )
}

export default Teams