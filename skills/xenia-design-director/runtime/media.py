"""Portable, hash-bound media recipes with fixed, bounded execution."""
from __future__ import annotations
import hashlib, json, math, os, shutil, subprocess, tempfile
from pathlib import Path
from typing import Any, Mapping

SCHEMA_VERSION=1
TRANSFORMS={"audio_normalize_fade","video_encode_frames","image_crop_focal","image_alpha_plan","image_family"}
_AUDIO_EXT={".wav",".flac",".mp3",".m4a",".aac"}
_VIDEO_EXT={".mp4",".webm",".mov",".mkv"}
MAX_DURATION_SECONDS=60
MAX_FRAME_COUNT=300
MAX_IMAGE_DIMENSION=8192

def safe_path(root: str|os.PathLike[str], name: str) -> Path:
    if not isinstance(name,str) or not name or os.path.isabs(name): raise ValueError("path must be project-relative")
    base=Path(root).resolve(); raw=Path(name)
    current=base
    for part in raw.parts:
        if part in {"", "."}: continue
        if part == "..": raise ValueError("path escapes project")
        current=current/part
        if current.is_symlink(): raise ValueError("path may not traverse a symlink")
    path=current.resolve()
    if not path.is_relative_to(base): raise ValueError("path escapes project")
    return path
def sha256(path: Path)->str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(65536),b""): h.update(block)
    return h.hexdigest()
def rights_ok(rights: Any)->dict:
    if not isinstance(rights,dict) or rights.get("status") not in {"owned","licensed","public-domain","user-provided","unknown"}: raise ValueError("explicit rights record required")
    return dict(rights)
def tool_path(name: str)->str:
    if name not in {"ffmpeg","ffprobe"}: raise ValueError("unregistered media tool")
    found=shutil.which(name)
    if not found: raise FileNotFoundError(name)
    return found
def tool_version(executable: str)->str:
    found=tool_path(executable)
    result=subprocess.run([found,"-version"],capture_output=True,text=True,check=False,timeout=10)
    return result.stdout.splitlines()[0] if result.stdout else "unknown"
def _finite_positive(v,name):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0: raise ValueError(name+" must be finite and positive")
def _duration(v):
    if v is not None:
        _finite_positive(v,"duration")
        if v>MAX_DURATION_SECONDS: raise ValueError("duration exceeds 60 seconds")
def _prepare_new_output(root: str|os.PathLike[str], name: str) -> Path:
    output=safe_path(root,name)
    output.parent.mkdir(parents=True,exist_ok=True)
    output=safe_path(root,name)
    if not output.parent.is_dir(): raise ValueError("output parent must be a directory")
    if output.exists() or output.is_symlink(): raise ValueError("output must be a new non-symlink artifact")
    return output
def _publish_new(temp: Path, output: Path) -> None:
    """Atomically publish temp without replacing an output created by another process."""
    try:
        os.link(temp,output)
    except FileExistsError:
        raise ValueError("output appeared during execution") from None
    finally:
        if temp.exists(): temp.unlink()
def _recipe(root, source, output, transform, params, rights):
    src=safe_path(root,source); out=safe_path(root,output)
    if not src.is_file() or (Path(root)/source).is_symlink(): raise ValueError("source must be a regular project file")
    if src==out or (out.exists() and out.samefile(src)): raise ValueError("source and output must differ")
    rights_ok(rights)
    return {"schema_version":1,"transform":transform,"source":source,"output":output,"source_hash":sha256(src),"params":dict(params),"rights":dict(rights),"inspection":"uninspected"}
def inspect_media(root, source):
    path=safe_path(root,source)
    if not path.is_file(): raise ValueError("source file missing")
    exe=tool_path("ffprobe"); argv=[exe,"-v","error","-print_format","json","-show_format","-show_streams",str(path)]
    result=subprocess.run(argv,capture_output=True,text=True,check=False,timeout=10)
    if result.returncode: raise RuntimeError(result.stderr.strip() or "ffprobe failed")
    try: data=json.loads(result.stdout)
    except json.JSONDecodeError as exc: raise ValueError("invalid ffprobe JSON") from exc
    return {"schema_version":1,"source":source,"source_hash":sha256(path),"argv":argv,"tool_version":tool_version("ffprobe"),"probe":data,"inspection":"uninspected"}
def audio_recipe(root,source,output,rights,*,duration=None,fade_in=0.01,fade_out=0.01):
    for v,n in ((fade_in,"fade_in"),(fade_out,"fade_out")): _finite_positive(v,n)
    _duration(duration)
    if fade_in+fade_out >= duration if duration is not None else False: raise ValueError("fades must fit duration")
    return _recipe(root,source,output,"audio_normalize_fade",{"duration":duration,"fade_in":fade_in,"fade_out":fade_out},rights)
def video_recipe(root,source,output,rights,*,fps=30,codec="libx264",duration=None):
    if isinstance(fps,bool) or not isinstance(fps,int) or fps<=0 or fps>120: raise ValueError("fps must be a positive bounded integer")
    if codec not in {"libx264","libvpx-vp9"}: raise ValueError("unsupported codec")
    _duration(duration)
    return _recipe(root,source,output,"video_encode_frames",{"fps":fps,"codec":codec,"duration":duration,"frames_unsupported":True},rights)
def image_plan(root,source,rights,*,focal=None,crop=None,alpha=False):
    path=safe_path(root,source)
    if not path.is_file() or (Path(root)/source).is_symlink(): raise ValueError("source must be a regular project file")
    rights_ok(rights)
    if focal is not None and (not isinstance(focal,(list,tuple)) or len(focal)!=2 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not 0<=x<=1 for x in focal)): raise ValueError("focal must be two normalized coordinates")
    if crop is not None and (not isinstance(crop,dict) or any(isinstance(crop.get(k),bool) or not isinstance(crop.get(k),(int,float)) or crop[k]<=0 for k in ("width","height"))): raise ValueError("crop dimensions must be positive")
    if not isinstance(alpha,bool): raise ValueError("alpha must be boolean")
    return {"schema_version":1,"transform":"image_alpha_plan" if alpha else "image_crop_focal","source":source,"source_hash":sha256(path),"params":{"focal":focal,"crop":crop,"alpha":alpha},"rights":dict(rights),"inspection":"uninspected"}
def image_family_recipe(root, source, outputs, rights, *, crops):
    """Return two to sixteen named deterministic Pillow crop/resize operations."""
    src=safe_path(root,source); rights_ok(rights)
    if not src.is_file() or (Path(root)/source).is_symlink(): raise ValueError("source must be a regular project file")
    if not isinstance(outputs,dict) or not 2 <= len(outputs) <= 16: raise ValueError("image family requires two to sixteen named outputs")
    if not isinstance(crops,dict) or set(outputs)!=set(crops): raise ValueError("crop names and outputs must match")
    normalized={}
    for name, spec in crops.items():
        if not isinstance(name,str) or not name or not isinstance(spec,dict): raise ValueError("invalid named crop")
        size=spec.get("size"); focal=spec.get("focal",[.5,.5])
        if not isinstance(size,(list,tuple)) or len(size)!=2 or any(isinstance(x,bool) or not isinstance(x,int) or not 1<=x<=MAX_IMAGE_DIMENSION for x in size): raise ValueError("crop size must be a bounded positive integer pair")
        if not isinstance(focal,(list,tuple)) or len(focal)!=2 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not 0<=x<=1 for x in focal): raise ValueError("focal must be normalized")
        out=safe_path(root,outputs[name]);
        if out.suffix.lower() not in {".png",".jpg",".jpeg",".webp"}: raise ValueError("image output format unsupported")
        if (Path(root)/outputs[name]).is_symlink() or out==src: raise ValueError("image output must be new and non-symlink")
        normalized[name]={"size":[int(size[0]),int(size[1])],"focal":[float(focal[0]),float(focal[1])]}
    return {"schema_version":1,"transform":"image_family","source":source,"source_hash":sha256(src),"outputs":dict(outputs),"params":{"crops":normalized},"rights":dict(rights),"inspection":"uninspected"}
image_recipe=image_family_recipe
def video_frames_recipe(root, frames, output, rights, *, fps=30, duration=None, codec="libx264"):
    if not isinstance(frames,list) or not frames or len(frames)>MAX_FRAME_COUNT: raise ValueError("ordered frames required and bounded to 300")
    if any(not isinstance(row,str) for row in frames): raise ValueError("frame paths must be strings")
    hashes=[]
    for frame in frames:
        path=safe_path(root,frame)
        if not path.is_file() or (Path(root)/frame).is_symlink(): raise ValueError("frames must be regular files")
        hashes.append({"path":frame,"sha256":sha256(path)})
    _duration(duration)
    recipe=video_recipe(root,frames[0],output,rights,fps=fps,codec=codec,duration=duration)
    recipe["transform"]="video_encode_frames"; recipe["source"]=""; recipe["source_hash"]=""; recipe["params"].update({"frames":hashes,"ordered":True})
    return recipe
def _duration_from_probe(root,source):
    probe=inspect_media(root,source).get("probe",{}); value=probe.get("format",{}).get("duration")
    if value is None: raise ValueError("duration missing from ffprobe")
    try: value=float(value)
    except (TypeError,ValueError): raise ValueError("invalid probed duration")
    _duration(value); return value
def _validated_recipe(root: str|os.PathLike[str], recipe: Mapping[str,Any]) -> dict[str,Any]:
    """Rebuild typed recipes before execution so JSON edits cannot bypass bounds."""
    if not isinstance(recipe,Mapping) or "argv" in recipe: raise ValueError("recipe must use a registered transform and contain no argv")
    typed=dict(recipe)
    if typed.get("schema_version") != SCHEMA_VERSION or typed.get("transform") not in TRANSFORMS: raise ValueError("recipe must use a registered transform and contain no argv")
    transform=typed["transform"]
    params=typed.get("params")
    if not isinstance(params,Mapping): raise ValueError("recipe parameters must be an object")
    rights=typed.get("rights")
    if transform=="audio_normalize_fade":
        expected=audio_recipe(root,typed.get("source"),typed.get("output"),rights,duration=params.get("duration"),fade_in=params.get("fade_in",object()),fade_out=params.get("fade_out",object()))
    elif transform=="video_encode_frames":
        frames=params.get("frames")
        if frames is not None:
            if not isinstance(frames,list) or any(not isinstance(item,Mapping) or set(item)!={"path","sha256"} for item in frames): raise ValueError("invalid ordered frame record")
            expected=video_frames_recipe(root,[item["path"] for item in frames],typed.get("output"),rights,fps=params.get("fps"),codec=params.get("codec"),duration=params.get("duration"))
        else:
            expected=video_recipe(root,typed.get("source"),typed.get("output"),rights,fps=params.get("fps"),codec=params.get("codec"),duration=params.get("duration"))
    elif transform=="image_family":
        expected=image_family_recipe(root,typed.get("source"),typed.get("outputs"),rights,crops=params.get("crops"))
    else:
        raise ValueError("image plans are data-only and cannot be executed")
    for key in ("transform","source","source_hash","rights","params"):
        if typed.get(key)!=expected.get(key): raise ValueError("recipe differs from its typed contract or source is stale")
    if transform=="image_family":
        if typed.get("outputs")!=expected["outputs"]: raise ValueError("recipe differs from its typed contract or source is stale")
    elif typed.get("output")!=expected["output"]: raise ValueError("recipe differs from its typed contract or source is stale")
    return expected
def run_recipe(root, recipe: Mapping[str,Any], *, runner=subprocess.run, timeout=60):
    if not isinstance(timeout,int) or isinstance(timeout,bool) or timeout<=0 or timeout>60: raise ValueError("timeout must be an integer from 1 to 60")
    recipe=_validated_recipe(root,recipe)
    if recipe["transform"]=="image_family":
        return _run_image_family(root,recipe)
    source=safe_path(root,recipe.get("source")) if recipe.get("source") else None; output=_prepare_new_output(root,recipe["output"])
    if recipe["transform"]=="video_encode_frames" and recipe.get("params",{}).get("frames"):
        for frame in recipe["params"]["frames"]:
            path=safe_path(root,frame["path"])
            if not path.is_file() or sha256(path)!=frame.get("sha256"): raise ValueError("stale frame source")
        source=None
    elif not source.is_file() or sha256(source)!=recipe.get("source_hash"): raise ValueError("stale source")
    if source is not None and (source==output or (output.exists() and output.samefile(source))): raise ValueError("source and output must differ")
    params=recipe.get("params",{}); rights_ok(recipe.get("rights"))
    if recipe["rights"]["status"] not in {"owned","licensed","public-domain"}:
        raise ValueError("production transform requires known usage rights")
    ffmpeg=tool_path("ffmpeg"); ext=output.suffix.lower()
    if ext not in _AUDIO_EXT|_VIDEO_EXT: raise ValueError("output extension must select a supported format")
    duration=params.get("duration")
    staging=None
    if recipe["transform"]=="audio_normalize_fade":
        if ext != ".wav": raise ValueError("audio adapter currently exports WAV only")
        if duration is None: duration=_duration_from_probe(root,recipe["source"])
        _finite_positive(duration,"duration"); fi,fo=params.get("fade_in"),params.get("fade_out")
        _finite_positive(fi,"fade_in"); _finite_positive(fo,"fade_out")
        if fi+fo>=duration: raise ValueError("fades must fit duration")
        filt=f"loudnorm,afade=t=in:st=0:d={fi},afade=t=out:st={duration-fo}:d={fo}"
        args=[ffmpeg,"-nostdin","-y","-i",str(source),"-t",str(duration),"-af",filt,"-c:a","pcm_s16le","-f","wav",str(output)]
    elif recipe["transform"]=="video_encode_frames":
        if ext not in _VIDEO_EXT: raise ValueError("video output extension is unsupported")
        fps=params.get("fps"); codec=params.get("codec")
        if isinstance(fps,bool) or not isinstance(fps,int) or fps<=0 or fps>120 or codec not in {"libx264","libvpx-vp9"}: raise ValueError("invalid video parameters")
        args=[ffmpeg,"-nostdin","-y"]
        if params.get("frames"):
            staging=Path(tempfile.mkdtemp(prefix=".frames-",dir=output.parent))
            suffix=Path(params["frames"][0]["path"]).suffix.lower()
            for index, frame in enumerate(params["frames"]):
                shutil.copyfile(safe_path(root,frame["path"]), staging/f"{index:06d}{suffix}")
            args += ["-framerate",str(fps),"-i",str(staging/f"%06d{suffix}")]
        else: args += ["-i",str(source)]
        _duration(duration)
        if duration is not None: args += ["-t",str(duration)]
        args += ["-r",str(fps),"-c:v",codec,"-pix_fmt","yuv420p","-an",str(output)]
    else: raise ValueError("image plans are data-only and cannot be executed")
    fd, temporary = tempfile.mkstemp(prefix=".media-",suffix=output.suffix,dir=output.parent)
    os.close(fd); temp=Path(temporary); temp.unlink()
    args[-1]=str(temp)
    try:
        result=runner(args,capture_output=True,text=True,check=False,timeout=timeout)
        if result.returncode: raise RuntimeError(getattr(result,"stderr","") or "media command failed")
        if not temp.is_file(): raise RuntimeError("media command produced no output")
        _publish_new(temp,output)
    except Exception:
        if temp.exists(): temp.unlink()
        raise
    finally:
        if staging and staging.exists(): shutil.rmtree(staging, ignore_errors=True)
    out=dict(recipe); out.update({"output_hash":sha256(output),"tool_version":tool_version("ffmpeg"),"output_path":recipe["output"],"inspection":"uninspected","argv":args})
    return out
def provider_request(medium,provider,*,readiness=None,capability_tested=False):
    return {"medium":medium,"provider":provider,"authority":"host-bounded-request","generation_authorized":False,"capability":"tested" if capability_tested else "missing-tested-capability","readiness":readiness or {}}

def _run_image_family(root, recipe):
    try:
        from PIL import Image
    except ImportError as exc: raise RuntimeError("Pillow is required for image family transforms") from exc
    source=safe_path(root,recipe.get("source"))
    if not source.is_file() or sha256(source)!=recipe.get("source_hash"): raise ValueError("stale source")
    rights=rights_ok(recipe.get("rights"))
    if rights["status"] not in {"owned","licensed","public-domain"}: raise ValueError("production transform requires known usage rights")
    outputs=recipe.get("outputs",{}); created=[]
    if not isinstance(outputs,dict) or len(set(outputs.values())) != len(outputs): raise ValueError("named outputs must be unique")
    try:
        with Image.open(source) as image:
            for name, output_name in outputs.items():
                output=_prepare_new_output(root,output_name)
                spec=recipe.get("params",{}).get("crops",{}).get(name)
                if not isinstance(spec,dict): raise ValueError("missing crop specification")
                width,height=spec.get("size",[0,0]); fx,fy=spec.get("focal",[None,None])
                if isinstance(width,bool) or isinstance(height,bool) or not isinstance(width,int) or not isinstance(height,int) or not 1<=width<=MAX_IMAGE_DIMENSION or not 1<=height<=MAX_IMAGE_DIMENSION: raise ValueError("crop dimensions are bounded positive integers")
                if any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<=x<=1 for x in (fx,fy)): raise ValueError("focal must be normalized finite coordinates")
                ratio=width/height; iw,ih=image.size; current=iw/ih
                if current>ratio: crop_h=ih; crop_w=int(ih*ratio)
                else: crop_w=iw; crop_h=int(iw/ratio)
                left=max(0,min(iw-crop_w,int(fx*iw-crop_w/2))); top=max(0,min(ih-crop_h,int(fy*ih-crop_h/2)))
                out_image=image.crop((left,top,left+crop_w,top+crop_h)).resize((width,height))
                fd,tmp=tempfile.mkstemp(prefix=".image-",suffix=output.suffix,dir=output.parent); os.close(fd); os.unlink(tmp); temp=Path(tmp)
                try: out_image.save(temp); _publish_new(temp,output)
                finally:
                    if temp.exists(): temp.unlink()
                created.append({"name":name,"path":output_name,"hash":sha256(output),"size":[width,height]})
    except Exception:
        for item in created:
            path=safe_path(root,item["path"])
            if path.is_file() and sha256(path)==item["hash"]: path.unlink()
        raise
    return {**dict(recipe),"outputs_manifest":created,"inspection":"uninspected"}
