import "./Drivers.css"

import DriverCard
from "../components/DriverCard"
import{
    getDrivers
}from "../services/api"
import{
    useEffect,
    useState
}from "react"

function Drivers(){
const [search, setSearch] = useState("");
const[
drivers,
setDrivers

]

=

useState([])

useEffect(()=>{

getDrivers()

.then((data)=>{
    console.log(data)

setDrivers(data)

})


.catch((error)=>{
console.error("Error fetching drivers:", error)
})
},[])

return(

<div
className="drivers"
>

<h1>

Drivers

</h1>

<p
className="subtitle"
>
<input
type="text"
placeholder="Search drivers"
className="search-bar"
value={search}
onChange={(e)=> setSearch(e.target.value)}

/>
Explore Formula One legends

</p>

<div
className="driver-grid"
>

{

drivers.
filter(driver=>
    driver.name.toLowerCase().includes(search.toLowerCase())
)
.map(

driver=>(

<DriverCard

key={driver.id}

driver={driver}

/>

)

)

}

</div>

</div>
)

}
export default Drivers