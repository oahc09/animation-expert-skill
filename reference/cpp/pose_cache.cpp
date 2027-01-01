#include "pose_cache.hpp"
#include <algorithm>
#include <stdexcept>
namespace anim {
namespace {
bool same(CacheLayer kind,const PlaybackStamp& a,const PlaybackStamp& b){
    if(a.clip!=b.clip||a.clipVersion!=b.clipVersion||a.phaseUs!=b.phaseUs||
       a.resourceGeneration!=b.resourceGeneration)return false;
    if(kind==CacheLayer::Cursor)return true;
    if(a.rig!=b.rig||a.rigVersion!=b.rigVersion||a.blend!=b.blend||a.blendVersion!=b.blendVersion||
       a.driverIdentity!=b.driverIdentity||a.inputVersion!=b.inputVersion||a.externalIK!=b.externalIK||a.physics!=b.physics||a.nested!=b.nested)return false;
    if(kind==CacheLayer::LocalPose)return true;
    if(a.skin!=b.skin||a.skinVersion!=b.skinVersion)return false;
    if(kind==CacheLayer::Palette)return true;
    return a.topology==b.topology&&a.topologyVersion==b.topologyVersion;
}
}
PoseCache::Lease PoseCache::acquire(CacheLayer layer,const PlaybackStamp& k,bool forceReal,const std::function<CacheBytes()>& build){
    if(!build||k.clip.empty())throw std::invalid_argument("missing clip or builder");
    sweep();
    // No approximation of sub-frame actions; final geometry is not shareable for a dynamic instance.
    if(forceReal||k.shorterThanSample||
       (layer!=CacheLayer::Cursor&&k.driverIdentity.empty()&&(k.externalIK||k.physics||k.nested||k.inputVersion))||(layer==CacheLayer::Geometry&&(k.externalIK||k.physics||k.nested))){
        ++stats.bypasses;return std::make_shared<const CacheBytes>(build());
    }
    for(auto& row:rows)if(!row.retired&&row.layer==layer&&same(layer,row.stamp,k)){
        ++stats.hits;row.lastUse=++counter;return row.payload;
    }
    ++stats.misses;
    auto blob=std::make_shared<const CacheBytes>(build());
    if(blob->size()>budget){++stats.bypasses;return blob;}
    auto available=[&]{return blob->size()<=budget-stats.resident;};
    while(!available()){
        auto lru=rows.end();
        for(auto it=rows.begin();it!=rows.end();++it)
            if(it->payload.use_count()==1&&(lru==rows.end()||it->lastUse<lru->lastUse))lru=it;
        if(lru==rows.end()){++stats.bypasses;return blob;}
        stats.resident-=lru->payload->size();rows.erase(lru);++stats.evictions;
    }
    stats.resident+=blob->size();stats.peak=std::max(stats.peak,stats.resident);
    rows.push_back({layer,k,blob,++counter,false});return blob;
}
void PoseCache::sweep(){
    for(auto it=rows.begin();it!=rows.end();){
        if(it->retired&&it->payload.use_count()==1){stats.resident-=it->payload->size();it=rows.erase(it);++stats.evictions;}
        else ++it;
    }
}
void PoseCache::invalidateGeneration(std::uint64_t current){
    for(auto& row:rows)if(row.stamp.resourceGeneration!=current)row.retired=true;
    sweep();
}
CacheCounters PoseCache::counters()const{return stats;}
}
