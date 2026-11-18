import { useState, useEffect } from "react";
import { useParams } from "react-router-dom";
import { getArticle } from "../services/api";

function Article() {

    const { id } = useParams();

    const [article, setArticle] = useState(null);

    useEffect(() => {
        getArticle(id).then((data) => {
            console.log(data);   // <-- Add this
            setArticle(data);
        });
    }, [id]);

    if (!article) {
        return <h1>Loading...</h1>;
    }

    return (
        <div className="article-card">

            <h2>{article.title}</h2>

            {article.image && (
                <img
                    src={article.image}
                    alt={article.title}
                />
            )}

            <h2>{article.description}</h2>

            <p>{article.source}</p>

            <p>{article.published}</p>

            <a
                href={article.url}
                target="_blank"
                rel="noopener noreferrer"
            >
                Read Original Article →
            </a>

        </div>
    );
}

export default Article;