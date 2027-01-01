#include "gltf.hpp"
#include "curve.hpp"
#include <algorithm>
#include <cmath>
#include <memory>
#include <set>
#include <string_view>
#include <stdexcept>
#define CGLTF_IMPLEMENTATION
#include <cgltf.h>

namespace anim {
namespace {
void check(bool condition,std::string message) {
    if(!condition) throw std::invalid_argument("glTF: "+message);
}
V4 readVector(const cgltf_accessor* a,std::size_t i,cgltf_type type,bool integerAllowed=false) {
    check(a && a->type==type && i<a->count, "accessor shape/index");
    check(integerAllowed || a->component_type==cgltf_component_type_r_32f,"expected FLOAT");
    float v[4]={};
    check(cgltf_accessor_read_float(a,i,v,4),"accessor read");
    for(float c:v) check(std::isfinite(c),"nonfinite component");
    return {v[0],v[1],v[2],v[3]};
}
Quat quaternion(V4 v) {
    check(glm::length(v)>1e-12 && std::isfinite(glm::length(v)),"invalid rotation");
    return glm::normalize(Quat(v.w,v.x,v.y,v.z));
}
V4 vector(Quat q) {return {q.x,q.y,q.z,q.w};}
void validate(cgltf_data& d) {
    check(d.asset.version && std::string(d.asset.version)=="2.0","version");
    if(d.extensions_required_count) check(false,std::string("unsupported required extension ")+d.extensions_required[0]);
    for(std::size_t i=0;i<d.buffer_views_count;++i) {
        auto& v=d.buffer_views[i];
        check(v.buffer && v.offset<=v.buffer->size && v.size<=v.buffer->size-v.offset,"bufferView range");
        check(!v.stride || (v.stride>=4 && v.stride<=252 && v.stride%4==0),"byteStride");
    }
    for(std::size_t i=0;i<d.accessors_count;++i) {
        auto& a=d.accessors[i];
        auto size=cgltf_calc_size(a.type,a.component_type);
        auto align=cgltf_component_size(a.component_type);
        auto label="accessor "+std::to_string(i);
        check(size && align && a.count && a.buffer_view && !a.is_sparse,label+" unsupported layout");
        auto& v=*a.buffer_view;
        check(a.stride>=size && a.stride%align==0 && a.offset<=v.size &&
              (v.offset+a.offset)%align==0 && size<=v.size-a.offset &&
              a.count-1<=(v.size-a.offset-size)/a.stride,label+" stride/range");
    }
    check(cgltf_validate(&d)==cgltf_result_success,"validation failed (indices, hierarchy or channels)");
}
Track channel(const cgltf_data& d,const cgltf_animation_channel& c) {
    check(c.target_node && c.sampler && c.sampler->input && c.sampler->output,"missing channel data");
    Track track{};
    track.node=cgltf_node_index(&d,c.target_node);
    switch(c.target_path) {
        case cgltf_animation_path_type_translation:track.property=Property::Translation;break;
        case cgltf_animation_path_type_rotation:track.property=Property::Rotation;break;
        case cgltf_animation_path_type_scale:track.property=Property::Scale;break;
        default:check(false,"unsupported channel path");
    }
    auto& s=*c.sampler;
    switch(s.interpolation) {
        case cgltf_interpolation_type_step:track.interpolation=Interpolation::Step;break;
        case cgltf_interpolation_type_linear:track.interpolation=Interpolation::Linear;break;
        case cgltf_interpolation_type_cubic_spline:track.interpolation=Interpolation::Cubic;break;
        default:check(false,"interpolation");
    }
    auto type=track.property==Property::Rotation?cgltf_type_vec4:cgltf_type_vec3;
    for(std::size_t i=0;i<s.input->count;++i) {
        double us=readVector(s.input,i,cgltf_type_scalar).x*1e6;
        check(us>=0 && us<0x1p63,"time range");
        Time t=std::llround(us);
        check(!i || t>track.times.back(),"non-increasing time or microsecond collision at key "+std::to_string(i));
        track.times.push_back(t);
        if(track.interpolation==Interpolation::Cubic) {
            track.in.push_back(readVector(s.output,3*i,type));
            track.values.push_back(readVector(s.output,3*i+1,type));
            track.out.push_back(readVector(s.output,3*i+2,type));
        } else track.values.push_back(readVector(s.output,i,type));
        if(type==cgltf_type_vec4) quaternion(track.values.back());
    }
    return track;
}
SkinnedMesh mesh(const cgltf_data& d,cgltf_node& node,cgltf_primitive& prim) {
    SkinnedMesh m{};
    m.node=cgltf_node_index(&d,&node);
    m.skin=cgltf_skin_index(&d,node.skin);
    check(prim.type==cgltf_primitive_type_triangles,"expected triangles");
    auto positions=cgltf_find_accessor(&prim,cgltf_attribute_type_position,0);
    check(positions,"POSITION");
    for(std::size_t i=0;i<positions->count;++i) {
        m.positions.push_back(V3(readVector(positions,i,cgltf_type_vec3)));
        m.weights.emplace_back();
        double total=0;
        for(int k=0;;++k) {
            auto j=cgltf_find_accessor(&prim,cgltf_attribute_type_joints,k);
            auto w=cgltf_find_accessor(&prim,cgltf_attribute_type_weights,k);
            if(!j&&!w) break;
            check(j && w && j->type==cgltf_type_vec4 && !j->normalized &&
                  (j->component_type==cgltf_component_type_r_8u || j->component_type==cgltf_component_type_r_16u),
                  "JOINTS/WEIGHTS pair");
            check(w->component_type==cgltf_component_type_r_32f || (w->normalized &&
                  (w->component_type==cgltf_component_type_r_8u || w->component_type==cgltf_component_type_r_16u)),
                  "WEIGHTS component type");
            cgltf_uint indices[4];
            check(cgltf_accessor_read_uint(j,i,indices,4),"JOINTS read");
            auto values=readVector(w,i,cgltf_type_vec4,true);
            for(int c=0;c<4;++c) {
                check(indices[c]<node.skin->joints_count,"JOINTS index at vertex "+std::to_string(i));
                check(values[c]>=0,"negative weight");
                if(values[c]>0) m.weights.back().push_back({indices[c],values[c]});
                total+=values[c];
            }
        }
        check(total>0,"missing or zero weights");
    }
    auto n=prim.indices?prim.indices->count:positions->count;
    check(n%3==0,"triangle count");
    for(std::size_t i=0;i<n;++i) {
        auto index=prim.indices?cgltf_accessor_read_index(prim.indices,i):i;
        check(index<positions->count,"mesh index");
        m.indices.push_back(index);
    }
    return m;
}
}
Asset GltfAdapter::read(const std::string& bytes) {
    cgltf_options options{};
    cgltf_data* data=nullptr;
    check(cgltf_parse(&options,bytes.data(),bytes.size(),&data)==cgltf_result_success,"parse or index error");
    std::unique_ptr<cgltf_data,decltype(&cgltf_free)> guard(data,cgltf_free);
    auto& d=*data;
    for(std::size_t i=0;i<d.buffers_count;++i) {
        auto uri=d.buffers[i].uri;
        check(!uri || std::string_view(uri).substr(0,5)=="data:","use embedded buffers or GLB");
    }
    check(cgltf_load_buffers(&options,data,nullptr)==cgltf_result_success,"buffer load");
    validate(d);
    Asset result;
    auto& rig=result.rig;
    for(std::size_t i=0;i<d.nodes_count;++i) {
        auto& n=d.nodes[i];
        rig.ids.push_back(std::to_string(i)+":"+(n.name?n.name:""));
        rig.parent.push_back(n.parent?int(cgltf_node_index(data,n.parent)):-1);
        check(!n.has_matrix,"matrix node requires TRS conversion");
        auto r=n.rotation;
        rig.rest.push_back({{n.translation[0],n.translation[1],n.translation[2]},
            quaternion({r[0],r[1],r[2],r[3]}),{n.scale[0],n.scale[1],n.scale[2]}});
        rig.rest.back().matrix();
        if(n.mesh && n.skin) for(std::size_t j=0;j<n.mesh->primitives_count;++j)
            result.meshes.push_back(mesh(d,n,n.mesh->primitives[j]));
    }
    rig.prepare();
    for(std::size_t i=0;i<d.skins_count;++i) {
        auto& s=d.skins[i];
        auto ib=s.inverse_bind_matrices;
        check(s.joints_count && (!ib || (ib->count>=s.joints_count && ib->type==cgltf_type_mat4 &&
              ib->component_type==cgltf_component_type_r_32f)),"inverseBindMatrices");
        Skin skin;
        std::set<std::size_t> used;
        for(std::size_t j=0;j<s.joints_count;++j) {
            auto index=cgltf_node_index(data,s.joints[j]);
            check(used.insert(index).second,"duplicate joint");
            skin.joints.push_back(index);
            Mat m(1);
            if(ib) {
                float f[16];
                check(cgltf_accessor_read_float(ib,j,f,16),"inverseBind read");
                for(int k=0;k<16;++k) {
                    check(std::isfinite(f[k]),"invalid inverseBind");
                    m[k/4][k%4]=f[k];
                }
            }
            skin.inverseBind.push_back(m);
        }
        result.skins.push_back(std::move(skin));
    }
    for(std::size_t i=0;i<d.animations_count;++i) {
        auto& a=d.animations[i];
        Clip clip;
        if(a.name) clip.name=a.name;
        std::set<std::pair<std::size_t,Property>> used;
        for(std::size_t j=0;j<a.channels_count;++j) {
            auto track=channel(d,a.channels[j]);
            check(used.emplace(track.node,track.property).second,"duplicate channel");
            clip.tracks.push_back(std::move(track));
        }
        result.clips.push_back(std::move(clip));
    }
    return result;
}

Pose PoseSampler::sample(const Rig& rig,const Clip& clip,Time t,bool cached) {
    if(cached && (owner!=&clip || version!=clip.version || cursors.size()!=clip.tracks.size())) {
        owner=&clip;
        version=clip.version;
        cursors.assign(clip.tracks.size(),0);
    }
    Pose pose=rig.rest;
    for(std::size_t k=0;k<clip.tracks.size();++k) {
        auto& tr=clip.tracks[k];
        auto& times=tr.times;
        check(!times.empty() && tr.values.size()==times.size(),"track length");
        auto time=std::clamp(t,times.front(),times.back());
        auto i=cached?cursors[k]:0;
        if(!cached || i>=times.size() || time<times[i] || (i+1<times.size() && time>=times[i+1]))
            i=std::upper_bound(times.begin(),times.end(),time)-times.begin()-1;
        if(cached) cursors[k]=i;
        V4 v=tr.values[i];
        if(i+1<times.size() && tr.interpolation!=Interpolation::Step) {
            auto dt=times[i+1]-times[i];
            double u=double(time-times[i])/dt;
            auto next=tr.values[i+1];
            if(tr.interpolation==Interpolation::Cubic) {
                for(int c=0;c<4;++c)
                    v[c]=CurveSampler::hermite(u,dt/1e6,v[c],next[c],tr.out.at(i)[c],tr.in.at(i+1)[c]);
            } else if(tr.property==Property::Rotation) {
                auto a=quaternion(v), b=quaternion(next);
                if(glm::dot(a,b)<0) b=-b;
                v=vector(glm::slerp(a,b,u));
            } else v=glm::mix(v,next,u);
        }
        auto& local=pose.at(tr.node);
        if(tr.property==Property::Translation) local.t=V3(v);
        else if(tr.property==Property::Scale) local.s=V3(v);
        else local.r=quaternion(v);
    }
    return pose;
}
}
