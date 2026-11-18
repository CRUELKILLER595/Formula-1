import "./News.css"
import {getNews}from"../services/api"
import NewsCard from "../components/NewsCard"
import{
    useEffect,
    useState
}from "react"
function News(){
    const[News,setNews]=useState([])
    useEffect(()=>{
        getNews()
        .then((data)=>{
            console.log(data)
            setNews(data)
      })
        .catch((error)=>
        {
            console.error("Error fetching news",error)
        })

    },[])

return(
<div className="news">
<div className="news-grid"
>{

  News.map(article => (

                        <NewsCard
                            key={article.id}
                            article={article}
                        />

                    ))

                }






</div>
</div>

)

}
export default News