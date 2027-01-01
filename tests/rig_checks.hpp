#pragma once
#include "rig.hpp"
#include <fstream>
#include <iostream>
#include <stdexcept>
#define CHECK(x) do { if(!(x)) throw std::runtime_error(#x); } while(false)
inline std::string readFile(const std::string& path) {
    std::ifstream in(path,std::ios::binary);
    if(!in) throw std::runtime_error("missing "+path);
    return {std::istreambuf_iterator<char>(in),{}};
}
template<typename F> void rejects(F f,const std::string& part) {
    try { f(); }
    catch(const std::invalid_argument& e) {
        std::cout<<"rejected: "<<e.what()<<"\n";
        if(std::string(e.what()).find(part)!=std::string::npos) return;
        throw;
    }
    throw std::runtime_error("expected rejection: "+part);
}
