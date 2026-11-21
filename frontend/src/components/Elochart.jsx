
import {
    LineChart,
    Line,
    XAxis,
    YAxis,
    Tooltip,
    ResponsiveContainer,
    CartesianGrid
} from "recharts";

function Elochart({ history = {} }) {
    const data = Object.entries(history || {})
        .map(([year, elo]) => ({
            year: String(year),
            elo: Number(elo)
        }))
        .filter(item => Number.isFinite(item.elo))
        .sort((a, b) => Number(a.year) - Number(b.year));

    if (data.length === 0) {
        return <p>ELO history is not available yet.</p>;
    }

    return (
        <div className="Graph">
            <ResponsiveContainer width="100%" height="100%">
                <LineChart
                    data={data}
                    margin={{
                        top: 25,
                        right: 35,
                        left: 25,
                        bottom: 25
                    }}
                >
                    <CartesianGrid
                        strokeDasharray="4 4"
                        stroke="#444"
                    />

                    <XAxis
                        dataKey="year"
                        interval={0}
                        tick={{ fill: "#aaa", fontSize: 14 }}
                        axisLine={{ stroke: "#666" }}
                        tickLine={{ stroke: "#666" }}
                    />

                    <YAxis
                        domain={["auto", "auto"]}
                        width={65}
                        tick={{ fill: "#aaa", fontSize: 14 }}
                        axisLine={{ stroke: "#666" }}
                    />

                    <Tooltip
                        contentStyle={{
                            backgroundColor: "#101820",
                            border: "1px solid #e10600",
                            borderRadius: "10px",
                            color: "#fff"
                        }}
                        formatter={(value) => [
                            Number(value).toFixed(2),
                            "ELO Rating"
                        ]}
                        labelFormatter={(label) => `Year: ${label}`}
                    />

                    <Line
                        type="monotone"
                        dataKey="elo"
                        stroke="#e10600"
                        strokeWidth={4}
                        dot={{
                            r: 5,
                            fill: "#e10600",
                            stroke: "#fff",
                            strokeWidth: 1
                        }}
                        activeDot={{ r: 8 }}
                    />
                </LineChart>
            </ResponsiveContainer>
        </div>
    );
}

export default Elochart;

