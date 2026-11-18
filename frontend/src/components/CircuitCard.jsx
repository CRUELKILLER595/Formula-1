import {Link} from "react-router-dom"

function CircuitCard({circuit}){
    const url =
`http://127.0.0.1:5000${circuit.imageUrl.trim()}`

    return(
      <Link
to={`/circuits/${circuit.id}`}
className="circuit-link"
>

<div className="circuit-card">

<img

src={url}

alt={circuit.name}

onError={(e)=>{

console.log(

"FAILED",

circuit.name,

url

)

}}

></img>

<div className="circuit-info">

<h2>

{circuit.name}

</h2>

<p>
 

</p>

</div>

</div>

</Link>

)

    
}
 export default CircuitCard;