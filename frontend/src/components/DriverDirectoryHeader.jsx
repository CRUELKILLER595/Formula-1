import { Link } from 'react-router-dom';

/**
 * About-page style section navigation shared by the two independent driver
 * directory routes. Links intentionally navigate to separate routes rather
 * than swapping two datasets inside one page component.
 */
export default function DriverDirectoryHeader({
    activeScope,
    title,
    eyebrow,
    intro,
    search,
    onSearch,
}) {
    const isCurrent = activeScope === 'current';

    return (
        <>
            <nav className="drivers-about-toc" aria-label="Driver directory sections">
                <span>EXPLORE THE DRIVER ARCHIVE</span>
                <Link
                    to="/drivers/current"
                    className={isCurrent ? 'is-active' : ''}
                    aria-current={isCurrent ? 'page' : undefined}
                >
                    <b>01</b><span>Current drivers</span>
                </Link>
                <Link
                    to="/drivers/legacy"
                    className={!isCurrent ? 'is-active' : ''}
                    aria-current={!isCurrent ? 'page' : undefined}
                >
                    <b>02</b><span>Legacy drivers</span>
                </Link>
            </nav>

            <header className="drivers-directory-hero">
                <div className="drivers-directory-copy">
                    <p className="eyebrow">{eyebrow}</p>
                    <h1>{title}<span>.</span></h1>
                    <p className="drivers-directory-intro">{intro}</p>
                </div>

                <label className="drivers-directory-search-wrap">
                    <span className="sr-only">Search {isCurrent ? 'current' : 'legacy'} drivers</span>
                    <span aria-hidden="true">⌕</span>
                    <input
                        type="search"
                        value={search}
                        onChange={(event) => onSearch(event.target.value)}
                        placeholder={`Search ${isCurrent ? 'current' : 'legacy'} drivers`}
                    />
                    {search && (
                        <button type="button" onClick={() => onSearch('')} aria-label="Clear driver search">×</button>
                    )}
                </label>
            </header>
        </>
    );
}
