#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>
namespace anim {
enum class CacheLayer : unsigned { Cursor, LocalPose, Palette, Geometry };
struct PlaybackStamp {
    std::string clip,rig,skin,topology,blend,driverIdentity;
    std::int64_t phaseUs=0;
    std::uint64_t clipVersion=0,rigVersion=0,skinVersion=0,topologyVersion=0,blendVersion=0,inputVersion=0,resourceGeneration=0;
    bool externalIK=false,physics=false,nested=false,shorterThanSample=false;
};
using CacheBytes=std::vector<std::uint8_t>;
struct CacheCounters { std::size_t hits=0,misses=0,bypasses=0,evictions=0,resident=0,peak=0; };
// Bounded payload size includes retained in-flight generations. CPU container overhead is not a VRAM estimate.
class PoseCache {
public:
    using Lease=std::shared_ptr<const CacheBytes>;
    explicit PoseCache(std::size_t byteBudget):budget(byteBudget){}
    Lease acquire(CacheLayer layer,const PlaybackStamp& stamp,bool forceReal,const std::function<CacheBytes()>& build);
    void invalidateGeneration(std::uint64_t current);
    CacheCounters counters() const;
private:
    struct Entry {
        CacheLayer layer; PlaybackStamp stamp; Lease payload;
        std::uint64_t lastUse; bool retired;
    };
    std::size_t budget;
    std::uint64_t counter=0;
    CacheCounters stats;
    std::vector<Entry> rows;
    void sweep();
};
}
