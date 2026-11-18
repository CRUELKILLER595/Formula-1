import "./App.css"

import Navbar
from "./components/Navbar"

import{
  Routes,
  Route,
  BrowserRouter
}
from "react-router-dom"
import Home from "./pages/Home"
import Drivers from "./pages/Drivers"
import Teams from "./pages/Teams"
import Circuits from "./pages/Circuits"
import Compare from "./pages/Compare"
import Driver from "./pages/Driver"
import Team from "./pages/Team"
import Circuit from "./pages/Circuit"
import Standings from "./pages/Standings"
import News from "./pages/News"
import Schedule from"./pages/Schedule"
import Article from"./pages/Article"
function App(){

return(

<BrowserRouter>

<Navbar/>

<Routes>

<Route path="/" element={<Home/>}/>

<Route path="/drivers" element={<Drivers/>}/>
<Route path="/drivers/:id" element={<Driver/>}/>

<Route path="/teams" element={<Teams/>}/>
<Route path="/teams/:id" element={<Team/>}/>

<Route path="/circuits" element={<Circuits/>}/>
<Route path="/circuits/:id" element={<Circuit/>}/>

<Route path="/compare" element={<Compare/>}/>
<Route path="/standings" element={<Standings/>}/>
<Route path="/news" element={<News/>}/>
<Route path="/schedule" element={<Schedule/>}/>
<Route path="/news/:id" element={<Article/>}/>
<Route path="/compare/drivers/:id1/:id2 "element={<Compare/>}/>

</Routes>

</BrowserRouter>

)

}

export default App