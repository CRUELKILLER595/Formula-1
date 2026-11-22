import { Link, NavLink } from 'react-router-dom';

const NAV_ITEMS = [
    ['Home', '/'],
    ['Drivers', '/drivers'],
    ['Teams', '/teams'],
    ['Circuits', '/circuits'],
    ['Compare', '/compare'],
    ['Schedule', '/schedule'],
    ['Standings', '/standings'],
    ['News', '/news'],
    ['AI Assistant', '/assistant'],
];

export default function NavBar({ theme = 'dark', onToggleTheme = () => {} }) {
    const nextTheme = theme === 'dark' ? 'light' : 'dark';
    return (
        <nav className="top-strip" aria-label="Main navigation">
            <Link className="nav-brand" to="/" aria-label="TrackSide home">
                <span className="nav-brand-mark">TS</span>
                <span>TRACKSIDE</span>
            </Link>
            <div className="tabs">
                {NAV_ITEMS.map(([label, path]) => (
                    <NavLink
                        key={path}
                        to={path}
                        end={path === '/'}
                        className={({ isActive }) => isActive ? 'active' : ''}
                    >
                        {label}
                    </NavLink>
                ))}
            </div>
            <button
                type="button"
                className="theme-toggle"
                onClick={onToggleTheme}
                aria-label={`Switch to ${nextTheme} mode`}
                title={`Switch to ${nextTheme} mode`}
            >
                <span className="theme-toggle-icon" aria-hidden="true">{theme === 'dark' ? '☀' : '☾'}</span>
                <span className="theme-toggle-label">{theme === 'dark' ? 'Light' : 'Dark'}</span>
            </button>
        </nav>
    );
}
