"""The vertex byte/metadata interface actually consumed by the atlas WebGL2/GLES adapters."""
import math,struct

def upload_contract(doc):
 # AtlasPackets.draw uploads a 48-byte Float32Array vertex, four GL_FLOAT attributes.
 # GLES consumers pack the same 12 coordinates/colors as float32. Compare that binary interface,
 # keeping packet order, topology, slot IDs, blend reasons and the shape of each packet exact.
 result={**doc,'packets':[]}
 for packet in doc['packets']:
  data=[]
  for v in packet['data']:
   if len(v)!=12 or not all(isinstance(f,(int,float)) and not isinstance(f,bool) and math.isfinite(f) for f in v):raise ValueError('malformed twelve-float draw vertex')
   data.append(struct.pack('<12f',*v))
  result['packets'].append({**packet,'data':data})
 return result
