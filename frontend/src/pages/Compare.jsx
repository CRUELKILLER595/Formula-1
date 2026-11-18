import "./Compare.css";

import { useState, useEffect } from "react";

import {
    getDrivers,
    getTeams,
    compareDrivers,
    compareTeams
} from "../services/api";

function Compare() {

    const [compareType, setCompareType] = useState("drivers");

    const [drivers, setDrivers] = useState([]);
    const [teams, setTeams] = useState([]);

    const [first, setFirst] = useState("");
    const [second, setSecond] = useState("");

    const [comparison, setComparison] = useState(null);

    useEffect(() => {

        getDrivers().then(setDrivers);

        getTeams().then(setTeams);

    }, []);

    async function handleCompare() {

        if (!first || !second) {
            alert("Please select both entries.");
            return;
        }

        if (first === second) {
            alert("Please select two different entries.");
            return;
        }

        try {

            let data;

            if (compareType === "drivers") {

                data = await compareDrivers(first, second);

            } else {

                data = await compareTeams(first, second);

            }

            setComparison(data);

        } catch (err) {

            console.error(err);
            alert("Comparison failed.");

        }

    }

    return (

        <div className="compare">

            <h1>Compare</h1>

            <div className="compare-tabs">

                <button
                    className={compareType === "drivers" ? "active-tab" : ""}
                    onClick={() => {

                        setCompareType("drivers");
                        setFirst("");
                        setSecond("");
                        setComparison(null);

                    }}
                >
                    Drivers
                </button>

                <button
                    className={compareType === "teams" ? "active-tab" : ""}
                    onClick={() => {

                        setCompareType("teams");
                        setFirst("");
                        setSecond("");
                        setComparison(null);

                    }}
                >
                    Constructors
                </button>

            </div>

            <div className="compare-selectors">

                <select
                    value={first}
                    onChange={(e) => setFirst(e.target.value)}
                >

                    <option value="">
                        Select {compareType === "drivers" ? "Driver" : "Constructor"}
                    </option>

                    {(compareType === "drivers" ? drivers : teams).map(item => (

                        <option
                            key={item.id}
                            value={item.id}
                        >
                            {item.name}
                        </option>

                    ))}

                </select>

                <h2>VS</h2>

                <select
                    value={second}
                    onChange={(e) => setSecond(e.target.value)}
                >

                    <option value="">
                        Select {compareType === "drivers" ? "Driver" : "Constructor"}
                    </option>

                    {(compareType === "drivers" ? drivers : teams).map(item => (

                        <option
                            key={item.id}
                            value={item.id}
                            disabled={item.id === first}
                        >
                            {item.name}
                        </option>

                    ))}

                </select>

            </div>

            <button
                className="compare-button"
                onClick={handleCompare}
            >
                Compare
            </button>

            {comparison && (

                <div className="comparison-result">

                    <h2>Comparison Result</h2>

                    <pre>

                        {JSON.stringify(comparison, null, 2)}

                    </pre>

                </div>

            )}

        </div>

    );

}

export default Compare;