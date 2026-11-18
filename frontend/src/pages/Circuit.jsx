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
getCircuit
}
from "../services/api"
 
function Circuit(){
  const { id }=
   useParams()
   
   const[
   circuit,
   setCircuit
   ]=
   useState(null)
   
   useEffect(()=>{
   
   getCircuit(id)
   
   .then(
   
   setCircuit
   
   )
   
   },[id])
   
   if(!circuit){
   
   return(
   
   <h1>
   
   Loading...
   
   </h1>
   
   )
   
   }
   
   const url=
   
   `http://127.0.0.1:5000${circuit.imageUrl.trim()}`
   
   return(
   
   <div className="circuit-page">
   
   <img
   
   src={url}
   
   className="circuit-image"
   
   alt={Circuit.name}
   
   />
   
   <div className="circuit-content">
   
   <h1>
   
   {circuit.name}
   
   </h1>
   <h2>
      {circuit.summary}
   </h2>
   <h2>
   
   Location:
   {circuit.location}
   
   </h2>
   
   <h2>
   
   Current Champion:
   {circuit.currentChampion}
   
   </h2>
   
   <h2>
   
   Most Wins:
   {circuit.mostWinsDriver}
   
   </h2>
   
   <h2>
   
   Length:
   {circuit.length}
   
   </h2>
   
   
   </div>
   
   </div>
   
   )
   
}export default Circuit;