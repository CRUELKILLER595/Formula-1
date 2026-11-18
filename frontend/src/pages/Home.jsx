import About from "../components/About";
import Features from "../components/Features";
import HeroCarousel from "../components/HeroCarousel";
import "./Home.css";
function Home() {
  return (
<>
    <HeroCarousel />
    <About />
    <Features />
</>
  );
}export default Home;