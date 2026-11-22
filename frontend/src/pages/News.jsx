import "./News.css";
import { getNews } from "../services/api";
import NewsCard from "../components/NewsCard";
import { useEffect, useState } from "react";

function normalizeText(value) {
    return String(value || "")
        .toLowerCase()
        .normalize("NFKD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/https?:\/\/\S+/g, " ")
        .replace(/[^a-z0-9]+/g, " ")
        .trim()
        .replace(/\s+/g, " ");
}

function normalizeUrl(value) {
    if (!value || typeof value !== "string") return "";
    try {
        const url = new URL(value.trim());
        url.hostname = url.hostname.replace(/^www\./i, "").toLowerCase();
        url.hash = "";
        for (const key of [...url.searchParams.keys()]) {
            if (/^(utm_.+|fbclid|gclid|ocid|ref|source)$/i.test(key)) url.searchParams.delete(key);
        }
        url.pathname = url.pathname.replace(/\/+$/, "");
        return url.toString().replace(/\/$/, "");
    } catch {
        return value.trim().toLowerCase().replace(/\/+$/, "");
    }
}

function articleQuality(article) {
    const description = String(article.description || "").trim();
    const content = String(article.content || "").trim();
    return Math.min(description.length, 500) + Math.min(content.length, 1200) * 0.35
        + (article.image ? 80 : 0) + (article.source ? 35 : 0) + (article.url ? 20 : 0);
}

// Collapse URL duplicates and syndicated copies with the same normalized
// headline on the same publication date. Keep the most informative copy.
function deduplicateNews(articles) {
    const candidates = (Array.isArray(articles) ? articles : [])
        .filter((article) => article && typeof article === "object")
        .sort((a, b) => articleQuality(b) - articleQuality(a));
    const seenUrls = new Set();
    const seenHeadlines = new Set();
    const unique = [];

    for (const article of candidates) {
        const title = normalizeText(article.title || article.headline);
        const url = normalizeUrl(article.url || article.link || article.article_url || article.web_url);
        const published = String(article.published || article.publishedAt || "");
        const day = published.slice(0, 10) || "undated";
        const headlineKey = title.length >= 35 ? `${title}:${day}` : "";

        if ((url && seenUrls.has(url)) || (headlineKey && seenHeadlines.has(headlineKey))) continue;
        if (url) seenUrls.add(url);
        if (headlineKey) seenHeadlines.add(headlineKey);
        unique.push(article);
    }

    return unique.sort((a, b) => String(b.published || "").localeCompare(String(a.published || "")));
}

export default function News() {
    const [news, setNews] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        let cancelled = false;
        getNews()
            .then((data) => {
                const unique = deduplicateNews(data);
                if (!cancelled) {
                    setNews(unique);
                    console.info(`[News] ${Array.isArray(data) ? data.length : 0} records received; ${unique.length} unique stories shown.`);
                }
            })
            .catch((err) => { if (!cancelled) setError(err.message || "Unable to load Formula One news."); })
            .finally(() => { if (!cancelled) setLoading(false); });
        return () => { cancelled = true; };
    }, []);

    return (
        <main className="news-page">
            <header className="news-heading">
                <p className="eyebrow">THE PADDOCK BRIEFING</p>
                <h1>Latest F1 News</h1>
                <p>Recent Formula One stories from across the grid.</p>
            </header>
            {loading && <p className="page-status">Loading the latest stories...</p>}
            {error && <p className="page-error" role="alert">{error}</p>}
            {!loading && !error && news.length === 0 && <p className="page-status">No news articles are available right now.</p>}
            <div className="news-grid">
                {news.map((article, index) => (
                    <NewsCard key={article.id || article.url || `news-${index}`} article={article} />
                ))}
            </div>
        </main>
    );
}
