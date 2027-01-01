#include "frame.hpp"
#include <webp/demux.h>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <memory>
#include <random>
#include <string>
using namespace anim;
#define CHECK(x) do { if (!(x)) throw std::runtime_error(#x); } while(false)

Bytes read(const std::string& path) {
    std::ifstream f(path,std::ios::binary);
    if(!f) throw std::runtime_error("missing "+path);
    return Bytes(std::istreambuf_iterator<char>(f),{});
}
void sampling(const std::string& root) {
    FrameSampler s({40000,80000,30000});
    int expected[]={0,0,1,1,2,2,0}, i=0;
    for (Time t:{0,39,40,119,120,149,150}) CHECK(s.sample(t*1000)==expected[i++]);
    CHECK(s.sample(150000,Playback::Once)==2 && s.sample(-1)==2);
    CHECK(s.sample(150000,Playback::PingPong)==2 && s.sample(261000,Playback::PingPong)==0);
    auto fixed=FrameSampler::fixed(7,30);
    CHECK(fixed.sample(33333)==0 && fixed.sample(33334)==1 && fixed.sample(-1)==6);
    CHECK(fixed.sample(3600000000LL)==108000%7);
    try {FrameSampler invalid({1,0}); CHECK(false);} catch(const std::invalid_argument&) {}
    auto tile=decodePng(read(root+"/atlas.png"));
    CHECK(tile.w==128 && tile.h==96);
    Atlas a{40,12,48,72,96,80,12,16,{48,40},true};
    auto anchor=a.local({64,48}), corner=a.local({88,12});
    CHECK(anchor.x==0 && anchor.y==0 && corner.x==-36 && corner.y==-24);
    CHECK(tile.pixels[48*128+64].r==255);
}
void disposal() {
    const RGBA blue{0,0,255,255},red{128,0,0,128},purple{128,0,127,255};
    std::vector<Patch> patches{
        {0,0,2,2,false,Dispose::Keep,Pixels(4,blue)},
        {0,0,1,1,true,Dispose::Previous,{red}},
        {1,1,1,1,false,Dispose::Background,{red}},
        {0,1,1,1,false,Dispose::Keep,{red}}};
    CanvasCompositor c(2,2,64);
    auto decode=[&](std::size_t i){return patches.at(i);};
    CHECK(c.seek(1,decode)==Pixels({purple,blue,blue,blue}));
    CHECK(c.seek(2,decode)==Pixels({blue,blue,blue,red}));
    CHECK(c.seek(3,decode)==Pixels({blue,blue,red,{}}));
    CachePlanner plan(1264,2800,64*1024*1024);
    CHECK(plan.canvasBytes==14156800 && plan.checkpoints==1);
    std::cout<<"canvas="<<plan.canvasBytes<<" minimum="<<plan.minimum<<" checkpoints="<<plan.checkpoints<<"\n";
    try {CachePlanner bad(1264,2800,64*1024*1024,2*plan.canvasBytes); CHECK(false);}
    catch(const std::length_error&) {}
    UploadGeneration generation;
    auto old=generation.replace();
    for(int i=0;i<100;++i) CHECK(generation.accepts(generation.replace()) && !generation.accepts(old));
}
void webp(const std::string& root) {
    auto bytes=read(root+"/quadrants.webp");
    WebPAdapter adapter(bytes);
    CHECK(adapter.width()==128 && adapter.height()==128 && adapter.count()==12);
    WebPData data{bytes.data(),bytes.size()};
    std::unique_ptr<WebPAnimDecoder,decltype(&WebPAnimDecoderDelete)> ref(
        WebPAnimDecoderNew(&data,nullptr),WebPAnimDecoderDelete);
    CHECK(ref);
    std::vector<Pixels> gold;
    int timestamp=0, partial=0;
    while(WebPAnimDecoderHasMoreFrames(ref.get())) {
        uint8_t* ptr=nullptr;
        CHECK(WebPAnimDecoderGetNext(ref.get(),&ptr,&timestamp));
        Pixels image(128*128);
        for(auto& px:image) {
            px=RGBA::premultiply({ptr[0],ptr[1],ptr[2],ptr[3]});
            ptr+=4;
        }
        gold.push_back(std::move(image));
    }
    CHECK(gold.size()==12 && timestamp==600);
    CanvasCompositor canvas(128,128,5*128*128*4);
    auto decode=[&](std::size_t i){
        Time duration;
        auto patch=adapter.decode(i,&duration);
        constexpr int times[]={40000,80000,30000};
        CHECK(duration==times[i%3]);
        partial+=patch.w*patch.h<128*128;
        return patch;
    };
    std::mt19937 rng(42);
    for(int i=0;i<100;++i) {
        auto n=rng()%12;
        CHECK(canvas.seek(n,decode)==gold[n]);
    }
    CHECK(partial>0);
    std::cout<<"100 seeks matched, partial decodes="<<partial<<"\n";
}
int main(int argc,char** argv) try {
    CHECK(argc==2);
    sampling(argv[1]);
    disposal();
    webp(argv[1]);
} catch(const std::exception& e) { std::cerr<<e.what()<<"\n"; return 1; }
