import { useState } from 'react';
import { Link } from 'react-router-dom';
import racingBattleImage from '../assets/img1.jpg';
import podiumImage from '../assets/img2.jpg';
import historicGridImage from '../assets/img5.jpg';
import pitLaneImage from '../assets/img6.jpg';
import './About.css';

const sections = [
    ['history', 'F1 & its history'],
    ['championships', 'Two championships'],
    ['calendar', 'Calendar & breaks'],
    ['weekend', 'Race weekend & Sprint'],
    ['race-control', 'Flags & pit stops'],
    ['points-penalties', 'Points & penalties'],
    ['cars-tyres', 'Cars, FIA rules & tyres'],
];

const milestones = [
    {
        year: '1950',
        title: 'The World Championship begins',
        text: 'The first Formula 1 World Championship Grand Prix took place at Silverstone in Britain on 13 May 1950. Alfa Romeo driver Giuseppe Farina won the race and went on to become the first Drivers’ World Champion.',
    },
    {
        year: '1958',
        title: 'A second title is introduced',
        text: 'The Constructors’ Championship was added in 1958. From then on, the sport has awarded two season-long world titles: one to a driver and one to a constructor.',
    },
    {
        year: '2026',
        title: 'A new technical era',
        text: 'The 2026 regulations bring a new generation of cars, revised hybrid power units, advanced sustainable fuel, active aerodynamics and new energy-management tools.',
    },
];

const calendarBreaks = [
    {
        title: 'Gaps between Grands Prix',
        text: 'The calendar is not a race every weekend. Gaps allow the championship to move between continents, transport cars and equipment, prepare circuits and work around local conditions and events.',
    },
    {
        title: 'Back-to-back and triple-header rounds',
        text: 'A back-to-back means races on consecutive weekends. A triple-header means three consecutive race weekends. They reduce calendar length but create intense travel and logistics schedules for teams.',
    },
    {
        title: 'Summer factory shutdown',
        text: 'The 2026 FIA operational regulations require teams to observe a 14-consecutive-day shutdown during July and/or August (13 days in a specified tight-calendar case). Certain factory activities, such as wind-tunnel work, are restricted.',
    },
    {
        title: 'Winter factory shutdown',
        text: 'The same 2026 regulations require a second nine-consecutive-day shutdown beginning on 24 December. This is a team factory shutdown, not simply a gap between two race dates.',
    },
];

const standardWeekend = [
    {
        day: 'FRIDAY',
        title: 'Practice 1 & Practice 2',
        text: 'Drivers learn the circuit, test set-ups, compare tyre behaviour and complete short and long runs. Engineers use the data to prepare the car for qualifying and the race.',
    },
    {
        day: 'SATURDAY',
        title: 'Practice 3 & Qualifying',
        text: 'The final practice session is followed by Qualifying. Q1, Q2 and Q3 progressively determine the starting order for Sunday’s Grand Prix.',
    },
    {
        day: 'SUNDAY',
        title: 'Grand Prix',
        text: 'The main race decides the Grand Prix result. Drivers manage pace, tyres, fuel energy, traffic and strategy while teams react to pit stops and safety interventions.',
    },
];

const sprintWeekend = [
    {
        day: 'FRIDAY',
        title: 'Practice 1 & Sprint Qualifying',
        text: 'There is one practice session, followed by Sprint Qualifying (SQ1, SQ2 and SQ3), which sets the grid for Saturday’s Sprint.',
    },
    {
        day: 'SATURDAY',
        title: 'Sprint & Grand Prix Qualifying',
        text: 'The Sprint is a shorter race of about 100 km. Later, normal Grand Prix Qualifying sets the grid for Sunday.',
    },
    {
        day: 'SUNDAY',
        title: 'Grand Prix',
        text: 'The full Grand Prix still takes place on Sunday. Sprint results do not set the Grand Prix grid; Saturday’s separate Qualifying session does.',
    },
];

const flags = [
    ['green', 'Green', 'The track is clear and normal racing conditions apply.'],
    ['yellow', 'Yellow', 'Danger ahead. Drivers must slow down and must not overtake in the affected area. Double-waved yellows mean a more serious hazard and readiness to stop.'],
    ['red', 'Red', 'The session is stopped, usually because of an incident, obstruction or unsafe conditions. Drivers slow down and follow race-control instructions.'],
    ['blue', 'Blue', 'Warns a driver that faster traffic is approaching or is about to pass. Its exact instruction depends on the session and situation.'],
    ['white', 'White', 'Warns that a much slower vehicle is ahead.'],
    ['striped', 'Yellow with red stripes', 'Signals a slippery surface, for example because of water or oil.'],
    ['black-white', 'Black and white', 'A warning to a driver for unsporting behaviour.'],
    ['black', 'Black', 'Shown with a driver number to order that driver to return to the pits; it is a disqualification signal.'],
    ['orange-disc', 'Black with orange disc', 'Warns of a mechanical problem that may be dangerous. The driver must return to the pits.'],
    ['chequered', 'Chequered', 'Marks the end of a session or race.'],
];

const gpPoints = [
    ['1st', 25], ['2nd', 18], ['3rd', 15], ['4th', 12], ['5th', 10],
    ['6th', 8], ['7th', 6], ['8th', 4], ['9th', 2], ['10th', 1],
];

const sprintPoints = [
    ['1st', 8], ['2nd', 7], ['3rd', 6], ['4th', 5],
    ['5th', 4], ['6th', 3], ['7th', 2], ['8th', 1],
];

const penalties = [
    ['Time penalty', 'A five- or ten-second penalty may be served during a pit stop, or added to the driver’s race time if it cannot be served before the finish.'],
    ['Drive-through', 'The driver must enter the pit lane, observe its speed limit and rejoin without stopping at the team’s pit box.'],
    ['Stop-and-go', 'The driver must stop in the team’s pit box for the specified time without the team working on the car during the penalty.'],
    ['Grid penalty', 'The driver loses a specified number of starting positions, usually at the relevant next race start.'],
    ['Reprimand, fine or disqualification', 'Stewards can issue a formal reprimand or fine, or exclude a driver/car from a session or classification when the rules and circumstances warrant it.'],
];

const carFeatures = [
    ['Single-seater, open-wheel design', 'One driver sits in a tightly packaged cockpit, with the wheels exposed outside the main bodywork.'],
    ['Carbon-fibre survival cell', 'The central monocoque is a high-strength structure designed to protect the driver and carry major car components.'],
    ['Aerodynamics and downforce', 'Wings and the floor shape airflow to create downforce, pressing the tyres into the track and increasing cornering grip.'],
    ['Hybrid power unit', 'A turbocharged internal-combustion engine works with an electrical system that recovers, stores and deploys energy.'],
];

const tyreTypes = [
    {
        className: 'hard',
        label: 'HARD · WHITE',
        title: 'Hard slick',
        text: 'The most durable of the three compounds selected for an event. It usually warms up more slowly but can last longer over a stint.',
        use: 'Useful when durability and long stints matter, or when track loads are high.',
    },
    {
        className: 'medium',
        label: 'MEDIUM · YELLOW',
        title: 'Medium slick',
        text: 'A compromise between grip and durability. It often gives teams flexibility for different race strategies.',
        use: 'A balanced option across a wide range of dry-track conditions.',
    },
    {
        className: 'soft',
        label: 'SOFT · RED',
        title: 'Soft slick',
        text: 'Usually offers the most grip and quickest warm-up, but tends to wear and lose performance sooner.',
        use: 'Often favoured for short qualifying runs or a short, fast stint.',
    },
    {
        className: 'intermediate',
        label: 'INTERMEDIATE · GREEN',
        title: 'Intermediate',
        text: 'A grooved wet-weather tyre designed for a damp or wet surface when a full-wet tyre is not required.',
        use: 'Used in light or moderate rain and on a wet track without deep standing water.',
    },
    {
        className: 'wet',
        label: 'FULL WET · BLUE',
        title: 'Full wet',
        text: 'A deeply grooved tyre designed to displace more water and provide grip in heavy rain.',
        use: 'Used when there is substantial water on the track, although spray and visibility can still make racing unsafe.',
    },
];

const resources = [
    {
        title: 'Official F1 beginner guide',
        text: 'A collection of official explainers on the sport, race weekends, cars and regulations.',
        href: 'https://www.formula1.com/en/latest/tags/beginner-s-guide.7szZSRQkywApBCsTz1sDwg',
        label: 'Explore F1 guides',
    },
    {
        title: '2026 F1 calendar',
        text: 'Check the current season’s rounds, venues, dates and Sprint weekends.',
        href: 'https://www.formula1.com/en/racing/2026',
        label: 'View official calendar',
    },
    {
        title: 'FIA regulations',
        text: 'Read the governing body’s current regulatory documents and technical requirements.',
        href: 'https://www.fia.com/regulation/category/110',
        label: 'View FIA regulations',
    },
    {
        title: 'r/F1India Beginner Wiki',
        text: 'A community-curated starting point for Indian fans, viewing tips and learning resources.',
        href: 'https://www.reddit.com/r/f1india/wiki/index/beginner/',
        label: 'Explore community guide',
    },
];

function SectionHeading({ number, eyebrow, title, description }) {
    return (
        <div className="about-section-heading">
            <div>
                <p className="about-kicker">{number} / {eyebrow}</p>
                <h2>{title}</h2>
            </div>
            {description && <p className="about-section-description">{description}</p>}
        </div>
    );
}

function PointTable({ title, rows, note }) {
    const maxPoints = rows[0][1];
    return (
        <div className="about-points-card">
            <div className="about-points-card-heading">
                <h3>{title}</h3>
                <span>POSITION / POINTS</span>
            </div>
            <div className="about-point-list">
                {rows.map(([place, points]) => (
                    <div className="about-point-row" key={place}>
                        <span>{place}</span>
                        <div className="about-point-track"><i style={{ width: `${(points / maxPoints) * 100}%` }} /></div>
                        <strong>{points}</strong>
                    </div>
                ))}
            </div>
            {note && <p className="about-small-note">{note}</p>}
        </div>
    );
}

export default function About() {
    const [activeSection, setActiveSection] = useState('history');
    const activeSectionIndex = sections.findIndex(([id]) => id === activeSection);
    const goToSection = (index) => {
        const safeIndex = Math.max(0, Math.min(sections.length - 1, index));
        setActiveSection(sections[safeIndex][0]);
    };

    return (
        <main className="about-page">
            <header className="about-intro-banner">
                <div className="about-intro-copy">
                    <p className="about-kicker">THE TRACKSIDE F1 GUIDE · 2026</p>
                    <h1>Formula 1, <span>explained.</span></h1>
                    <p>Seven detailed chapters covering the sport, its championships, race weekends, rules, strategy, cars and tyres. Explore the stories and engineering behind every Grand Prix.</p>
                    <Link className="about-calendar-link" to="/schedule">Explore the race calendar <span aria-hidden="true">↗</span></Link>
                </div>
                <div className="about-intro-visual" role="group" aria-label="Formula 1 through the years">
                    <figure className="about-photo-tile about-photo-main">
                        <img src={racingBattleImage} alt="Two Formula One cars racing side by side" loading="eager" />
                        <figcaption><span>THE BATTLE</span><strong>Every lap tells a story.</strong></figcaption>
                    </figure>
                    <figure className="about-photo-tile about-photo-history">
                        <img src={historicGridImage} alt="A line of early Grand Prix racing cars at Silverstone" loading="lazy" />
                        <figcaption><span>1950 · SILVERSTONE</span><strong>The first chapter</strong></figcaption>
                    </figure>
                    <figure className="about-photo-tile about-photo-podium">
                        <img src={podiumImage} alt="A Formula One podium celebration" loading="lazy" />
                        <figcaption><span>THE PODIUM</span><strong>A season of work</strong></figcaption>
                    </figure>
                </div>
            </header>

            <nav className="about-toc" aria-label="About Formula 1 sections" role="tablist">
                <span>EXPLORE THE GUIDE</span>
                {sections.map(([id, label], index) => (
                    <button
                        type="button"
                        role="tab"
                        id={`about-tab-${id}`}
                        aria-selected={activeSection === id}
                        aria-controls={`about-panel-${id}`}
                        className={activeSection === id ? 'is-active' : ''}
                        onClick={() => setActiveSection(id)}
                        key={id}
                    >
                        <b>0{index + 1}</b><span>{label}</span>
                    </button>
                ))}
            </nav>

            {activeSection === 'history' && (
            <section className="about-section about-history" id="about-panel-history" role="tabpanel" aria-labelledby="about-tab-history">
                <SectionHeading
                    number="01"
                    eyebrow="THE SPORT & ITS HISTORY"
                    title="What is Formula 1?"
                    description="Formula 1 is the FIA Formula One World Championship: an international series for purpose-built, single-seat racing cars. Teams design and run the cars; drivers compete at circuits around the world."
                />
                <div className="about-history-layout">
                    <div className="about-history-copy">
                        <p>
                            The word “formula” refers to the set of rules that every competitor must follow.
                            Those rules define the cars, the sporting format and safety requirements. Teams
                            try to build the fastest legal car, while drivers turn that performance into
                            results on track.
                        </p>
                        <p>
                            Formula 1 grew from European Grand Prix racing into a global championship. Its
                            history includes major changes in engines, aerodynamics, safety, circuits and
                            race strategy. The competition keeps evolving, but the central goal remains the
                            same: win races and score enough points to become World Champion.
                        </p>
                        <a className="about-inline-link" href="https://www.formula1.com/en/latest/article/drivers-teams-cars-circuits-and-more-everything-you-need-to-know-about.7iQfL3Rivf1comzdqV5jwc" target="_blank" rel="noreferrer">Read F1’s history and overview ↗</a>
                    </div>
                    <div className="about-timeline">
                        {milestones.map((item) => (
                            <article className="about-timeline-item" key={item.year}>
                                <span>{item.year}</span>
                                <div><h3>{item.title}</h3><p>{item.text}</p></div>
                            </article>
                        ))}
                    </div>
                </div>
            </section>
            )}


            {activeSection === 'championships' && (
            <section className="about-section about-championships" id="about-panel-championships" role="tabpanel" aria-labelledby="about-tab-championships">
                <SectionHeading
                    number="02"
                    eyebrow="DRIVERS & CONSTRUCTORS"
                    title="Two championships. Different battles."
                    description="Both championships are decided across the same season, but they measure different achievements."
                />
                <div className="about-championship-grid">
                    <article className="about-championship-card">
                        <span className="about-card-index">TITLE 01</span>
                        <div className="about-title-icon">D</div>
                        <h3>Drivers’ Championship</h3>
                        <p>Rewards the individual driver who scores the most championship points across Grands Prix and Sprint races during the season.</p>
                        <ul>
                            <li>Points belong to the driver who earns them.</li>
                            <li>Consistency matters as much as race wins.</li>
                            <li>Every round is another opportunity to gain or lose ground.</li>
                        </ul>
                        <Link to="/standings" className="about-inline-link">View Drivers’ Standings ↗</Link>
                    </article>
                    <article className="about-championship-card">
                        <span className="about-card-index">TITLE 02</span>
                        <div className="about-title-icon">C</div>
                        <h3>Constructors’ Championship</h3>
                        <p>Rewards the constructor/team whose cars accumulate the most points. Points scored by both cars contribute to the team total.</p>
                        <ul>
                            <li>Both drivers can score for the same team.</li>
                            <li>Reliability and two-car performance matter.</li>
                            <li>A strong team result can differ from the Drivers’ title fight.</li>
                        </ul>
                        <Link to="/standings" className="about-inline-link">View Constructors’ Standings ↗</Link>
                    </article>
                </div>
                <p className="about-callout">A driver can win the Drivers’ Championship even if their team does not win the Constructors’ Championship — and vice versa.</p>
            </section>
            )}


            {activeSection === 'calendar' && (
            <section className="about-section about-calendar" id="about-panel-calendar" role="tabpanel" aria-labelledby="about-tab-calendar">
                <SectionHeading
                    number="03"
                    eyebrow="THE F1 CALENDAR & BREAKS"
                    title="A world tour, not a race every Sunday."
                    description="The calendar groups events across regions and time zones. The dates, venues and order change from season to season, so use TrackSide’s Schedule page for the current season’s live listing."
                />
                <div className="about-calendar-banner">
                    <div><span className="about-banner-label">YOUR CURRENT SEASON</span><h3>Follow every round in one place.</h3><p>Check race dates, venues and upcoming sessions without relying on an old static calendar.</p></div>
                    <Link to="/schedule">Open TrackSide Schedule <span aria-hidden="true">↗</span></Link>
                </div>
                <div className="about-calendar-grid">
                    {calendarBreaks.map((item, index) => (
                        <article className="about-calendar-card" key={item.title}>
                            <span>0{index + 1}</span><div><h3>{item.title}</h3><p>{item.text}</p></div>
                        </article>
                    ))}
                </div>
                <p className="about-small-note">A calendar gap and an official factory shutdown are not the same thing. The FIA shutdown rules restrict specified team activities during set periods; they do not mean that every week without a Grand Prix is a shutdown.</p>
                <a className="about-inline-link" href="https://www.fia.com/regulation/category/110" target="_blank" rel="noreferrer">Check the FIA regulatory documents ↗</a>
            </section>
            )}


            {activeSection === 'weekend' && (
            <section className="about-section about-weekend" id="about-panel-weekend" role="tabpanel" aria-labelledby="about-tab-weekend">
                <SectionHeading
                    number="04"
                    eyebrow="RACE WEEKEND & SPRINT"
                    title="How a Grand Prix weekend works."
                    description="Most events run from Friday to Sunday. A Sprint weekend changes the order and reduces practice time, adding a separate short race before the Grand Prix."
                />
                <div className="about-format-block">
                    <div className="about-format-heading"><span>FORMAT A</span><h3>Standard Grand Prix weekend</h3><p>Three practice/qualifying days lead into Sunday’s main race.</p></div>
                    <div className="about-schedule-grid">
                        {standardWeekend.map((item, index) => (
                            <article className="about-schedule-card" key={item.day}>
                                <span className="about-card-index">0{index + 1}</span><p className="about-day-label">{item.day}</p><h4>{item.title}</h4><p>{item.text}</p>
                            </article>
                        ))}
                    </div>
                </div>
                <div className="about-format-block about-sprint-block">
                    <div className="about-format-heading"><span>FORMAT B</span><h3>Sprint weekend</h3><p>More competitive running, with a shorter race on Saturday.</p></div>
                    <div className="about-schedule-grid">
                        {sprintWeekend.map((item, index) => (
                            <article className="about-schedule-card" key={item.day}>
                                <span className="about-card-index">0{index + 1}</span><p className="about-day-label">{item.day}</p><h4>{item.title}</h4><p>{item.text}</p>
                            </article>
                        ))}
                    </div>
                    <div className="about-sprint-facts">
                        <div><strong>~100 km</strong><span>Sprint distance</span></div>
                        <div><strong>Top 8</strong><span>Score Sprint points</span></div>
                        <div><strong>No mandatory stop</strong><span>Unlike the Grand Prix dry-tyre rule</span></div>
                    </div>
                </div>
                <a className="about-inline-link" href="https://www.formula1.com/en/latest/article/the-beginners-guide-to-the-formula-1-weekend.5RFZzGXNhEi9AEuMXwo987" target="_blank" rel="noreferrer">Read the official weekend and Sprint guide ↗</a>
            </section>
            )}


            {activeSection === 'race-control' && (
            <section className="about-section about-race-control" id="about-panel-race-control" role="tabpanel" aria-labelledby="about-tab-race-control">
                <SectionHeading
                    number="05"
                    eyebrow="IN-RACE EVENTS"
                    title="Flags, pit stops and race control."
                    description="A Grand Prix is constantly managed. Flags communicate what is happening on track, while pit stops and safety procedures can change the order in seconds."
                />
                <div className="about-subheading"><h3>Flags you should recognise</h3><p>Marshals and electronic panels use flags to send instructions and warnings to drivers.</p></div>
                <div className="about-flag-grid">
                    {flags.map(([flag, title, text]) => (
                        <article className="about-flag-card" key={title}>
                            <span className={`about-flag-swatch flag-${flag}`} aria-hidden="true" />
                            <div><h4>{title}</h4><p>{text}</p></div>
                        </article>
                    ))}
                </div>
                <div className="about-pit-layout">
                    <figure className="about-pit-photo">
                        <img src={pitLaneImage} alt="A Formula One car and crew in the pit lane" loading="lazy" />
                        <figcaption><span>PIT LANE / OPERATIONS</span><strong>Precision under pressure.</strong></figcaption>
                    </figure>
                    <div className="about-pit-copy"><p className="about-kicker">THE PIT LANE</p><h3>A pit stop is a planned trade-off.</h3><p>Drivers enter the pit lane, obey its speed limit and stop at their team’s garage position. The crew changes tyres, makes permitted repairs or adjusts the car, then releases the driver safely back into the lane.</p><p>A stop can cost track position, but fresh tyres may give a driver more grip and speed. Teams choose the timing based on tyre wear, traffic, race pace and neutralisations.</p></div>
                    <div className="about-pit-cards">
                        <article><strong>UNDERCUT</strong><p>Pit before a rival to use fresh tyres and try to gain time while they remain on older rubber.</p></article>
                        <article><strong>OVERCUT</strong><p>Stay out longer and use clear track or strong pace to gain time before making your own stop.</p></article>
                        <article><strong>SAFETY CAR / VIRTUAL SAFETY CAR</strong><p>Neutralises the race after an incident. Cars slow and follow strict gaps or delta rules; teams may use the timing to pit at a lower relative cost.</p></article>
                    </div>
                </div>
                <a className="about-inline-link" href="https://www.formula1.com/en/latest/article/the-beginners-guide-to-formula-1-flags.T5DqOqbWI6S4Va8Y5yMld" target="_blank" rel="noreferrer">Read the official flag guide ↗</a>
            </section>
            )}


            {activeSection === 'points-penalties' && (
            <section className="about-section about-points-penalties" id="about-panel-points-penalties" role="tabpanel" aria-labelledby="about-tab-points-penalties">
                <SectionHeading
                    number="06"
                    eyebrow="POINTS & PENALTIES"
                    title="How results become championships."
                    description="Points from the Grand Prix and any Sprint are added to the relevant driver and constructor totals. The full-distance scoring tables below are the normal allocation; shortened events can use reduced points under FIA rules."
                />
                <div className="about-point-tables">
                    <PointTable title="Grand Prix points" rows={gpPoints} note="The top 10 classified finishers score. There is no fastest-lap bonus point from 2025 onward." />
                    <PointTable title="Sprint points" rows={sprintPoints} note="The top eight classified finishers score from 8 down to 1, subject to the FIA’s Sprint distance/classification rules." />
                </div>
                <div className="about-penalty-heading"><h3>What happens when a rule is broken?</h3><p>The stewards consider the incident and the regulations. The penalty depends on the offence and its circumstances.</p></div>
                <div className="about-penalty-grid">
                    {penalties.map(([title, text], index) => (
                        <article className="about-penalty-card" key={title}><span>0{index + 1}</span><div><h4>{title}</h4><p>{text}</p></div></article>
                    ))}
                </div>
                <div className="about-superlicence-note"><strong>Super Licence penalty points</strong><p>Penalty points are separate from championship points. They remain on a driver’s Super Licence for 12 months. Under the 2026 FIA regulations, reaching 12 points triggers a suspension for the next Competition.</p></div>
                <a className="about-inline-link" href="https://www.formula1.com/en/latest/article/the-beginners-guide-to-f1-penalties.5lne3FfE8IXpGOagsmfq90" target="_blank" rel="noreferrer">Read the official penalty guide ↗</a>
            </section>
            )}


            {activeSection === 'cars-tyres' && (
            <section className="about-section about-cars-tyres" id="about-panel-cars-tyres" role="tabpanel" aria-labelledby="about-tab-cars-tyres">
                <SectionHeading
                    number="07"
                    eyebrow="F1 CARS, FIA RULES & TYRES"
                    title="Engineering at the limit — within a formula."
                    description="F1 teams compete to create fast, reliable cars, but every design must fit the FIA’s technical and safety regulations. The rules shape what engineers can build and what drivers can do."
                />
                <div className="about-car-grid">
                    {carFeatures.map(([title, text], index) => (
                        <article className="about-car-card" key={title}><span>0{index + 1}</span><h3>{title}</h3><p>{text}</p></article>
                    ))}
                </div>
                <div className="about-regulations-panel">
                    <div><p className="about-kicker">THE 2026 REGULATIONS</p><h3>What changed for the new generation?</h3><p>The 2026 rules reset the power unit and aerodynamics. They also put more emphasis on driver-controlled energy deployment and advanced sustainable fuel.</p></div>
                    <div className="about-regulation-list">
                        <div><strong>Hybrid power unit</strong><p>A greater electrical contribution, with the MGU-K’s maximum power increased and the MGU-H removed.</p></div>
                        <div><strong>Advanced sustainable fuel</strong><p>Cars use advanced sustainable fuel under the new power-unit regulations.</p></div>
                        <div><strong>Active aerodynamics</strong><p>Front and rear wings can change configuration between Straight Mode and Corner Mode to balance drag and downforce.</p></div>
                        <div><strong>Overtake, Boost & Recharge</strong><p>Overtake Mode gives an eligible following driver an additional electrical-energy opportunity. Boost is a driver-operated power deployment function; Recharge refers to recovering energy.</p></div>
                    </div>
                </div>
                <a className="about-inline-link" href="https://www.formula1.com/en/latest/article/the-beginners-guide-to-the-2026-regulations.6j0tS0hrHG2T01tpmK6XYz" target="_blank" rel="noreferrer">Explore the official 2026 rules explainer ↗</a>

                <div className="about-tyre-heading"><div><p className="about-kicker">PIRELLI TYRES</p><h3>Five slick compounds. Two wet-weather types.</h3></div><p>Pirelli has five dry-weather slick compounds, C1 to C5. Three are selected for each Grand Prix and labelled hard, medium and soft for that event. The selected compounds and their relative performance vary by circuit.</p></div>
                <div className="about-tyre-grid">
                    {tyreTypes.map((tyre) => (
                        <article className="about-tyre-card" key={tyre.title}>
                            <span className={`about-tyre-mark tyre-${tyre.className}`} />
                            <p className="about-tyre-label">{tyre.label}</p>
                            <h4>{tyre.title}</h4>
                            <p>{tyre.text}</p>
                            <div><strong>Typical use</strong><p>{tyre.use}</p></div>
                        </article>
                    ))}
                </div>
                <div className="about-weather-note"><strong>Weather matters</strong><p>Dry slicks are for a dry racing line. Intermediates suit damp or wet conditions with limited standing water. Full wets are designed for heavier rain and more water on track. Even with wet tyres, spray can reduce visibility and standing water can increase the risk of aquaplaning, so race control may use a Safety Car or suspend a session if conditions are unsafe.</p></div>
                <a className="about-inline-link" href="https://www.formula1.com/en/latest/article/the-beginners-guide-to-formula-1-tires.61SvF0Kfg29UR2SPhakDqd" target="_blank" rel="noreferrer">Read the official tyre guide ↗</a>
            </section>
            )}


            <div className="about-section-nav" aria-label="Guide section navigation">
                <button type="button" onClick={() => goToSection(activeSectionIndex - 1)} disabled={activeSectionIndex <= 0}>
                    <span aria-hidden="true">←</span> Previous section
                </button>
                <span>SECTION {String(activeSectionIndex + 1).padStart(2, '0')} / 07</span>
                <button type="button" onClick={() => goToSection(activeSectionIndex + 1)} disabled={activeSectionIndex >= sections.length - 1}>
                    Next section <span aria-hidden="true">→</span>
                </button>
            </div>

            <section className="about-resources-section">
                <div className="about-section-heading">
                    <div><p className="about-kicker">GO FURTHER</p><h2>Learn from official and community guides.</h2></div>
                    <p>Rules and formats evolve. Use these resources when you want to verify a detail or explore a topic in more depth.</p>
                </div>
                <div className="about-resource-grid">
                    {resources.map((resource, index) => (
                        <a className="about-resource-card" href={resource.href} target="_blank" rel="noreferrer" key={resource.title}>
                            <span>0{index + 1} / TRACKSIDE READING</span><h3>{resource.title}</h3><p>{resource.text}</p><strong>{resource.label} ↗</strong>
                        </a>
                    ))}
                </div>
            </section>

            <section className="about-trackside-cta">
                <div><p className="about-kicker">PUT THE GUIDE INTO PRACTICE</p><h2>Now explore the data.</h2><p>Browse drivers and teams, compare performance, check the current calendar and standings, or ask TrackSide AI to explain a rule or race situation.</p></div>
                <div className="about-cta-links">
                    <Link to="/drivers">Drivers</Link><Link to="/teams">Teams</Link><Link to="/compare">Compare</Link><Link to="/standings">Standings</Link><Link to="/schedule">Schedule</Link><Link to="/assistant">Ask TrackSide AI ↗</Link>
                </div>
            </section>
            <footer className="about-footer-note">
                Educational overview for new fans. Sporting procedures, technical rules, tyre allocations and event formats can change; the FIA regulations and official Formula 1 guides take precedence over this summary.
            </footer>
        </main>
    );
}
