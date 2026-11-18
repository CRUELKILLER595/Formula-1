import "./Standings.css";
import { useEffect, useState } from "react";
import {
    GetDriverStandings,
    GetTeamStandings
} from "../services/api";

function Standings() {
    const [year, setYear] = useState("2026");
    const [driverStandings, setDriverStandings] = useState([]);
    const [teamStandings, setTeamStandings] = useState([]);

    useEffect(() => {
        const fetchStandings = async () => {
            try {
                const driverData = await GetDriverStandings(year);
                const teamData = await GetTeamStandings(year);

                setDriverStandings(driverData);
                setTeamStandings(teamData);
            } catch (error) {
                console.error("Error fetching standings:", error);
            }
        };

        fetchStandings();
    }, [year]);

    return (
        <div className="standings-page">

            <h1>Formula 1 Standings</h1>

            <select
                className="year-select"
                value={year}
                onChange={(e) => setYear(e.target.value)}
            >
                <option value="2026">2026</option>
                <option value="2025">2025</option>
                <option value="2024">2024</option>
                <option value="2023">2023</option>
                <option value="2022">2022</option>
            </select>

            <h2>Driver Standings</h2>

            <table className="standings-table">
                <thead>
                    <tr>
                        <th>Pos</th>
                        <th>Driver</th>
                        <th>Nationality</th>
                        <th>Wins</th>
                        <th>Points</th>
                    </tr>
                </thead>

                <tbody>
                    {driverStandings.map((driver) => (
                        <tr key={driver.driver_id}>
                            <td>{driver.position}</td>
                            <td>{driver.name}</td>
                            <td>{driver.nationality}</td>
                            <td>{driver.wins}</td>
                            <td>{driver.points}</td>
                        </tr>
                    ))}
                </tbody>
            </table>

            <h2>Constructor Standings</h2>

            <table className="standings-table">
                <thead>
                    <tr>
                        <th>Pos</th>
                        <th>Constructor</th>
                        <th>Nationality</th>
                        <th>Wins</th>
                        <th>Points</th>
                    </tr>
                </thead>

                <tbody>
                    {teamStandings.map((team) => (
                        <tr key={team.constructor_id}>
                            <td>{team.position}</td>
                            <td>{team.Name}</td>
                            <td>{team.nationality}</td>
                            <td>{team.wins}</td>
                            <td>{team.points}</td>
                        </tr>
                    ))}
                </tbody>
            </table>

        </div>
    );
}

export default Standings;