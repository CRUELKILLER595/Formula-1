import { Link } from "react-router-dom";
import "./NewsCard.css";

export default function NewsCard({ article }) {
    const title = article?.title || article?.headline || "Untitled F1 story";
    const published = article?.published || article?.publishedAt;
    const formattedDate = published && !Number.isNaN(Date.parse(published))
        ? new Date(published).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
        : "Date unavailable";

    return (
        <Link to={`/news/${encodeURIComponent(article.id)}`} className="news-card-link" aria-label={`Read: ${title}`}>
            <article className="news-card">
                {article?.image && (
                    <div className="news-image-wrap">
                        <img
                            src={article.image}
                            alt=""
                            className="news-image"
                            loading="lazy"
                            onError={(event) => { event.currentTarget.closest('.news-image-wrap')?.classList.add('image-unavailable'); }}
                        />
                    </div>
                )}
                <div className="news-content">
                    <h2>{title}</h2>
                    {article?.description && <p>{article.description}</p>}
                    <div className="news-meta">
                        <span>{article?.source || "F1 News"}</span>
                        <time dateTime={published || undefined}>{formattedDate}</time>
                    </div>
                    <span className="news-read-more">Read story <span aria-hidden="true">→</span></span>
                </div>
            </article>
        </Link>
    );
}
