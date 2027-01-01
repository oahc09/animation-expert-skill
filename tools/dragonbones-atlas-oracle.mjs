// Only pooling/renderer data factories are supplied. Parse + multi-bank resolution remain in pinned official core.
import {readFileSync,writeFileSync} from 'node:fs';import {loadCore} from './dragonbones-source-core.mjs';
const [src,input,output]=process.argv.slice(2),{db,source}=loadCore(src),d=JSON.parse(readFileSync(input));
class Region extends db.TextureData{static toString(){return '[atlas test region]';}}
class Page extends db.TextureAtlasData{static toString(){return '[atlas test page]';}createTexture(){return db.BaseObject.borrowObject(Region);}}
class F extends db.BaseFactory{_buildTextureAtlasData(old,_){return old||db.BaseObject.borrowObject(Page);}}
const f=new F(),pages=[];
const rect=r=>r?[r.x,r.y,r.width,r.height]:null;
for(const spec of d.pages){const p=f.parseTextureAtlasData(spec.data,null,spec.bank,spec.explicitScale);p.autoSearch=spec.fallback;
 const textures={};for(const [k,v] of Object.entries(p.textures))textures[k]={name:v.name,region:rect(v.region),rotated:v.rotated,frame:rect(v.frame)};
 pages.push({name:p.name,imagePath:p.imagePath,width:p.width,height:p.height,scale:p.scale,textures});
}
const queries=d.queries.map(([bank,name,auto])=>{f.autoSearch=auto;const t=f._getTextureData(bank,name);return [bank,name,auto,t?.parent?.imagePath??null];});
writeFileSync(output,JSON.stringify({source:source.commit,pages,queries},null,2)+'\n');
