import "./Schedule.css";
import { useEffect, useState } from "react";
import { getSchedule } from "../services/api";

function Schedule() {
    const [schedule, setSchedule] = useState([]);
    const [year, setYear] = useState("2026");

    useEffect(() => {
        const fetchSchedule = async () => {
            const data = await getSchedule(year);
            setSchedule(data);
        };

        fetchSchedule();
    }, [year]);

    return (
        <div className="schedule-page">
            <h1>Race Schedule</h1>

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

            <div className="schedule-list">
                {schedule.map((race) => (
                    <div key={race.round} className="race-card">
                        <h2>{race.grand_prix}</h2>
                        <p>{race.official_name}</p>
                        <p>{race.session1}</p>
                        <p>{race.session1_date}</p>
                        <p>{race.session2}</p>
                        <p>{race.session2_date}</p>
                        <p>{race.session3}</p>
                        <p>{race.session3_date}</p>
                        <p>{race.session4}</p>
                        <p>{race.session4_date}</p>
                        <p>{race.session5}</p>
                        <p>{race.session5_date}</p>
                    </div>
                ))}
            </div>
        </div>
    );
}

export default Schedule;