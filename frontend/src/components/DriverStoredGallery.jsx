import './DriverStoredGallery.css';

function safeImages(images) {
    if (!Array.isArray(images)) return [];
    return images
        .filter((image) => image && typeof image.url === 'string' && image.url.trim())
        .sort((a, b) => Number(a.order || 0) - Number(b.order || 0));
}

function getDisplayTitle(image, driverName) {
    const rawTitle =
        image.commonsTitle ||
        image.caption ||
        `${driverName} · ${image.role || 'Gallery image'}`;

    return String(rawTitle)
        .replace(/^File:/i, '')
        .replace(/_/g, ' ')
        .replace(/\.(?:jpe?g|png|webp|gif|avif)$/i, '')
        .trim();
}

export default function DriverStoredGallery({ driverName, images = [] }) {
    const gallery = safeImages(images);
    if (!gallery.length) return null;

    return (
        <section className="driver-stored-gallery" aria-label={`${driverName} photo gallery`}>
            <div className="driver-stored-gallery-heading">
                <div>
                    <p className="eyebrow">IN THE FRAME</p>
                    <h2>{driverName} · Photo gallery</h2>
                    <p>Curated images served from TrackSide’s media library.</p>
                </div>
                <span>{gallery.length} {gallery.length === 1 ? 'IMAGE' : 'IMAGES'}</span>
            </div>

            <div className="driver-stored-gallery-grid">
                {gallery.map((image) => {
                    const title = getDisplayTitle(image, driverName);
                    return (
                        <figure className="driver-stored-gallery-card" key={image.role || image.storagePath || image.url}>
                            <a href={image.sourceUrl || image.url} target="_blank" rel="noreferrer">
                                <img
                                    src={image.url}
                                    alt={title}
                                    title={title}
                                    loading="lazy"
                                />
                            </a>
                            <figcaption>
                                <strong title={title}>{title}</strong>
                                {image.attribution && <span>{image.attribution}</span>}
                                <div className="driver-stored-gallery-links">
                                    {image.sourceUrl && <a href={image.sourceUrl} target="_blank" rel="noreferrer">Source ↗</a>}
                                    {image.licenseUrl && <a href={image.licenseUrl} target="_blank" rel="noreferrer">{image.license || 'Licence'}</a>}
                                    {!image.licenseUrl && image.license && <span>{image.license}</span>}
                                </div>
                            </figcaption>
                        </figure>
                    );
                })}
            </div>
        </section>
    );
}
