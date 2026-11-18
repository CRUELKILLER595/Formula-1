import{
    LineChart,
    Line,
    XAxis,
    YAxis,
    Tooltip,
    ResponsiveContainer,
    CartesianGrid


}from "recharts"
function Elochart(
    {history}
){
const data=
Object.entries(
    history
).map(
    ([year,elo])=>({
        year,
        elo
    })
)
return(
    <div className="Graph"
    >
        <ResponsiveContainer
        width="100%"
        height={400 }
        >
        <LineChart
        data={data}
        >
<CartesianGrid/>
<XAxis
data="year"
/>
<YAxis/>
<Tooltip/>
<Line
type="monotone"
dataKey="elo"
stroke="Red"
strokeWidth={5}
/>
        
    </LineChart>
        </ResponsiveContainer>
    </div>
)
}export default Elochart