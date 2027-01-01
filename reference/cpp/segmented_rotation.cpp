#include "segmented_rotation.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace anim {
namespace {
using Buf=std::vector<std::uint8_t>;
void put(Buf& b,std::uint64_t n,int bytes) {for(int i=0;i<bytes;++i){b.push_back(n&255);n>>=8;}}
std::uint64_t get(const Buf& b,size_t& p,int n) {
    if(p>b.size() || b.size()-p<size_t(n))throw std::invalid_argument("truncated segment");
    std::uint64_t v=0;for(int i=0;i<n;++i)v|=std::uint64_t(b[p++])<<(8*i);return v;
}
struct Writer {
    Buf& bytes;std::uint64_t pending=0;unsigned count=0;
    void bits(unsigned n,unsigned width) {
        pending|=std::uint64_t(n)<<count;count+=width;
        while(count>=8){bytes.push_back(pending&255);pending>>=8;count-=8;}
    }
    void finish(){if(count)bytes.push_back(pending&255);}
};
struct Reader {
    const Buf& bytes;size_t pos,end;std::uint64_t pending=0;unsigned count=0;
    unsigned bits(unsigned width) {
        while(count<width){if(pos>=end)throw std::invalid_argument("truncated bits");pending|=std::uint64_t(bytes[pos++])<<count;count+=8;}
        unsigned v=unsigned(pending&((1u<<width)-1));pending>>=width;count-=width;return v;
    }
};
Buf record(const Track& t,size_t first,size_t end,unsigned width) {
    size_t n=end-first;auto start=t.times[first],span=t.times[end-1]-start;
    Buf out;put(out,n,1);put(out,width,1);put(out,start,8);put(out,span,8);
    int prev=-1;
    for(size_t i=first;i<end;++i){
        unsigned tick=span?unsigned(std::lround(65535.*double(t.times[i]-start)/span)):0;
        if(int(tick)<=prev)throw std::invalid_argument("colliding time ticks");
        put(out,tick,2);prev=int(tick);
    }
    unsigned max=(1u<<width)-1;Writer w{out};
    for(size_t i=first;i<end;++i) {
        auto q=t.values[i];double len=glm::length(q);
        if(!std::isfinite(len)||len<1e-12)throw std::invalid_argument("invalid rotation");
        q/=len;unsigned pivot=0;for(unsigned j=1;j<4;++j)if(std::abs(q[j])>std::abs(q[pivot]))pivot=j;
        if(q[pivot]<0)q=-q;
        w.bits(pivot,2);
        for(unsigned j=0;j<4;++j)if(j!=pivot)
            w.bits(unsigned(std::lround(max*std::clamp(.5+q[j]/std::sqrt(2.),0.,1.))),width);
    }
    w.finish();return out;
}
void appendDecoded(const Buf& data,size_t& p,Track& res) {
    unsigned n=unsigned(get(data,p,1)),width=unsigned(get(data,p,1));
    if(!n||n>16||width<6||width>16||width%2)throw std::invalid_argument("invalid segment attributes");
    auto rawStart=get(data,p,8),rawSpan=get(data,p,8),limit=std::uint64_t(std::numeric_limits<Time>::max());
    if(rawStart>limit || rawSpan>limit-rawStart || (n>1 && !rawSpan) || (n==1 && rawSpan))
        throw std::invalid_argument("invalid segment time");
    auto start=Time(rawStart),span=Time(rawSpan);unsigned max=(1u<<width)-1;
    for(unsigned i=0;i<n;++i){
        unsigned tick=unsigned(get(data,p,2));
        if((i==0 && tick!=0)||(n>1 && i+1==n && tick!=65535))throw std::invalid_argument("invalid boundary tick");
        Time dt=span/65535*tick+((span%65535)*tick+32767)/65535,at=start+dt;
        if(!res.times.empty()&&at<=res.times.back())throw std::invalid_argument("non-increasing segment times");
        res.times.push_back(at);
    }
    size_t len=(size_t(n)*(2+3*width)+7)/8;
    if(len>data.size()-p)throw std::invalid_argument("truncated segment values");
    Reader r{data,p,p+len};p+=len;
    for(unsigned i=0;i<n;++i){
        unsigned pivot=r.bits(2);V4 q(0);double sum=0;
        for(unsigned j=0;j<4;++j)if(j!=pivot){q[j]=std::sqrt(2.)*(double(r.bits(width))/max-.5);sum+=q[j]*q[j];}
        if(sum>1.0001)throw std::invalid_argument("invalid smallest-three norm");
        q[pivot]=std::sqrt(std::max(0.,1.-sum));q=glm::normalize(q);
        if(!res.values.empty()&&glm::dot(res.values.back(),q)<0)q=-q;
        res.values.push_back(q);
    }
    if(r.pending)throw std::invalid_argument("nonzero tail padding");
}
}
Track SegmentedRotations::decode(std::size_t node) const {
    Track t{node,Property::Rotation,Interpolation::Linear};size_t p=0;
    if(data.empty())throw std::invalid_argument("empty segments");
    while(p<data.size())appendDecoded(data,p,t);
    return t;
}
std::optional<SegmentedRotations> SegmentedRotations::encode(const Track& t,const std::function<bool(const Track&)>& accept) {
    if(t.property!=Property::Rotation || t.interpolation!=Interpolation::Linear || t.values.size()!=t.times.size() || t.times.size()<2)
        return std::nullopt;
    SegmentedRotations out;Track trial=t;
    for(size_t first=0;first<t.times.size();first+=16) {
        size_t end=std::min(t.times.size(),first+16);bool ok=false;
        for(unsigned w:{6u,8u,10u,12u,14u,16u}) {
            try {
                auto raw=record(t,first,end,w);SegmentedRotations only;only.data=raw;auto q=only.decode(t.node);
                std::copy(q.times.begin(),q.times.end(),trial.times.begin()+first);
                std::copy(q.values.begin(),q.values.end(),trial.values.begin()+first);
                if(!accept(trial))continue;
                out.data.insert(out.data.end(),raw.begin(),raw.end());out.precision.push_back(w);ok=true;break;
            }catch(const std::invalid_argument&){continue;}
        }
        if(!ok)return std::nullopt; // caller keeps its prior full-precision track
    }
    if(!accept(out.decode(t.node)))return std::nullopt;
    return out;
}
}
