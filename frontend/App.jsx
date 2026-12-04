import { useEffect, useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import './App.css';

import NavBar from './components/NavBar';
import VoiceAssistantWidget from './components/VoiceAssistantWidget';
import Home from './pages/Home';
import Drivers from './pages/Drivers';
import Teams from './pages/Teams';
import Circuits from './pages/Circuits';
import Compare from './pages/Compare';
import Driver from './pages/Driver';
import Team from './pages/Team';
import Circuit from './pages/Circuit';
import Standings from './pages/Standings';
import News from './pages/News';
import Schedule from './pages/Schedule';
import Article from './pages/Article';
import Assistant from './pages/Assistant';
import About from './pages/About';
import Tests from './pages/Tests';

const THEME_KEY = 'trackside-theme';

function getInitialTheme() {
    try {
        const saved = window.localStorage.getItem(THEME_KEY);
        if (saved === 'light' || saved === 'dark') return saved;
    } catch {
        // Storage can be unavailable in hardened browser contexts.
    }
    return 'dark';
}

export default function App() {
    const [theme, setTheme] = useState(getInitialTheme);

    useEffect(() => {
        document.documentElement.dataset.theme = theme;
        try {
            window.localStorage.setItem(THEME_KEY, theme);
        } catch {
            // The theme still applies for the current session.
        }
    }, [theme]);

    const toggleTheme = () => setTheme((current) => current === 'dark' ? 'light' : 'dark');

    return (
        <BrowserRouter>
            <NavBar theme={theme} onToggleTheme={toggleTheme} />
            <Routes>
                <Route path="/" element={<Home />} />
                <Route path="/drivers" element={<Drivers />} />
                <Route path="/drivers/:id" element={<Driver />} />
                <Route path="/teams" element={<Teams />} />
                <Route path="/teams/:id" element={<Team />} />
                <Route path="/circuits" element={<Circuits />} />
                <Route path="/circuits/:id" element={<Circuit />} />
                <Route path="/compare" element={<Compare />} />
                <Route path="/compare/drivers/:id1/:id2" element={<Compare />} />
                <Route path="/standings" element={<Standings />} />
                <Route path="/news" element={<News />} />
                <Route path="/schedule" element={<Schedule />} />
                <Route path="/news/:id" element={<Article />} />
                <Route path="/assistant" element={<Assistant />} />
                <Route path="/about" element={<About />} />
                <Route path="/tests" element={<Tests />} />
            </Routes>
            {/* Keep the voice assistant available across TrackSide routes. */}
            <VoiceAssistantWidget />
        </BrowserRouter>
    );
}
