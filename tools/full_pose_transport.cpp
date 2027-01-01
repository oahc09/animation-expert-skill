#include "pose_cache.hpp"
#include <json.hpp>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
using namespace anim;using J=nlohmann::json;
int main(int argc,char** argv) try{
 if(argc!=5)throw std::invalid_argument("full_pose_transport request.json source.f32 packed.f32 result.json");
 J req;std::ifstream(argv[1])>>req;std::size_t stride=req.at("rowBytes"),total=req.at("frameCount"),count=req.at("count");
 if(!stride||stride>2*1024*1024||total!=65||count<1||count>64)throw std::invalid_argument("invalid payload dimensions");
 std::ifstream in(argv[2],std::ios::binary|std::ios::ate);if(!in||static_cast<std::size_t>(in.tellg())!=stride*total)throw std::runtime_error("source payload length mismatch");
 in.seekg(0);CacheBytes src(stride*total);in.read(reinterpret_cast<char*>(src.data()),src.size());
 bool bake=req.at("baked"),stagger=req.at("stagger");auto layer=bake?CacheLayer::Geometry:CacheLayer::Palette;
 const std::size_t budget=stride*total;PoseCache cache(budget);std::map<int,int> index;int calls=0;J slots=J::array();
 std::ofstream packed(argv[3],std::ios::binary);if(!packed)throw std::runtime_error("cannot create packed payload");
 for(int pass=0;pass<4;pass++)for(std::size_t i=0;i<count;i++){
  const int at=stagger?1+int(i% (total-1)):19;
  J pair=J::array();for(int time:{at-1,at}){
   if(time<0||std::size_t(time)>=total)throw std::invalid_argument("frame outside source");
   PlaybackStamp s;s.rig="CC0-RobotExpressive";s.clip="Dance";s.phaseUs=std::int64_t(time)*1000000/30;s.skin="source";s.topology="19-primitives";s.resourceGeneration=1;
   auto get=[&](){return CacheBytes(src.begin()+time*stride,src.begin()+(time+1)*stride);};
   auto lease=cache.acquire(layer,s,false,[&](){++calls;return get();});
   if(*lease!=*cache.acquire(layer,s,true,get))throw std::runtime_error("cache differs from bypass");
   if(!index.count(time)){index[time]=int(index.size());packed.write(reinterpret_cast<const char*>(lease->data()),lease->size());}
   pair.push_back(index.at(time));
  }
  if(pass==0)slots.push_back(pair);else if(slots[i]!=pair)throw std::runtime_error("pass changed history");
 }
 packed.close();auto c=cache.counters();J d={{"layer",bake?"geometry":"palette"},{"rows",index.size()},{"matrixOrGeometryWrites",calls},{"packetBytes",index.size()*stride},{"instancePairs",slots},{"hits",c.hits},{"misses",c.misses},{"bypassOracleReads",c.bypasses},{"payloadResident",c.resident},{"payloadPeak",c.peak},{"budget",budget}};
 std::ofstream(argv[4])<<d.dump()<<'\n';
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
