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

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");


    useEffect(() => {

        let active = true;

        async function fetchStandings() {

            setLoading(true);
            setError("");

            try {

                const [
                    driverData,
                    teamData
                ] = await Promise.all([

                    GetDriverStandings(year),

                    GetTeamStandings(year)

                ]);

                if (
                    !Array.isArray(driverData) ||
                    !Array.isArray(teamData)
                ) {
                    throw new Error(
                        "Unexpected standings API response."
                    );
                }

                if (active) {

                    setDriverStandings(driverData);
                    setTeamStandings(teamData);

                }

            } catch (err) {

                if (active) {

                    setError(
                        err.message ||
                        "Unable to load standings."
                    );

                    setDriverStandings([]);
                    setTeamStandings([]);

                }

            } finally {

                if (active) {
                    setLoading(false);
                }

            }

        }

        fetchStandings();

        return () => {
            active = false;
        };

    }, [year]);


    return (

        <div className="standings-page">

            <h1>Formula 1 Standings</h1>

            <select
                className="year-select"
                value={year}
                onChange={(event) => setYear(event.target.value)}
            >
                <option value="2026">2026</option>
                <option value="2025">2025</option>
                <option value="2024">2024</option>
                <option value="2023">2023</option>
                <option value="2022">2022</option>
            </select>


            {loading && <p>Loading standings...</p>}

            {error && <p role="alert">{error}</p>}


            {!loading && !error && (

                <>

                    <h2>Driver Standings</h2>

                    {driverStandings.length === 0 ? (

                        <p>
                            No driver standings available for {year}.
                        </p>

                    ) : (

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

                                    <tr
                                        key={
                                            driver.driver_id ||
                                            driver.id
                                        }
                                    >

                                        <td>{driver.position}</td>

                                        <td>
                                            {driver.name || driver.Name}
                                        </td>

                                        <td>{driver.nationality}</td>

                                        <td>{driver.wins ?? 0}</td>

                                        <td>{driver.points ?? 0}</td>

                                    </tr>

                                ))}

                            </tbody>

                        </table>

                    )}


                    <h2>Constructor Standings</h2>

                    {teamStandings.length === 0 ? (

                        <p>
                            No constructor standings available for {year}.
                        </p>

                    ) : (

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

                                    <tr
                                        key={
                                            team.constructor_id ||
                                            team.Constructor_id ||
                                            team.id
                                        }
                                    >

                                        <td>{team.position}</td>

                                        <td>
                                            {team.name || team.Name}
                                        </td>

                                        <td>{team.nationality}</td>

                                        <td>{team.wins ?? 0}</td>

                                        <td>{team.points ?? 0}</td>

                                    </tr>

                                ))}

                            </tbody>

                        </table>

                    )}

                </>

            )}

        </div>

    );

}


export default Standings;