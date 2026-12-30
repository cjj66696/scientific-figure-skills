"""Microscopy, registered projections, network overlays and nested-data layouts."""
import io
import re
import base64
from collections import Counter
from pathlib import Path

import numpy as np
from matplotlib import colormaps
from matplotlib.colors import to_rgb, Normalize
from PIL import Image

INK, QUIET = "#243447", "#4B6173"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def arr(values, shape=None):
    a = np.asarray(values, dtype=float)
    need(a.size and np.isfinite(a).all(), "Empty or non-finite input")
    if shape is not None:
        need(a.shape == shape, f"Expected shape {shape}, got {a.shape}")
    return a


def ordered(values):
    a = arr(values)
    need(a.ndim == 1 and len(a) > 1 and np.all(np.diff(a) > 0), "Expected increasing values")
    return a


def names(items, key="label"):
    values = [item[key] for item in items]
    need(len(set(values)) == len(values) and all(isinstance(x, str) and x.strip() for x in values),
         "Expected unique nonempty labels")


def source(c, filename):
    return Path(c.get("_base", ".")) / filename


def channel(c, filename):
    try:
        with Image.open(source(c, filename)) as im:
            a = np.asarray(im)
    except OSError as err:
        raise ValueError(f"Cannot open image {filename}") from err
    need(a.ndim == 2 and a.dtype.kind in "uif", "Use single-channel numeric grayscale images")
    return arr(a)


def phantom(group, shape, count):
    y, x = np.indices(shape, dtype=float)
    rng = np.random.default_rng(group["seeds"])
    fields = [rng.uniform(.005, .018, shape) for _ in range(count)]
    for x0, y0, a, b, angle in arr(group["ellipses"], (len(group["ellipses"]),5)):
        need(a > 0 and b > 0, "Positive semiaxes required")
        t = np.deg2rad(angle)
        u = (x-x0)*np.cos(t)+(y-y0)*np.sin(t)
        v = (y-y0)*np.cos(t)-(x-x0)*np.sin(t)
        r = np.hypot(u/a,v/b)
        for i in range(35):
            phi = rng.uniform(0,2*np.pi)
            ds = rng.uniform(0,.85)**.5
            ux,vx = a*ds*np.cos(phi), b*ds*np.sin(phi)
            p,q = x0+ux*np.cos(t)-vx*np.sin(t), y0+ux*np.sin(t)+vx*np.cos(t)
            fields[0] += rng.uniform(.30,.82)*np.exp(-((x-p)**2+(y-q)**2)/rng.uniform(5,14))
        if count>1:
            fields[1] += .72*np.exp(-((r-.76)/.24)**2)*(.4+.6*np.cos(v*.48+u*.03)**4)
        if count>2:
            fields[2] += .8*np.exp(-((r-1.02)/.075)**2)*(.55+.45*np.cos(np.arctan2(v,u)*4)**2)
    return fields


def micro_data(c):
    d = c["data"]
    dy,dx = arr(d["pixel_size_um"], (2,))
    channels,groups = d["channels"],d["groups"]
    need(1<=len(channels)<=3 and 1<=len(groups)<=3, "Use 1–3 channels and 1–3 groups")
    names(channels)
    names(groups)
    shape = tuple(d["shape_px"])
    need(len(shape)==2 and all(type(a)==int and a>12 for a in shape),"Invalid image dimensions")
    ny,nx=shape
    need(min(dx,dy)>0 and 0<d["scale_um"]<nx*dx*.5,"Invalid image calibration or scale length")
    output=[]
    for group in groups:
        if "files" in group:
            need(len(group["files"])==len(channels),"One file per channel required")
            planes=[channel(c,f) for f in group["files"]]
        else:
            planes=phantom(group,shape,len(channels))
        page=[]
        for plane,ch in zip(planes,channels):
            lo,hi=ordered(ch["range"])
            a=arr(plane,shape)
            page.append(np.clip((a-lo)/(hi-lo),0,1)[...,None]*to_rgb(ch["color"]))
        output.append(page+[np.clip(np.sum(page,axis=0),0,1)])
    return (nx*dx,ny*dy),output


def volume_data(c):
    d=c["data"]
    spacing=arr(d["spacing_um"],(3,))
    shape=tuple(d["shape_zyx"])
    need((spacing>0).all() and len(shape)==3 and all(type(j)==int and j>2 for j in shape)
         and np.prod(shape)<32_000_000,"Invalid 3D volume shape or spacing")
    if "stack_file" in d:
        try:
            stack=arr(np.load(source(c,d["stack_file"]),allow_pickle=False),shape)
        except OSError as e:
            raise ValueError("Stack file could not be read") from e
    else:
        grid=np.indices(shape)
        stack=np.zeros(shape)
        need(d["objects"],"Missing geometry")
        for item in d["objects"]:
            reshape=(3,1,1,1)
            center=arr(item["center_zyx"],(3,)).reshape(reshape)
            radii=arr(item["radii_zyx"],(3,)).reshape(reshape)
            weight=item["weight"]
            need((radii>0).all() and np.isfinite(weight) and weight>0,"Invalid geometry")
            r=np.sqrt(np.sum(((grid-center)/radii)**2,axis=0))
            stack+=weight*(.4*np.exp(-2*r**4)+.74*np.exp(-((r-.84)/.10)**2))
    iz,iy=d["z_index"],d["y_index"]
    nz,ny,nx=shape
    need(type(iy)==type(iz)==int and 0<=iy<ny and 0<=iz<nz,"Slice outside volume")
    zz,yy,xx=np.asarray(shape)*spacing
    need(0<d["scale_um"]<xx*.5,"Invalid scale length")
    norm=Normalize(*ordered(d["display_range"]),clip=True)
    palette=colormaps[c["style"]["cmap"]]
    panels=[palette(norm(i))[...,:3] for i in [stack.max(axis=0),stack[iz],stack[:,iy,:]]]
    return panels,[(xx,yy),(xx,yy),(xx,zz)],[(iy+.5)*spacing[1],(iz+.5)*spacing[0]]


def network_data(c):
    d=c["data"]
    w,h=arr(d["extent_um"],(2,))
    need(min(w,h)>0 and 0<d["scale_um"]<w*.5,"Invalid network calibration")
    nodes,edges=d["nodes"],d["edges"]
    degree=Counter()
    for x,y in (arr(v,(2,)) for v in nodes.values()):
        need(0<x<w and 0<y<h,"Node outside image")
    seen=set()
    for a,b in edges:
        need(a in nodes and b in nodes and a!=b and nodes[a]!=nodes[b],"Invalid endpoint")
        edge=frozenset([a,b])
        need(edge not in seen,"Duplicate edge")
        seen.add(edge)
        degree.update((a,b))
    need(len(nodes)>2 and set(nodes)==set(degree),"Missing or isolated nodes")
    shape=tuple(d["shape_px"])
    need(len(shape)==2 and all(type(a)==int and a>12 for a in shape),"Invalid network image shape")
    if "image_file" in d:
        lo,hi=ordered(d["display_range"])
        plane=(arr(channel(c,d["image_file"]),shape)-lo)/(hi-lo)
    else:
        y,x=np.indices(shape,dtype=float)
        x,y=(x+.5)*w/shape[1],(y+.5)*h/shape[0]
        plane=.11+np.random.default_rng(d["seed"]).uniform(0,.07,shape)
        for a,b in edges:
            x0,y0=nodes[a]
            dx,dy=np.asarray(nodes[b])-nodes[a]
            z=np.clip(((x-x0)*dx+(y-y0)*dy)/(dx**2+dy**2),0,1)
            dist=np.hypot(x-x0-z*dx,y-y0-z*dy)
            plane+=(.47+.07*np.sin(x*.16+y*.12))*np.exp(-.5*(dist/3.4)**2)
    plane=np.clip(plane,0,1)
    return np.dstack([plane*.85,plane*.95,plane]),degree


def trace_data(c):
    d=c["data"]
    t=ordered(d["time"])
    lo,hi=ordered(d["y_limits"])
    xt,yt=ordered(d["x_ticks"]),ordered(d["y_ticks"])
    need(len(t)>=4 and t[0]<=xt[0]<=xt[-1]<=t[-1] and lo<=yt[0]<=yt[-1]<=hi,"Invalid trace or tick range")
    groups=d["groups"]
    need(1<=len(groups)<=4,"Use 1–4 trace groups")
    names(groups)
    data=[]
    for g in groups:
        recs=g["records"]
        names(recs,"id")
        values=arr([r["values"] for r in recs],(len(recs),len(t)))
        need(values.min()>=lo and values.max()<=hi,"Trace beyond y-limits")
        data.append(values)
    return t,data


def dist_data(c):
    d=c["data"]
    lo,hi=ordered(d["y_limits"])
    ticks=ordered(d["y_ticks"])
    need(lo<=ticks[0]<=ticks[-1]<=hi,"Ticks beyond y-limits")
    groups=d["groups"]
    need(1<=len(groups)<=4,"Use 1–4 groups")
    names(groups)
    for g in groups:
        need(1<=len(g["units"])<=8,"Use 1–8 independent units per group")
        names(g["units"],"id")
        for u in g["units"]:
            v=arr(u["values"])
            need(v.ndim==1 and len(v)<=60 and v.min()>=lo and v.max()<=hi,"Invalid observation values")
    return groups


def validate(c):
    methods={"micro":micro_data,"volume":volume_data,"skeleton":network_data,
             "trace":trace_data,"distribution":dist_data}
    s=c["style"]
    need(135<=c["width_mm"]<=190 and 66<=c["height_mm"]<=140,"Page size outside supported range")
    need(6<=s["text_pt"]<=10,"Expected 6–10 pt text")
    for k in s:
        if k.endswith(("_pt","_pt2")):
            need(isinstance(s[k],(int,float)) and 0<s[k]<40,f"Invalid {k}")
    methods[c["method"]](c)


def fit(box,ext,c):
    left,bottom,width,height=box
    w,h=ext
    fw,fh=c["width_mm"],c["height_mm"]
    scale=min(width*fw/w,height*fh/h)
    u,v=w*scale/fw,h*scale/fh
    return [left+(width-u)/2,bottom+(height-v)/2,u,v]


def label(fig,x,y,text,s,**kwargs):
    return fig.text(x,y,text,size=s["text_pt"],color=kwargs.pop("color",INK),va="center",**kwargs)


def outline(fig,box,ext,rgb,tag):
    ax=fig.add_axes(box)
    w,h=ext
    ax.set_axis_off()
    ax.imshow(rgb,origin="upper",extent=(0,w,h,0),interpolation="nearest",aspect="auto",gid="image-"+tag)
    ax.set(xlim=(0,w),ylim=(h,0))
    return ax


def scalebar(ax,ext,length,s,tag):
    w,h=ext
    x=w*.92-length
    y=h*.87
    ax.plot([x,x+length],[y,y],color="white",lw=s["scale_width_pt"],
            solid_capstyle="butt",gid="scale-"+tag)
    ax.text(x+length/2,y-h*.034,f"{length:g} μm",color="white",size=s["text_pt"]-1,
            va="bottom",ha="center",gid="scale-label-"+tag)


def micro_layout(c,ext):
    rows=len(c["data"]["groups"])
    cols=len(c["data"]["channels"])+1
    w,h=.862/cols,.687/rows
    for i in range(rows):
        for j in range(cols):
            yield i,j,fit((.106+j*w,.080+(rows-i-1)*h,w-.012,h-.016),ext,c)


def draw_micro(fig,c):
    d,s=c["data"],c["style"]
    ext,pages=micro_data(c)
    for i,j,box in micro_layout(c,ext):
        x,y,w,h=box
        tag=f"micro-{i}-{j}"
        ax=outline(fig,box,ext,pages[i][j],tag)
        if j==0:
            label(fig,.100,y+h/2,d["groups"][i]["label"],s,ha="right",gid=f"row-{i}")
        if i==0:
            name=d["channels"][j]["label"] if j<len(d["channels"]) else "Merge"
            label(fig,x+w/2,.80,name,s,ha="center",weight="bold",gid=f"channel-{j}")
        if j==len(pages[i])-1:
            scalebar(ax,ext,d["scale_um"],s,tag)
    label(fig,.112,.036,s["footnote"],s,color=QUIET)


def trip_boxes(c,exts):
    return [fit((.045+.307*i,.189,.287,.554),ext,c) for i,ext in enumerate(exts)]


def draw_volume(fig,c):
    s,d=c["style"],c["data"]
    imgs,exts,(ycut,zcut)=volume_data(c)
    titles=["XY max projection","XY section","XZ section"]
    for i,(rgb,ext,box) in enumerate(zip(imgs,exts,trip_boxes(c,exts))):
        tag=f"vol-{i}"
        x=box[0]
        ax=outline(fig,box,ext,rgb,tag)
        label(fig,x,.79,chr(97+i),s,weight="bold")
        label(fig,x+.030,.79,titles[i],s,gid=f"view-{i}")
        scalebar(ax,ext,d["scale_um"],s,tag)
        row=ycut if i<2 else zcut
        ax.plot([0,ext[0]],[row,row],color=s["guide"],lw=.75,ls=(0,(3,2)),gid=f"section-{i}")
    label(fig,.054,.100,f"XY plane at z = {zcut:.1f} μm",s,color=QUIET,gid="z-label")
    label(fig,.054,.058,f"XZ plane at y = {ycut:.1f} μm",s,color=QUIET,gid="y-label")
    ax=fig.add_axes((.650,.114,.286,.036))
    ax.imshow(np.linspace(0,1,256)[None,:],extent=(0,1,0,1),cmap=s["cmap"],aspect="auto")
    ax.set_axis_off()
    lo,hi=d["display_range"]
    label(fig,.650,.069,f"{lo:g}",s,color=QUIET)
    label(fig,.936,.069,f"{hi:g}",s,color=QUIET,ha="right")


def draw_skeleton(fig,c):
    s,d=c["style"],c["data"]
    rgb,degree=network_data(c)
    ext=d["extent_um"]
    titles=["Input field","Registered overlay","Centerlines"]
    for i,box in enumerate(trip_boxes(c,[ext]*3)):
        tag=f"net-{i}"
        ax=outline(fig,box,ext,rgb if i<2 else np.full_like(rgb,.969),tag)
        label(fig,box[0],.79,chr(97+i),s,weight="bold")
        label(fig,box[0]+.030,.79,titles[i],s,gid=f"net-view-{i}")
        if i<2:
            scalebar(ax,ext,d["scale_um"],s,tag)
        if i>0:
            for j,(a,b) in enumerate(d["edges"]):
                coords=np.asarray([d["nodes"][a],d["nodes"][b]])
                ax.plot(*coords.T,lw=1.04,color=s["centerline"] if i==1 else s["graph"],gid=f"edge-{i}-{j}")
            for k,(key,n) in enumerate(degree.items()):
                marker="o" if n>=3 else ("s" if n==1 else "D")
                ax.plot(*d["nodes"][key],marker=marker,ms=3.6,mew=.46,mec="white",
                        linestyle="none",color=s["junction"] if n>=3 else s["terminal"],gid=f"node-{i}-{k}")
    label(fig,.054,.101,"Same coordinate system across all panels",s,color=QUIET)
    label(fig,.054,.061,"Circle: junction  /  Square: endpoint",s,color=QUIET)
    label(fig,.93,.101,f"{len(d['edges'])} edges",s,ha="right",gid="edge-count")
    label(fig,.93,.061,f"{sum(n>=3 for n in degree.values())} junctions",s,ha="right",gid="junction-count")


def axis_style(ax,s):
    ax.spines[["right","top"]].set_visible(False)
    ax.spines[["left","bottom"]].set_color("#8495A0")
    ax.spines[["left","bottom"]].set_linewidth(.63)
    ax.tick_params(colors=INK,labelsize=s["text_pt"]-1,length=2.6,width=.55,pad=2.2)
    ax.grid(axis="y",color=s["guide"],lw=s.get("guide_pt",.48))
    ax.set_axisbelow(True)


def trace_box(i,n):
    step=.716/n
    return (.151,.152+(n-1-i)*step,.703,step-.050)


def draw_trace(fig,c):
    d,s=c["data"],c["style"]
    t,data=trace_data(c)
    for i,(g,v) in enumerate(zip(d["groups"],data)):
        box=trace_box(i,len(data))
        ax=fig.add_axes(box)
        axis_style(ax,s)
        ax.set(xlim=(t[0],t[-1]),ylim=d["y_limits"],xticks=d["x_ticks"],yticks=d["y_ticks"])
        if i<len(data)-1:
            ax.tick_params(labelbottom=False)
        for j,record in enumerate(v):
            ax.plot(t,record,color=g["color"],alpha=s["raw_alpha"],lw=s["raw_pt"],gid=f"trace-{i}-{j}")
        ax.plot(t,v.mean(axis=0),color=g["color"],lw=s["mean_pt"],gid=f"trace-mean-{i}")
        label(fig,.875,box[1]+box[3]*.65,g["label"],s,weight="bold",color=g["color"])
        label(fig,.875,box[1]+box[3]*.35,f"n = {len(v)}",s,color=QUIET,gid=f"trace-n-{i}")
    label(fig,.080,.462,f"{d['metric']} ({d['unit']})",s,rotation=90,ha="center")
    label(fig,.499,.073,f"Time ({d['time_unit']})",s,ha="center")
    label(fig,.853,.073,"Thin: unit  /  Bold: mean",s,color=QUIET,ha="right")


DIST_BOX=(.124,.195,.811,.632)


def offsets(group,n):
    return group+(np.linspace(-.29,.29,n) if n>1 else np.zeros(1))


def jitter(size):
    return (((np.arange(size)*7)%11)-5)*.0042


def draw_distribution(fig,c):
    d,s=c["data"],c["style"]
    groups=dist_data(c)
    ax=fig.add_axes(DIST_BOX)
    axis_style(ax,s)
    ax.set(xlim=(-.5,len(groups)-.5),ylim=d["y_limits"],yticks=d["y_ticks"],
           xticks=list(range(len(groups))),xticklabels=[g["label"] for g in groups])
    for i,g in enumerate(groups):
        for j,(u,x) in enumerate(zip(g["units"],offsets(i,len(g["units"])))):
            y=arr(u["values"])
            ax.scatter(x+jitter(len(y)),y,s=s["raw_size_pt2"],alpha=.57,color=g["color"],
                       lw=0,gid=f"obs-{i}-{j}")
            ax.scatter([x],[np.median(y)],s=s["median_size_pt2"],marker="D",color=g["color"],
                       edgecolor="white",lw=.58,zorder=4,gid=f"median-{i}-{j}")
            ax.text(x,.038,u["id"],transform=ax.get_xaxis_transform(),size=s["text_pt"]-1,
                    color=QUIET,ha="center",va="bottom")
        label(fig,DIST_BOX[0]+DIST_BOX[2]*(i+.5)/len(groups),.105,
              f"{len(g['units'])} independent units",s,ha="center",color=QUIET,gid=f"units-{i}")
    label(fig,.066,.507,f"{d['metric']} ({d['unit']})",s,ha="center",rotation=90)
    label(fig,.132,.046,"Circle: observation  /  Diamond: within-unit median",s,color=QUIET)


def draw(fig,c):
    draw_methods={"micro":draw_micro,"volume":draw_volume,"skeleton":draw_skeleton,
                  "trace":draw_trace,"distribution":draw_distribution}
    draw_methods[c["method"]](fig,c)


def element(root,gid):
    result=root.find(f".//*[@id='{gid}']")
    need(result is not None,f"Missing SVG element {gid}")
    return result


def check_text(root,gid,expected):
    text="".join(element(root,gid).itertext())
    need(expected in text,f"Unexpected SVG label in {gid}")


def coords(root,box,extent,points,flipped=False):
    _,_,w,h=map(float,root.get("viewBox").split())
    l,b,sx,sy=box
    xspan,yspan=extent
    a=np.asarray(points,dtype=float).reshape(-1,2)
    x=(a[:,0]-xspan[0])/(xspan[1]-xspan[0])
    y=(a[:,1]-yspan[0])/(yspan[1]-yspan[0])
    if flipped:
        y=1-y
    return np.column_stack(((l+sx*x)*w,(1-b-sy*y)*h))


def check_line(root,gid,expected):
    p=element(root,gid).find(".//{*}path")
    need(p is not None,f"Missing path in {gid}")
    nums=re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?",p.get("d",""))
    a=np.asarray(nums,dtype=float).reshape(-1,2)
    need(a.shape==expected.shape and np.max(np.abs(a-expected))<.028,f"Moved or clipped geometry in {gid}")


def check_markers(root,gid,expected):
    group=element(root,gid)
    seen=[(float(p.get("x")),float(p.get("y"))) for p in group.findall(".//{*}use")]
    need(len(seen)==len(expected) and np.max(np.abs(np.array(seen)-expected))<.028,
         f"Moved or missing data markers in {gid}")


def check_raster(root,tag,expected):
    group=element(root,"image-"+tag)
    e=group if group.tag.endswith("}image") else group.find(".//{*}image")
    need(e is not None,f"SVG raster missing for {tag}")
    uri=e.get("{http://www.w3.org/1999/xlink}href") or e.get("href","")
    need(uri.startswith("data:image/png;base64,"),f"SVG raster should be embedded for {tag}")
    with Image.open(io.BytesIO(base64.b64decode(uri.split(",",1)[-1]))) as p:
        seen=p.convert("RGB")
        if e.get("transform","").startswith("scale(1 -1)"):
            seen=seen.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        seen=np.asarray(seen.resize((49,43),Image.Resampling.LANCZOS),dtype=float)/255
    rgb=Image.fromarray(np.round(expected*255).astype("uint8"))
    check=np.asarray(rgb.resize((49,43),Image.Resampling.LANCZOS),dtype=float)/255
    need(np.mean(np.abs(seen-check))<.028,f"SVG image pixels changed in {tag}")


def check_scale(root,tag,box,ext,length):
    w,h=ext
    y=h*.87
    x=w*.92
    expected=coords(root,box,((0,w),(0,h)),[[x-length,y],[x,y]],True)
    check_line(root,"scale-"+tag,expected)
    check_text(root,"scale-label-"+tag,f"{length:g} μm")


def audit(c,root):
    d=c["data"]
    method=c["method"]
    if method=="micro":
        ext,pages=micro_data(c)
        for i,j,box in micro_layout(c,ext):
            tag=f"micro-{i}-{j}"
            check_raster(root,tag,pages[i][j])
            if not j:
                check_text(root,f"row-{i}",d["groups"][i]["label"])
            if j==len(pages[i])-1:
                check_scale(root,tag,box,ext,d["scale_um"])
            if not i:
                name=d["channels"][j]["label"] if j<len(d["channels"]) else "Merge"
                check_text(root,f"channel-{j}",name)
        return ["Channel and registered merge rasters","Physical scale bar length"]
    if method=="volume":
        panels,exts,(y,z)=volume_data(c)
        for i,(rgb,ext,box) in enumerate(zip(panels,exts,trip_boxes(c,exts))):
            tag=f"vol-{i}"
            check_raster(root,tag,rgb)
            check_scale(root,tag,box,ext,d["scale_um"])
            row=y if i<2 else z
            E=coords(root,box,((0,ext[0]),(0,ext[1])),[[0,row],[ext[0],row]],True)
            check_line(root,f"section-{i}",E)
        check_text(root,"z-label",f"{z:.1f} μm")
        check_text(root,"y-label",f"{y:.1f} μm")
        return ["Orthogonal sections and projection raster samples","Plane locations and physical calibration"]
    if method=="skeleton":
        rgb,degree=network_data(c)
        w,h=ext=d["extent_um"]
        for i,box in enumerate(trip_boxes(c,[ext]*3)):
            if i<2:
                check_raster(root,f"net-{i}",rgb)
                check_scale(root,f"net-{i}",box,ext,d["scale_um"])
            if i==0:
                continue
            for j,(a,b) in enumerate(d["edges"]):
                E=coords(root,box,((0,w),(0,h)),[d["nodes"][a],d["nodes"][b]],True)
                check_line(root,f"edge-{i}-{j}",E)
            for j,key in enumerate(degree):
                E=coords(root,box,((0,w),(0,h)),[d["nodes"][key]],True)
                check_markers(root,f"node-{i}-{j}",E)
        check_text(root,"edge-count",f"{len(d['edges'])} edges")
        check_text(root,"junction-count",f"{sum(n>=3 for n in degree.values())} junctions")
        return ["Registered raster and scale","Every centerline and node location"]
    if method=="trace":
        t,data=trace_data(c)
        for i,v in enumerate(data):
            box=trace_box(i,len(data))
            extent=((t[0],t[-1]),d["y_limits"])
            for j,y in enumerate(v):
                E=coords(root,box,extent,np.column_stack((t,y)))
                check_line(root,f"trace-{i}-{j}",E)
            E=coords(root,box,extent,np.column_stack((t,v.mean(axis=0))))
            check_line(root,f"trace-mean-{i}",E)
            check_text(root,f"trace-n-{i}",f"n = {len(v)}")
        return ["Every raw trace vertex and pointwise mean","Independent unit counts"]
    groups=dist_data(c)
    extent=((-0.5,len(groups)-0.5),d["y_limits"])
    for i,g in enumerate(groups):
        for j,(u,x) in enumerate(zip(g["units"],offsets(i,len(g["units"])))):
            y=arr(u["values"])
            E=coords(root,DIST_BOX,extent,np.column_stack((x+jitter(len(y)),y)))
            check_markers(root,f"obs-{i}-{j}",E)
            E=coords(root,DIST_BOX,extent,[(x,np.median(y))])
            check_markers(root,f"median-{i}-{j}",E)
        check_text(root,f"units-{i}",f"{len(g['units'])} independent units")
    return ["Every observation and independent-unit median","Nested unit counts"]

