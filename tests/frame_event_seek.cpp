#include "frame.hpp"
#include "rig_checks.hpp"
#include <algorithm>
#include <chrono>
#include <random>

using namespace anim;
int main(int argc,char** argv)try{
    constexpr unsigned W=24,H=18,N=60;std::vector<Time> ds,starts{0};std::vector<Pixels> raw;std::vector<Patch> deltas;
    Pixels prev(W*H);for(unsigned i=0;i<N;++i){
        ds.push_back(13000+((i*31)%5)*1000);starts.push_back(starts.back()+ds.back());
        Pixels frame(W*H);int xx=1+int(i*3%(W-4)),yy=1+int(i*5%(H-4));
        for(int y=yy;y<yy+3;++y)for(int x=xx;x<xx+3;++x)frame[y*W+x]={120,60,std::uint8_t(i),i%2?std::uint8_t(180):std::uint8_t(240)};
        int l=W,b=0,t=H,r=0;for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x)
            if(i%10==0 || !(frame[y*W+x]==prev[y*W+x])){l=std::min(l,int(x));r=std::max(r,int(x));t=std::min(t,int(y));b=std::max(b,int(y));}
        Patch p{l,t,r-l+1,b-t+1,false,Dispose::Keep,{}};
        for(int y=t;y<=b;++y)for(int x=l;x<=r;++x)p.pixels.push_back(frame[y*W+x]);
        raw.push_back(frame);deltas.push_back(std::move(p));prev=frame;
    }
    std::vector<Time> marks={0,starts[11],starts[30],starts[30],starts[52]};auto D=starts.back();
    EventfulFrames fast(ds,marks,W,H,W*H*4*7),cold(ds,marks,W,H,W*H*4*3);
    auto dec=[&](size_t i){return deltas.at(i);};
    std::mt19937 rng(1924);Time last=0;size_t nr=0,events=0;std::vector<double> seek;
    for(int z=0;z<320;++z){
        Time to=z<60?starts[z]:(z<120?starts[119-z]:(int(rng()%5000)-2500)*1000LL);
        bool silent=z%7==3;auto a=std::chrono::steady_clock::now();auto f=fast.present(to,silent,dec);
        auto b=std::chrono::steady_clock::now();if(z>=120)seek.push_back(std::chrono::duration<double,std::micro>(b-a).count());
        auto c=cold.present(to,silent,dec);Time local=(to%D+D)%D;size_t expected=std::upper_bound(starts.begin(),starts.end(),local)-starts.begin()-1;
        std::vector<Time> ref;if(!silent){
            for(int loop=-4;loop<=4;++loop)for(Time m:marks){Time when=loop*D+m;
                if((to>=last && last<when && when<=to)||(to<last && to<=when && when<last))ref.push_back(when);}
            if(to<last)std::reverse(ref.begin(),ref.end());
        }
        CHECK(f.frame==expected && f.pixels==raw[expected] && c.pixels==raw[expected]);
        CHECK(f.events.times==ref && c.events.times==ref && f.events.total==ref.size());++nr;events+=ref.size();last=to;
    }
    EventfulFrames retry(ds,marks,W,H,W*H*4*3);bool fail=false;
    try{retry.present(D+starts[52],false,[&](size_t){throw std::runtime_error("decode failure");return deltas[0];});}
    catch(const std::runtime_error&){fail=true;}CHECK(fail);
    auto after=retry.present(D+starts[52],false,dec);CHECK(after.events.total==9);
    std::sort(seek.begin(),seek.end());
    if(argc==2){std::ofstream out(argv[1]);out<<"{\n  \"scope\": \"host CPU; VFR 60 source RGBA frames; two checkpoint budgets; duplicate marks and negative time\",\n"
        <<"  \"logicalOperations\": "<<nr<<", \"checkedEventOccurrences\": "<<events<<", \"randomSeekRuns\": "<<seek.size()
        <<", \"seekP95us\": "<<seek[seek.size()*95/100]<<", \"maxSeekUs\": "<<seek.back()<<", \"decodeFailureRetryEvents\": "<<after.events.total<<"\n}\n";}
    std::cout<<nr<<" pixel/event comparisons, "<<events<<" correctly ordered hits\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
