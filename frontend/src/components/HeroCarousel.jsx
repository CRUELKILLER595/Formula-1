import {
Swiper,
SwiperSlide
}
from "swiper/react"

import {
Navigation
}
from "swiper/modules"

import "swiper/css"
import "swiper/css/navigation"

import {
images
}
from "./heroImages"

function HeroCarousel(){

return(

<Swiper
modules={[Navigation]}
navigation
spaceBetween={50}
slidesPerView={1}
>

{
images.map(
(image,index)=>(

<SwiperSlide
key={index}
>

<div className="hero">

<img
src={image.img}
alt={
image.title
}
/>

<div className="overlay">

<h2>
{image.title}
</h2>

</div>

</div>

</SwiperSlide>

)
)

}

</Swiper>

)

}

export default HeroCarousel