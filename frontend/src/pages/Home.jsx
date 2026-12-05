import About from '../components/About';
import features from '../components/features';
import HeroCarousel from '../components/HeroCarousel';
import './Home.css';

export default function Home() {
    return (
        <main className="home-page">
            <HeroCarousel />
            <About />
            <Features />
            <section className="home-credits">
                <span>Photography credits: Wikimedia Commons contributors, with the individual licences and source pages shown on each slide.</span>
                <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a>
            </section>
        </main>
    );
}
