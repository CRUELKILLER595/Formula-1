import { Link } from 'react-router-dom';

function NavBar() {
    return (
        <nav className="top-strip">
            <div className="tabs">
                <Link to="/">Home</Link>
                <Link to="/drivers">Drivers</Link>
                <Link to="/teams">Teams</Link>
                <Link to="/circuits">Circuits</Link>
                <Link to="/compare">Compare</Link>
                <Link to="/schedule">Schedule</Link>
                <Link to="/standings">Standings</Link>
                <Link to="/news">News</Link>
                <Link to="/assistant">AI Assistant</Link>
            </div>
        </nav>
    );
}

export default NavBar;
