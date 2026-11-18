import {Link} from "react-router-dom"
function Navbar(){

return(

<nav className="top-strip">

<div className="tabs">


    <Link to="/">
    <span>Home
</span>
</Link>
<Link to="/drivers">
<span>Drivers
</span>
</Link>


 <Link to="/teams">
<span>Teams
</span>
</Link>
<Link to="/circuits">   
<span>Circuits
</span>
</Link>
 <Link to="/compare">
<span>Compare  
</span>
</Link>
  <Link to="/schedule">
<span>Schedule
  
</span>
</Link>
<Link to="/standings">
<span>Standings
</span>
</Link>
<Link to="/news">
<span>News

</span>
</Link>
</div>

</nav>

)

}

export default Navbar