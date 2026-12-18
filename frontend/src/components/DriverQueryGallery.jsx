import { useEffect, useMemo, useState } from 'react';
import { searchCommonsImages } from '../services/commonsImages';
import './DriverQueryGallery.css';

function getSectionLabel(query, index) {
    const text = String(query || '').toLowerCase();
    if (text.includes('helmet')) return 'Helmet & identity';
    if (text.includes('garage') || text.includes('pit lane') || text.includes('pit wall')) return 'Garage & pit lane';
    if (text.includes('paddock') || text.includes('press conference')) return 'Paddock & media';
    if (text.includes('simulator') || text.includes('training')) return 'Training & preparation';
    if (text.includes('tribute')) return 'Career tribute';
    if (text.includes('championship era')) return 'Championship era';
    if (text.includes('car number') || text.includes('studio')) return 'Car & number';
    return `Gallery search ${index + 1}`;
}

export default function DriverQueryGallery({ driverName, queries = [], excludeUrls = [] }) {
    const queryKey = useMemo(() => queries.join('||'), [queries]);
    const queryList = useMemo(() => (queryKey ? queryKey.split('||') : []), [queryKey]);
    const excluded = useMemo(() => new Set(excludeUrls.filter(Boolean)), [excludeUrls]);
    const [groups, setGroups] = useState([]);
    const [loading, setLoading] = useState(Boolean(queries.length));

    useEffect(() => {
        let cancelled = false;
        if (!queryList.length) {
            setGroups([]);
            setLoading(false);
            return undefined;
        }

        setLoading(true);
        setGroups(queryList.map((query, index) => ({
            query,
            label: getSectionLabel(query, index),
            images: [],
            error: '',
        })));

        Promise.all(queryList.map(async (query, index) => {
            try {
                const images = await searchCommonsImages(query, 3);
                return { query, label: getSectionLabel(query, index), images, error: '' };
            } catch (error) {
                return {
                    query,
                    label: getSectionLabel(query, index),
                    images: [],
                    error: error?.message || 'This image search could not be completed.',
                };
            }
        })).then((results) => {
            if (!cancelled) setGroups(results);
        }).finally(() => {
            if (!cancelled) setLoading(false);
        });

        return () => { cancelled = true; };
    }, [queryKey, queryList]);

    const usedUrls = new Set(excluded);
    const visibleGroups = groups.map((group) => ({
        ...group,
        images: group.images.filter((image) => {
            if (!image.url || usedUrls.has(image.url)) return false;
            usedUrls.add(image.url);
            return true;
        }),
    }));
    const imageCount = visibleGroups.reduce((sum, group) => sum + group.images.length, 0);

    return (
        <section className="driver-query-gallery" aria-label={`${driverName} photo gallery`}>
            <div className="driver-query-gallery-heading">
                <div>
                    <p className="eyebrow">IN THE FRAME</p>
                    <h2>{driverName} · Photo gallery</h2>
                    <p className="driver-gallery-description">Images are discovered from Wikimedia Commons using the supplied search prompts. Each result links to its source and licence.</p>
                </div>
                <span>{loading ? 'Searching…' : `${imageCount} images`}</span>
            </div>

            {loading && groups.length > 0 && (
                <p className="driver-gallery-status" role="status">Searching the web for {driverName} images…</p>
            )}

            <div className="driver-query-gallery-groups">
                {visibleGroups.map((group) => (
                    <section className="driver-query-gallery-group" key={group.query}>
                        <div className="driver-query-gallery-group-heading">
                            <h3>{group.label}</h3>
                            <span>{group.images.length} found</span>
                        </div>
                        <p className="driver-query-gallery-search">Search: {group.query}</p>

                        {group.images.length > 0 ? (
                            <div className="driver-query-gallery-grid">
                                {group.images.map((image) => (
                                    <figure className="driver-query-image-card" key={image.id}>
                                        <a href={image.sourceUrl} target="_blank" rel="noreferrer" aria-label={`Open source for ${image.title}`}>
                                            <img src={image.url} alt={`${driverName} — ${image.title}`} loading="lazy" />
                                        </a>
                                        <figcaption>
                                            <strong title={image.title}>{image.title}</strong>
                                            <span>{image.author}</span>
                                            <div className="driver-query-image-links">
                                                <a className="driver-query-source" href={image.sourceUrl} target="_blank" rel="noreferrer">Source ↗</a>
                                                {image.licenseUrl
                                                    ? <a className="driver-query-license" href={image.licenseUrl} target="_blank" rel="noreferrer">{image.license}</a>
                                                    : <span>{image.license}</span>}
                                            </div>
                                        </figcaption>
                                    </figure>
                                ))}
                            </div>
                        ) : (
                            <p className="driver-gallery-empty">
                                {group.error || (loading ? 'Searching for matching images…' : 'No matching images were returned for this prompt.')}
                            </p>
                        )}
                    </section>
                ))}
            </div>
        </section>
    );
}
