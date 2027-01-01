#include "frame.hpp"
#include <webp/demux.h>
#include <memory>
#include <climits>
#include <utility>
#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_PNG
#define STBI_NO_STDIO
#include <stb_image.h>

namespace anim {
static_assert(sizeof(RGBA)==4);
Patch decodePng(const Bytes& bytes) {
    if (bytes.empty() || bytes.size()>INT_MAX) throw std::invalid_argument("PNG size");
    int w,h,n;
    std::unique_ptr<stbi_uc,decltype(&stbi_image_free)> data(
        stbi_load_from_memory(bytes.data(),int(bytes.size()),&w,&h,&n,4),stbi_image_free);
    if (!data) throw std::invalid_argument("invalid PNG");
    Pixels result(std::size_t(w)*h);
    for (std::size_t i=0;i<result.size();++i) {
        const auto p=data.get()+4*i;
        result[i]=RGBA::premultiply({p[0],p[1],p[2],p[3]});
    }
    return {0,0,w,h,false,Dispose::Keep,std::move(result)};
}
WebPAdapter::WebPAdapter(Bytes encoded): data(std::move(encoded)) {
    WebPData input{data.data(),data.size()};
    demux=WebPDemux(&input);
    if (!demux) throw std::invalid_argument("invalid WebP");
}
WebPAdapter::~WebPAdapter() { WebPDemuxDelete(static_cast<WebPDemuxer*>(demux)); }
int WebPAdapter::width() const {return WebPDemuxGetI(static_cast<WebPDemuxer*>(demux),WEBP_FF_CANVAS_WIDTH);}
int WebPAdapter::height() const {return WebPDemuxGetI(static_cast<WebPDemuxer*>(demux),WEBP_FF_CANVAS_HEIGHT);}
int WebPAdapter::count() const {return WebPDemuxGetI(static_cast<WebPDemuxer*>(demux),WEBP_FF_FRAME_COUNT);}
Patch WebPAdapter::decode(std::size_t index,Time* durationUs) const {
    WebPIterator it{};
    if (index>=std::size_t(count()) || !WebPDemuxGetFrame(static_cast<WebPDemuxer*>(demux),int(index)+1,&it))
        throw std::out_of_range("WebP frame");
    std::unique_ptr<WebPIterator,decltype(&WebPDemuxReleaseIterator)> guard(&it,WebPDemuxReleaseIterator);
    Patch p{it.x_offset,it.y_offset,it.width,it.height,it.blend_method==WEBP_MUX_BLEND,
            it.dispose_method==WEBP_MUX_DISPOSE_BACKGROUND?Dispose::Background:Dispose::Keep,{}};
    p.pixels.resize(std::size_t(p.w)*p.h);
    if (!WebPDecodeRGBAInto(it.fragment.bytes,it.fragment.size,
            reinterpret_cast<uint8_t*>(p.pixels.data()),p.pixels.size()*4,p.w*4))
        throw std::runtime_error("WebP decode failed");
    for (auto& px:p.pixels) px=RGBA::premultiply(px);
    if (durationUs) *durationUs=Time(it.duration)*1000;
    return p;
}
}
