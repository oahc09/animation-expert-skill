#pragma once
#include "gltf.hpp"
#include <functional>

namespace anim {
// Byte-aligned segment records: count, precision, exact start/span, uint16 ticks, little-endian packed rotations.
struct SegmentedRotations {
    std::vector<std::uint8_t> data;
    std::vector<unsigned> precision;
    Track decode(std::size_t node) const;
    static std::optional<SegmentedRotations> encode(const Track&,const std::function<bool(const Track&)>& accepts);
};
}
