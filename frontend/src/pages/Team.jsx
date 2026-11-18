
   import "./Team.css"

import {
useParams
}
from "react-router-dom"

import {
useState,
useEffect
}
from "react"

import {
getTeam
}
from "../services/api"

function Team(){

const { id }=
useParams()

const[
team,
setTeam
]=
useState(null)

useEffect(()=>{

getTeam(id)

.then(

setTeam

)

},[id])

if(!team){

return(

<h1>

Loading...

</h1>

)

}

const url=

`http://127.0.0.1:5000${team.carImageUrl.trim()}`

return(

<div className="team-page">

<img

src={url}

className="team-image"

alt={team.name}

/>

<div className="team-content">

<h1>

{team.name}

</h1>
<h2>
     {team.summary}
</h2>

<h2>

Country:
{team.nationality}

</h2>

<h2>

Motto:
{team.slogan}

</h2>

<h2>

Formation year:
{team.formationYear}

</h2>

<h2>

Joined F1:
{team.joinedF1}

</h2>

<h2>
   Current Drivers:
   </h2>
   <h2>
<ul>
  {team.currentDrivers.map((driver) => (
    <li key={driver}>{driver}</li>
  ))}
</ul>
</h2>

</div>

</div>

)

}


export default Team;