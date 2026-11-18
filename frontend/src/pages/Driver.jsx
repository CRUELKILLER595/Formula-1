import "./Driver.css"
import Elochart from "../components/Elochart"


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
getDriver
}
from "../services/api"




function Driver(){

const { id }=
useParams()
  const [driver, setDriver] = useState(null);
   

    useEffect(() => {

        getDriver(id).then(setDriver);

    

    }, [id]);


if(!driver){

return(

<h1>

Loading...

</h1>

)

}

const url=

`http://127.0.0.1:5000${driver.imageurl.trim()}`

return(
<>
<div className="driver-page">

    <img
        src={url}
        className="driver-image"
        alt={driver.name}
    />

    <div className="driver-content">

        <h1>{driver.name}</h1>

        <div className="driver-summary">

            <h2>About</h2>

            <p>{driver.summary}</p>

        </div>

        <div className="driver-stats">

            <h3>Country</h3>
            <p>{driver.nationality}</p>

            <h3>Team</h3>
            <p>{driver.team}</p>

            <h3>Championships</h3>
            <p>{driver.championships}</p>

            <h3>Podiums</h3>
            <p>{driver.podiums}</p>

            <h3>ELO Rating</h3>
            <p>{driver.elo}</p>

        </div>

    </div>

</div>

<div className="graph-section">

    <h2>ELO History</h2>

    <Elochart history={driver.elo_history} />

</div>
</>

)

}

export default Driver