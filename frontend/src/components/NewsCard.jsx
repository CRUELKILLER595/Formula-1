 import {Link} from "react-router-dom"
 import "./NewsCard.css"
 function NewsCard ({article}){
 return(
   <Link
to={`/news/${article.id}`}
>
    <div className="news-card">
<img
src={article.image}
alt={article.title}
onError={(e)=>{
    console.log("error fetching image",e)
}}
className="news-image"
/>
<div className="news-content">
    <h2>{article.title}</h2>
    <p>{article.description}</p>
    <span>
        {article.source}{article.published}
    </span>
     
</div>
    </div>
    </Link>
 );

 }
  export default NewsCard