import { Link } from "react-router-dom"

function DriverCard({ driver }) {

const url =
`http://127.0.0.1:5000${driver.imageurl.trim()}`

console.log(
driver.name,
url
)

return(

<Link
to={`/drivers/${driver.id}`}
className="driver-link"
>

<div className="driver-card">

<img

src={url}

alt={driver.name}

onError={(e)=>{

console.log(

"FAILED",

driver.name,

url

)

}}

></img>

<div className="driver-info">

<h2>

{driver.name}

</h2>

<p>

{driver.team}

</p>

</div>

</div>

</Link>

)

}

export default DriverCard