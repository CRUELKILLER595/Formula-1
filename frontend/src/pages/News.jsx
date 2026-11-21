
import "./News.css";
import { getNews } from "../services/api";
import NewsCard from "../components/NewsCard";
import { useEffect, useState } from "react";

// Normalize text so punctuation and whitespace differences do not
// make the same syndicated article appear to be a different story.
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

// Remove tracking parameters and fragments from article URLs.
function normalizeUrl(value) {
    if (!value || typeof value !== "string") return "";

    try {
        const url = new URL(value.trim());

        url.hostname = url.hostname.replace(/^www\./i, "").toLowerCase();
        url.hash = "";

        for (const key of [...url.searchParams.keys()]) {
            if (/^(utm_.+|fbclid|gclid|ocid|ref|source)$/i.test(key)) {
                url.searchParams.delete(key);
            }
        }

        url.pathname = url.pathname.replace(/\/+$/, "");

        return url.toString().replace(/\/$/, "");
    } catch {
        return value.trim().toLowerCase().replace(/\/+$/, "");
    }
}

// Remove exact duplicate and syndicated copies while preserving
// the first occurrence of each story.
function deduplicateNews(articles) {
    const seen = new Set();
    const uniqueArticles = [];

    for (const article of articles) {
        if (!article || typeof article !== "object") continue;

        const title = normalizeText(article.title || article.headline);
        const description = normalizeText(article.description);
        const content = normalizeText(article.content);

        const articleUrl = normalizeUrl(
            article.url ||
            article.link ||
            article.article_url ||
            article.web_url
        );

        const fingerprints = [];

        if (articleUrl) {
            fingerprints.push(`url:${articleUrl}`);
        }

        // Full content catches copies published by different websites.
        if (content.length >= 100) {
            fingerprints.push(`content:${content}`);
        }

        // Title + description catches copies whose content differs slightly.
        if (title && description.length >= 40) {
            fingerprints.push(`title-description:${title}|${description}`);
        }

        // Use description alone only when no usable title or content exists.
        if (!title && content.length < 100 && description.length >= 140) {
            fingerprints.push(`description:${description}`);
        }

        const isDuplicate = fingerprints.some(key => seen.has(key));

        if (isDuplicate) continue;

        fingerprints.forEach(key => seen.add(key));
        uniqueArticles.push(article);
    }

    return uniqueArticles;
}

function News() {
    const [news, setNews] = useState([]);

    useEffect(() => {
        let cancelled = false;

        getNews()
            .then(data => {
                const articles = Array.isArray(data) ? data : [];
                const uniqueArticles = deduplicateNews(articles);

                if (!cancelled) {
                    setNews(uniqueArticles);

                    console.log(
                        `[News] Received ${articles.length} articles; displaying ${uniqueArticles.length} unique stories.`
                    );
                }
            })
            .catch(error => {
                if (!cancelled) {
                    console.error("Error fetching news:", error);
                }
            });

        return () => {
            cancelled = true;
        };
    }, []);

    return (
        <div className="news">
            <div className="news-grid">
                {news.map((article, index) => (
                    <NewsCard
                        key={article.id || article.url || `news-${index}`}
                        article={article}
                    />
                ))}
            </div>
        </div>
    );
}

export default News;
