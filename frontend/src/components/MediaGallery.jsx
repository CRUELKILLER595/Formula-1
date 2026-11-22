import { useEffect, useMemo, useState } from 'react';
import './MediaGallery.css';

function normalizeImages(images = []) {
    if (!Array.isArray(images)) return [];
    return images.map((item, index) => {
        if (typeof item === 'string') return { url: item, caption: `Photo ${index + 1}` };
        if (!item || typeof item !== 'object') return null;
        const url = item.url || item.imageUrl || item.src || item.storageUrl || item.downloadUrl;
        if (!url || typeof url !== 'string') return null;
        return { ...item, url, caption: item.caption || item.title || `Photo ${index + 1}` };
    }).filter(Boolean);
}

export default function MediaGallery({ images = [], title = 'Gallery', className = '' }) {
    const normalized = useMemo(() => normalizeImages(images), [images]);
    const [activeIndex, setActiveIndex] = useState(0);

    useEffect(() => setActiveIndex(0), [normalized.length]);
    if (!normalized.length) return null;

    const active = normalized[Math.min(activeIndex, normalized.length - 1)];
    return (
        <section className={`media-gallery ${className}`} aria-label={title}>
            <div className="media-gallery-heading">
                <div>
                    <p className="eyebrow">IN THE FRAME</p>
                    <h2>{title}</h2>
                </div>
                <span>{normalized.length} photos</span>
            </div>
            <figure className="media-gallery-feature">
                <img
                    key={active.url}
                    src={active.url}
                    alt={active.alt || active.caption || title}
                    loading="lazy"
                    onError={(event) => { event.currentTarget.dataset.failed = 'true'; }}
                />
                <figcaption>
                    <span>{active.caption}</span>
                    {active.attribution && <small>{active.attribution}</small>}
                    {active.sourceUrl && (
                        <a href={active.sourceUrl} target="_blank" rel="noreferrer">Image source ↗</a>
                    )}
                </figcaption>
            </figure>
            {normalized.length > 1 && (
                <div className="media-gallery-thumbnails" role="group" aria-label="Choose gallery image">
                    {normalized.map((image, index) => (
                        <button
                            type="button"
                            key={`${image.url}-${index}`}
                            className={index === activeIndex ? 'active' : ''}
                            onClick={() => setActiveIndex(index)}
                            aria-label={`Show ${image.caption}`}
                            aria-pressed={index === activeIndex}
                        >
                            <img src={image.url} alt="" loading="lazy" />
                        </button>
                    ))}
                </div>
            )}
        </section>
    );
}
