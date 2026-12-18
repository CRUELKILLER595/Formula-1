
import { useEffect, useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import './App.css';

import NavBar from './components/NavBar';
import VoiceAssistantWidget from './components/VoiceAssistantWidget';

import Home from './pages/Home';

// Driver pages — separate Current and Legacy architecture
import Drivers from './pages/Drivers';
import CurrentDrivers from './pages/CurrentDrivers';
import LegacyDrivers from './pages/LegacyDrivers';
import CurrentDriver from './pages/CurrentDriver';
import LegacyDriver from './pages/LegacyDriver';
import DriverRouteRedirect from './pages/DriverRouteRedirect';

import Teams from './pages/Teams';
import Team from './pages/Team';

import Circuits from './pages/Circuits';
import Circuit from './pages/Circuit';

import Compare from './pages/Compare';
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

        if (saved === 'light' || saved === 'dark') {
            return saved;
        }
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

    const toggleTheme = () => {
        setTheme((current) =>
            current === 'dark' ? 'light' : 'dark'
        );
    };

    return (
        <BrowserRouter>
            <NavBar
                theme={theme}
                onToggleTheme={toggleTheme}
            />

            <Routes>
                {/* Home */}
                <Route
                    path="/"
                    element={<Home />}
                />

                {/* =====================================
                    CURRENT AND LEGACY DRIVER DIRECTORIES
                   ===================================== */}

                {/* Existing navbar destination */}
                <Route
                    path="/drivers"
                    element={<Drivers />}
                />

                {/* Separate directory pages */}
                <Route
                    path="/drivers/current"
                    element={<CurrentDrivers />}
                />

                <Route
                    path="/drivers/legacy"
                    element={<LegacyDrivers />}
                />

                {/* =====================================
                    INDIVIDUAL DRIVER PROFILE PAGES
                   ===================================== */}

                {/* Current driver profile */}
                <Route
                    path="/drivers/current/:id"
                    element={<CurrentDriver />}
                />

                {/* Legacy driver profile */}
                <Route
                    path="/drivers/legacy/:id"
                    element={<LegacyDriver />}
                />

                {/* Backward compatibility for old profile URLs */}
                <Route
                    path="/drivers/:id"
                    element={<DriverRouteRedirect />}
                />

                {/* Teams */}
                <Route
                    path="/teams"
                    element={<Teams />}
                />

                <Route
                    path="/teams/:id"
                    element={<Team />}
                />

                {/* Circuits */}
                <Route
                    path="/circuits"
                    element={<Circuits />}
                />

                <Route
                    path="/circuits/:id"
                    element={<Circuit />}
                />

                {/* Comparison */}
                <Route
                    path="/compare"
                    element={<Compare />}
                />

                <Route
                    path="/compare/drivers/:id1/:id2"
                    element={<Compare />}
                />

                {/* Standings */}
                <Route
                    path="/standings"
                    element={<Standings />}
                />

                {/* News */}
                <Route
                    path="/news"
                    element={<News />}
                />

                <Route
                    path="/news/:id"
                    element={<Article />}
                />

                {/* Schedule */}
                <Route
                    path="/schedule"
                    element={<Schedule />}
                />

                {/* AI Assistant */}
                <Route
                    path="/assistant"
                    element={<Assistant />}
                />

                {/* About */}
                <Route
                    path="/about"
                    element={<About />}
                />

                {/* Tests */}
                <Route
                    path="/tests"
                    element={<Tests />}
                />
            </Routes>

            {/* Keep voice assistant available across TrackSide routes */}
            <VoiceAssistantWidget />
        </BrowserRouter>
    );
}
