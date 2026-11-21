import "./Drivers.css";
import DriverCard from "../components/DriverCard";
import { getDrivers } from "../services/api";
import { useEffect, useState } from "react";

function Drivers() {
    const [search, setSearch] = useState("");
    const [drivers, setDrivers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;

        getDrivers()
            .then((data) => {
                if (!cancelled) setDrivers(Array.isArray(data) ? data : []);
            })
            .catch((err) => {
                if (!cancelled) setError(err.message || "Unable to load drivers.");
            })
            .finally(() => {
                if (!cancelled) setLoading(false);
            });

        return () => { cancelled = true; };
    }, []);

    const filteredDrivers = drivers.filter((driver) =>
        String(driver?.name || "").toLowerCase().includes(search.toLowerCase())
    );

    return (
        <div className="drivers">
            <h1>Drivers</h1>
            <p className="subtitle">Explore Formula One legends</p>

            <input
                type="text"
                placeholder="Search drivers"
                className="search-bar"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
            />

            {loading && <p className="page-status">Loading drivers...</p>}
            {error && <p className="page-error" role="alert">{error}</p>}
            {!loading && !error && filteredDrivers.length === 0 && (
                <p className="page-status">No drivers found.</p>
            )}

            <div className="driver-grid">
                {filteredDrivers.map((driver, index) => (
                    <DriverCard
                        key={driver.id || driver.code || driver.driver_id || driver.name || index}
                        driver={driver}
                    />
                ))}
            </div>
        </div>
    );
}

export default Drivers;
