import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getArticle } from "../services/api";
import "./Article.css";

function formatPublished(value) {
  if (!value) return "Publication date unavailable";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "long",
    timeStyle: "short",
  }).format(date);
}

function Article() {
  const { id } = useParams();
  const [article, setArticle] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    setArticle(null);

    getArticle(id)
      .then((data) => {
        if (!cancelled) {
          if (!data || data.error) {
            setError(data?.error || "This article could not be found.");
          } else {
            setArticle(data);
          }
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err?.message || "Unable to load this article.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [id]);

  const image = article?.image || article?.imageUrl || article?.image_url || "";
  const published = useMemo(
    () => formatPublished(article?.published || article?.publishedAt || article?.published_at),
    [article?.published, article?.publishedAt, article?.published_at]
  );

  if (loading) {
    return (
      <main className="article-page">
        <div className="article-status" role="status">Loading article…</div>
      </main>
    );
  }

  if (error || !article) {
    return (
      <main className="article-page">
        <div className="article-status article-status--error" role="alert">
          <p>{error || "This article could not be found."}</p>
          <Link to="/news" className="article-back-link">Back to news</Link>
        </div>
      </main>
    );
  }

  const title = article.title || article.headline || "Formula One news";
  const source = article.source || article.publisher || article.domain || "News source";
  const summary = article.description || article.summary || "";
  const body = typeof article.content === "string" ? article.content.trim() : "";
  const paragraphs = body
    .split(/\r?\n{1,}/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean);
  const originalUrl = article.url || article.link || article.article_url || "";

  return (
    <main className="article-page">
      <div className="article-breadcrumbs">
        <Link to="/news">News</Link>
        <span aria-hidden="true">/</span>
        <span>Article</span>
      </div>

      <article className="article-shell">
        <header className="article-header">
          <p className="article-eyebrow">TRACKSIDE · PADDOCK REPORT</p>
          <h1>{title}</h1>
          {summary && <p className="article-deck">{summary}</p>}
          <div className="article-meta">
            <span>{source}</span>
            <span aria-hidden="true">·</span>
            <time>{published}</time>
          </div>
        </header>

        {image && (
          <figure className="article-figure">
            <img src={image} alt={title} loading="eager" />
            {article.imageCaption && <figcaption>{article.imageCaption}</figcaption>}
          </figure>
        )}

        {paragraphs.length > 0 && (
          <section className="article-body" aria-label="Article content">
            {paragraphs.map((paragraph, index) => (
              <p key={`${index}-${paragraph.slice(0, 24)}`}>{paragraph}</p>
            ))}
          </section>
        )}

        <footer className="article-footer">
          <span>Originally published by {source}</span>
          {originalUrl && (
            <a href={originalUrl} target="_blank" rel="noopener noreferrer">
              Read original article <span aria-hidden="true">↗</span>
            </a>
          )}
        </footer>
      </article>
    </main>
  );
}

export default Article;
