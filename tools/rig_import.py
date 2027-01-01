"""Read-only, field-audited JSON setup-pose import. Native profiles are intentionally narrow."""
import hashlib
import json
import math
import re
from pathlib import Path

PROFILES = ("spine42", "dragonbones")
IDENTITY = (1., 0., 0., 1., 0., 0.)


class InputError(ValueError):
    def __init__(self, path, reason):
        super().__init__(f"{path}: {reason}")
        self.path, self.reason = path, reason


def keys(obj, path, allowed, rows):
    if not isinstance(obj, dict):
        raise InputError(path, "expected object")
    for k in obj:
        field = path + "/" + k.replace("~", "~0").replace("/", "~1")
        kind = allowed.get(k)
        rows.append({"path": field, "status": kind or "unsupported"})
        if not kind:
            raise InputError(field, "outside setup-pose JSON profile; original not changed")


def ident(obj, field, path):
    value = obj.get(field)
    if not isinstance(value, str) or not value.strip():
        raise InputError(path + "/" + field, "expected nonempty stable ID")
    return value


def number(obj, key, default, path):
    v = obj.get(key, default)
    if type(v) not in (int, float) or not math.isfinite(v):
        raise InputError(path + "/" + key, "expected finite number")
    return v


def affine(x, y, rx, ry, sx, sy):
    """Angles describe the X axis and deviation of Y from a right angle."""
    u, v = math.radians(rx), math.radians(ry)
    return (sx*math.cos(u), -sy*math.sin(v), sx*math.sin(u), sy*math.cos(v), x, y)


def compose(p, q):
    a,b,c,d,x,y = p
    e,f,g,h,u,v = q
    return (a*e+b*g, a*f+b*h, c*e+d*g, c*f+d*h, a*u+b*v+x, c*u+d*v+y)


def setup(doc, profile, rows):
    if profile == "spine42":
        keys(doc, "", {"skeleton":"exact", "bones":"converted"}, rows)
        hdr = doc.get("skeleton")
        keys(hdr, "/skeleton", {"spine":"exact"}, rows)
        version = hdr.get("spine")
        if not isinstance(version, str) or not re.fullmatch(r"4\.2(?:\.\d+)?", version):
            raise InputError("/skeleton/spine", "expected Spine 4.2 JSON")
        bones, prefix = doc.get("bones"), "/bones"
    elif profile == "dragonbones":
        keys(doc, "", {"version":"exact", "compatibleVersion":"exact", "name":"exact", "armature":"converted"}, rows)
        version = doc.get("version")
        if version != "5.5" or doc.get("compatibleVersion", version) != version:
            raise InputError("/version", "this authored subset supports 5.5 only")
        arms = doc.get("armature")
        if not isinstance(arms, list) or len(arms) != 1:
            raise InputError("/armature", "expected one armature")
        keys(arms[0], "/armature/0", {"name":"exact", "bone":"converted"}, rows)
        ident(arms[0], "name", "/armature/0")
        bones, prefix = arms[0].get("bone"), "/armature/0/bone"
    else:
        raise InputError("/profile", "unknown profile")
    if not isinstance(bones, list) or not bones:
        raise InputError(prefix, "expected nonempty bone array")
    by_id = {}; dragon = {}; spine = {}; states = {}
    for i, bone in enumerate(bones):
        path = f"{prefix}/{i}"
        common = {"name":"exact", "parent":"exact"}
        prop = ("x","y","rotation","shearX","shearY","scaleX","scaleY")
        keys(bone, path, {**common, **({k:"converted" for k in (*prop,"inherit")} if profile == "spine42" else {k:"converted" for k in ("transform","inheritTranslation","inheritRotation","inheritScale","inheritReflection")})}, rows)
        name = ident(bone, "name", path)
        if name in by_id:
            raise InputError(path+"/name", f"duplicate ID {name}")
        parent = ident(bone, "parent", path) if "parent" in bone else None
        if profile == "spine42":
            x,y,r,h,k,sx,sy = [number(bone, p, 1 if p.startswith("scale") else 0, path) for p in prop]
            mat = affine(x,y,r+h,r+k,sx,sy)
            from tools.spine_inheritance import MODES
            mode=bone.get('inherit','normal')
            if mode not in MODES:raise InputError(path+'/inherit','outside declared 4.2 inheritance profile')
            spine[name]=(mode,r,h,k,sx,sy)
        else:
            t = bone.get("transform", {})
            tp = path + "/transform"
            props = ("x","y","rotate","skew","skX","skY","scX","scY")
            keys(t, tp, {k:"converted" for k in props}, rows)
            if ("rotate" in t or "skew" in t) and ("skX" in t or "skY" in t):
                raise InputError(tp, "ambiguous angle encodings")
            x,y,r,k,hx,hy,sx,sy = [number(t, p, 1 if p.startswith("sc") else 0, tp) for p in props]
            u,v = (hy,hx) if ("skX" in t or "skY" in t) else (r,r+k)
            # C M C^-1 where C mirrors the source Y-down basis.
            mat = affine(x,-y,-u,-v,sx,sy)
            flags=tuple(bone.get(k,True) for k in ("inheritTranslation","inheritRotation","inheritScale","inheritReflection"))
            if not all(type(f) is bool for f in flags):raise InputError(path,"inheritance flags must be boolean")
            dragon[name]=(-math.radians(u),-math.radians(v-u),sx,sy,flags)
        by_id[name] = (parent,mat,path)
    world, order = {}, []
    for name in by_id:
        chain, seen, cur = [], set(), name
        while cur is not None and cur not in world:
            if cur in seen:
                raise InputError(by_id[cur][2]+"/parent", "cycle: "+" -> ".join(chain[chain.index(cur):]+[cur]))
            if cur not in by_id:
                raise InputError(by_id[chain[-1]][2]+"/parent", f"missing bone {cur}")
            seen.add(cur)
            chain.append(cur)
            cur = by_id[cur][0]
        for node in reversed(chain):
            par, local, path = by_id[node]
            if profile=='dragonbones':
                from tools.db_inheritance import build
                try:value,states[node]=build(local,dragon[node],world.get(par),states.get(par))
                except ValueError as ex:raise InputError(path,str(ex)) from ex
            elif par is not None and spine[node][0]!='normal':
                from tools.spine_inheritance import frame
                try:value=frame(world[par],local,*spine[node])
                except ValueError as ex:raise InputError(path+'/inherit',f'{node}: {ex}') from ex
            else:value = compose(world[par] if par is not None else IDENTITY, local)
            if not all(map(math.isfinite, value)):
                raise InputError(path, "nonfinite composed pose")
            world[node] = value
            order.append(node)
    result = dict(profile=profile, sourceVersion=version, coordinateSystem="Y_UP_PIXELS",
                  scope="setup-pose/normal-inheritance", order=order, world=world)
    if profile=="spine42" and any(v[0]!="normal" for v in spine.values()):result["scope"]="setup-pose/declared-source-inheritance-unit-skeleton"
    if profile == "dragonbones":
        result['scope']='setup-pose/source-inheritance-4flags'
        result["armature"] = arms[0]["name"]
        result["dataName"] = doc.get("name")
        result["compatibleVersion"] = doc.get("compatibleVersion")
    return result


def run(args):
    results, exit_status = [], 0
    for profile in args.profiles.split(","):
        if profile not in PROFILES:
            raise InputError("/profile", profile)
        path = args.input or Path(f"fixtures/import/{profile}-setup.json")
        if path.resolve() == args.report.resolve():
            raise InputError("/report", "must not overwrite input")
        row = {"input": str(path), "profile":profile, "coverage":[]}
        try:
            if path.stat().st_size>16*1024*1024:raise InputError("/", "asset outside 16MiB import budget")
            raw = path.read_bytes()
            row["sha256"] = hashlib.sha256(raw).hexdigest()
            if profile=="dragonbones":
                from tools.dragonbones_asset import decode
                row["format"]="DBDT" if raw.startswith(b"DBDT") else "JSON"
                row["ir"]=decode(raw,row["coverage"])
            else:
                row["ir"] = setup(json.loads(raw), profile, row["coverage"])
            row["status"] = "PASS"
        except (InputError, OSError, UnicodeError, ValueError, OverflowError) as e:
            row.update(status="FAIL", error=str(e))
            exit_status = 2
        results.append(row)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf8")
    return exit_status
