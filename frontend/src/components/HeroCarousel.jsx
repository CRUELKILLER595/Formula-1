import { useMemo } from 'react';
import { Autoplay, Navigation, Pagination } from 'swiper/modules';
import { Swiper, SwiperSlide } from 'swiper/react';
import 'swiper/css';
import 'swiper/css/navigation';
import 'swiper/css/pagination';
import { images } from './heroImages';

function shuffled(items) {
    const copy = [...items];
    for (let index = copy.length - 1; index > 0; index -= 1) {
        const random = Math.floor(Math.random() * (index + 1));
        [copy[index], copy[random]] = [copy[random], copy[index]];
    }
    return copy;
}

export default function HeroCarousel() {
    const slides = useMemo(() => shuffled(images), []);
    return (
        <section className="home-hero" aria-label="Formula One photography">
            <Swiper
                modules={[Autoplay, Navigation, Pagination]}
                navigation
                pagination={{ clickable: true }}
                autoplay={{ delay: 5600, disableOnInteraction: false, pauseOnMouseEnter: true }}
                loop
                slidesPerView={1}
                className="home-hero-swiper"
            >
                {slides.map((image) => (
                    <SwiperSlide key={image.title}>
                        <article className="hero">
                            <img src={image.img} alt={image.title} loading="lazy" />
                            <div className="overlay">
                                <p className="hero-kicker">TRACKSIDE · FORMULA ONE</p>
                                <h1>{image.title}</h1>
                                <p>{image.subtitle}</p>
                                <a href={image.sourceUrl} target="_blank" rel="noreferrer" className="hero-credit">
                                    Photo: {image.credit} · Source ↗
                                </a>
                            </div>
                        </article>
                    </SwiperSlide>
                ))}
            </Swiper>
        </section>
    );
}
