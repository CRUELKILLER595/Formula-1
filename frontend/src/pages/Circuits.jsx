import "./Circuits.css"

import CircuitCard
from "../components/CircuitCard"
import{
    getCircuits
}from "../services/api"
import{
    useEffect,
    useState
}from "react"
function Circuits() {
    const[search,setSearch]=useState("")
   const[
circuits,
setCircuits

]

=

useState([])

useEffect(()=>{

getCircuits()

.then((data)=>{
    console.log(data)

setCircuits(data)

})


.catch((error)=>{
console.error("Error fetching circuits:", error)
})
},[])

return(

<div
className="circuits"
>

<h1>

Circuits

</h1>

<p
className="subtitle"
>

Circuits

</p>
<input
type="text"
placeholder="Search circuits"
className="search-bar"
value={search}
onChange={(e)=> setSearch(e.target.value)}
/>

<div
className="circuit-grid"
>

{

circuits
.filter(circuit=>
   circuit.name.toLowerCase().includes(search.toLowerCase())
)
.map(

circuit=>(

<CircuitCard

key={circuit.id}

circuit={circuit}

/>

)

)

}

</div>

</div>

)

}export default Circuits;