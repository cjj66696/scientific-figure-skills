"""Plots from precomputed scores, measurements and annotated relationships."""
import math
import re
import numpy as np
from matplotlib import cm, colormaps, colors
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.ticker import MaxNLocator

INK = "#182A38"
QUIET = "#516571"
GRID = "#DFE5E9"
WHITE = "#FFFFFF"
AXIS = {
    "embedding": [[.09,.205,.377,.539], [.57,.205,.377,.539]],
    "volcano": [[.116,.167,.829,.574]],
    "enrichment": [[.337,.166,.474,.582]],
    "network": [[.04,.170,.92,.606]],
    "landscape": [[.104,.170,.714,.593]],
    "spectrum": [[.118,.550,.823,.236], [.118,.145,.823,.236]],
    "scatter": [[.105,.164,.835,.613]],
}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def finite(value):
    need(type(value) in (int, float) and math.isfinite(value), "expected a finite number")
    return float(value)

def named(value):
    need(isinstance(value,str) and value.strip(), "expected a nonempty label")
    return value

def seq(value, minimum=1):
    need(isinstance(value,list) and len(value)>=minimum, "missing data rows")
    return value

def unique(values):
    need(len(values)==len(set(values)), "duplicate IDs")

def extent(value):
    a,b=map(finite,value)
    need(a<b,"axis bounds must increase")
    return a,b

def limits(data):
    return extent(data["xlim"]), extent(data["ylim"])

def within(v, lim):
    need(lim[0]<=finite(v)<=lim[1], f"{v} exceeds {lim}")

def paint(value):
    need(colors.is_color_like(value),f"invalid color {value}")
    return value

def score(q):
    need(0<finite(q)<=1,"require 0 < q <= 1")
    return -math.log10(q)

def cmap(cfg):
    s=cfg["style"]
    a,b=extent(s["color_limits"])
    return colormaps[s["cmap"]],colors.Normalize(a,b)

def model_xy(data):
    model=data["model"]
    xx=[p["x"] for p in data["points"] if p["group"]==model["group"]]
    need(len(set(xx))>=2,"model group needs two distinct x values")
    return [(x,finite(model["slope"])*x+finite(model["intercept"])) for x in (min(xx),max(xx))]

def validate_points(panel,groups):
    rows=seq(panel["points"])
    unique([named(r["id"]) for r in rows])
    xl,yl=limits(panel)
    for r in rows:
        within(r["x"],xl)
        within(r["y"],yl)
        need(r["group"] in groups,"unknown point group")
        if "label" in r:
            named(r["label"])
            a,b=map(finite,r["offset"])

def validate(cfg):
    d,s,m=cfg["data"],cfg["style"],cfg["method"]
    need(m in AXIS and cfg["module"]=="omics","invalid method")
    named(d["note"])
    for key in ("body_pt","tick_pt","marker_pt","axis_pt"):
        need(finite(s[key])>0,f"{key} must be positive")
    if m in ("embedding","scatter","spectrum"):
        groups=s["groups"]
        need(1<=len(groups)<=5,"one to five groups required")
        for tag,g in groups.items():
            named(tag)
            paint(g["color"])
            need(g["marker"] in "osD^vP" and len(g["marker"])==1,"unsupported marker")
    if m in ("scatter","volcano","enrichment","landscape"):
        xl,yl=limits(d)
        named(d["x_label"])
        named(d.get("y_label","Terms"))
    if m=="scatter":
        validate_points(d,groups)
        if d.get("model"):
            named(d["model"]["label"])
            for x,y in model_xy(d):
                within(x,xl)
                within(y,yl)
    elif m=="embedding":
        panels=seq(d["panels"],2)
        need(len(panels)==2,"exactly two PCA panels required")
        unique([named(p["name"]) for p in panels])
        for p in panels:
            a,b=map(finite,p["explained"])
            need(0<b<=a and a+b<=100,"invalid explained variance")
            validate_points(p,groups)
    elif m=="volcano":
        need(d["significance"]=="q" and yl[0]>=0,"requires adjusted q values")
        named(d["adjustment"])
        named(d["contrast"])
        for key in ("lower","other","higher"):
            paint(s["colors"][key])
        q=score(d["q_threshold"])
        within(q,yl)
        cut=finite(d["effect_threshold"])
        need(cut>0,"effect cutoff must be positive")
        for x in (-cut,cut):
            within(x,xl)
        rows=seq(d["rows"])
        unique([named(r["id"]) for r in rows])
        for r in rows:
            within(r["effect"],xl)
            within(score(r["q"]),yl)
            if "offset" in r:
                a,b=map(finite,r["offset"])
    elif m=="enrichment":
        need(d["significance"]=="q","requires adjusted q values")
        named(d["adjustment"])
        named(d["background"])
        cmap(cfg)
        need(finite(s["area_per_count"])>0,"nonpositive marker area factor")
        for n in seq(s["size_keys"],2):
            need(type(n) is int and n>0,"invalid marker count key")
        rows=seq(d["rows"],2)
        unique([named(r["term"]) for r in rows])
        for i,r in enumerate(rows):
            a,b=r["count"],r["denominator"]
            need(type(a) is int and type(b) is int and 0<a<=b,"invalid term fraction")
            within(a/b,xl)
            within(i,yl)
            within(score(r["q"]),s["color_limits"])
    elif m=="spectrum":
        panels=seq(d["panels"],2)
        need(len(panels)==2,"exactly two spectrum panels required")
        for p in panels:
            xl,yl=limits(p)
            for key in ("name","x_label","y_label"):
                named(p[key])
            traces=seq(p["traces"])
            unique([t["group"] for t in traces])
            for t in traces:
                need(t["group"] in groups,"unknown spectrum group")
                x=seq(t["x"],2)
                y=seq(t["y"],2)
                need(len(x)==len(y),"spectrum length mismatch")
                need(all(finite(a)<finite(b) for a,b in zip(x,x[1:])),"require increasing x")
                need(any(a is not None and b is not None for a,b in zip(y,y[1:])),
                     "spectrum requires adjacent measured values")
                for a,b in zip(x,y):
                    within(a,xl)
                    if b is not None:
                        within(b,yl)
    elif m=="landscape":
        named(d["quantity_label"])
        cmap(cfg)
        paint(s["missing_color"])
        paint(s["basin_color"])
        xx,yy=(seq(d[k],2) for k in ("x_edges","y_edges"))
        for edges,lim in ((xx,xl),(yy,yl)):
            need(all(finite(a)<finite(b) for a,b in zip(edges,edges[1:])),"nonincreasing grid edges")
            within(edges[0],lim)
            within(edges[-1],lim)
        need(len(d["values"])==len(yy)-1,"grid height mismatch")
        for row in d["values"]:
            need(len(row)==len(xx)-1,"grid width mismatch")
            for v in row:
                if v is not None:
                    within(v,s["color_limits"])
        basins=seq(d["basins"])
        unique([named(b["id"]) for b in basins])
        for b in basins:
            need(xx[0]<=finite(b["x"])<xx[-1] and yy[0]<=finite(b["y"])<yy[-1],"basin outside grid")
            i,j=(int(np.searchsorted(vals,b[k],side="right")-1) for vals,k in ((xx,"x"),(yy,"y")))
            need(d["values"][j][i] is not None,"basin cannot occupy missing cell")
    else:
        need(d["effect_encoding"]=="abundance","require abundance effect metadata")
        need(d["edge_meaning"]=="proposed relationship","require direction metadata")
        coords={}
        for k in ("higher","neutral","lower","missing"):
            paint(s["colors"][k])
        paint(s["branch_color"])
        for node in seq(d["nodes"],2):
            key=named(node["id"])
            need(key not in coords,"duplicate node ID")
            named(node["label"])
            if node["state"]=="missing":
                need(node["effect"] is None,"missing node has value")
            else:
                val=finite(node["effect"])
                need(node["state"]==("higher" if val>0 else "lower" if val<0 else "neutral"),
                     "state conflicts with abundance effect")
            x,y=map(finite,node["pos"])
            need(.12<x<.88 and .14<y<.89,"node needs canvas margin")
            need(all(abs(x-a)>.23 or abs(y-b)>.22 for a,b in coords.values()),"nodes overlap")
            coords[key]=(x,y)
        pairs=[]
        for edge in seq(d["edges"]):
            a,b=edge["from"],edge["to"]
            need(a!=b and a in coords and b in coords,"invalid edge")
            need(edge["kind"] in ("step","branch"),"invalid edge kind")
            pairs.append((a,b))
        unique(pairs)

def axis(fig,cfg,p,j=0,box=False):
    ax=fig.add_axes(AXIS[cfg["method"]][j])
    xl,yl=limits(p)
    s=cfg["style"]
    ax.set(xlim=xl,ylim=yl)
    for k,right in ax.spines.items():
        right.set_visible(box or k in ("left","bottom"))
        right.set_color(INK)
        right.set_linewidth(s["axis_pt"])
    ax.tick_params(labelsize=s["tick_pt"],width=s["axis_pt"],length=2.5,pad=2.3,colors=INK)
    ax.set_xticks(ticks(xl,6))
    ax.set_yticks(ticks(yl,5))
    ax.set_axisbelow(True)
    return ax

def ticks(lim,count):
    return [v for v in MaxNLocator(count).tick_values(*lim)
            if lim[0]-1e-10 <= v <= lim[1]+1e-10]

def axis_labels(ax,cfg,x,y):
    size=cfg["style"]["body_pt"]
    ax.set_xlabel(x,fontsize=size,labelpad=3.5,color=INK)
    ax.set_ylabel(y,fontsize=size,labelpad=4,color=INK)

def title(fig,cfg,j,label):
    l,b,w,h=AXIS[cfg["method"]][j]
    fig.text(l,b+h+.014,"ab"[j]+"   "+label,va="bottom",fontsize=cfg["style"]["body_pt"],
             fontweight="bold",color=INK)

def mark(ax,x,y,gid,c,m,ms,edge=WHITE,ew=.45):
    ax.plot([x],[y],linestyle="none",marker=m,markersize=ms,markerfacecolor=c,
            markeredgecolor=edge,markeredgewidth=ew,gid=gid,zorder=4)

def legend(fig,items,cfg,y=.846):
    fig.legend(handles=items,loc="upper left",bbox_to_anchor=(.049,y),ncols=len(items),
               borderaxespad=0,frameon=False,fontsize=cfg["style"]["tick_pt"],
               handlelength=1.7,columnspacing=1.28,handletextpad=.42,labelcolor=INK)

def handles(cfg,lines=False):
    return [Line2D([],[],color=g["color"],label=k,marker=None if lines else g["marker"],
            linestyle=g.get("line","-") if lines else "none",lw=1.13,markersize=5.2,
            markeredgecolor=WHITE,markeredgewidth=.45)
            for k,g in cfg["style"]["groups"].items()]

def grid(ax):
    ax.yaxis.grid(True,color=GRID,lw=.47)

def annotate(ax,text,x,y,offset,size):
    dx,dy=offset
    ax.annotate(text,(x,y),xytext=offset,textcoords="offset points",fontsize=size,color=INK,
                ha="left" if dx>0 else "right",va="center",
                arrowprops=dict(arrowstyle="-",color=QUIET,lw=.5,shrinkB=2,shrinkA=2))

def category(d,r):
    if r["q"]<=d["q_threshold"]:
        if r["effect"]>=d["effect_threshold"]:
            return "higher"
        if r["effect"]<=-d["effect_threshold"]:
            return "lower"
    return "other"


def draw(fig,cfg):
    d,s,m=cfg["data"],cfg["style"],cfg["method"]
    if m in ("embedding","scatter"):
        panels=d["panels"] if m=="embedding" else [d]
        items=handles(cfg)
        if m=="scatter" and d.get("model"):
            items.append(Line2D([],[],color=QUIET,lw=1.1,ls="--",label=d["model"]["label"]))
        legend(fig,items,cfg)
        for j,p in enumerate(panels):
            ax=axis(fig,cfg,p,j,box=True)
            if m=="embedding":
                title(fig,cfg,j,p["name"])
                axis_labels(ax,cfg,*(f"PC{k+1} ({v:.1f}%)" for k,v in enumerate(p["explained"])))
            else:
                axis_labels(ax,cfg,p["x_label"],p["y_label"])
                if d.get("model"):
                    X,Y=zip(*model_xy(d))
                    ax.plot(X,Y,color=QUIET,lw=1.1,ls="--",gid="scatter-model")
            grid(ax)
            for i,item in enumerate(p["points"]):
                g=s["groups"][item["group"]]
                mark(ax,item["x"],item["y"],f"point-{j}-{i}",g["color"],g["marker"],s["marker_pt"])
                if "label" in item:
                    annotate(ax,item["label"],item["x"],item["y"],item["offset"],s["tick_pt"])
    elif m=="volcano":
        ax=axis(fig,cfg,d)
        grid(ax)
        axis_labels(ax,cfg,d["x_label"],d["y_label"])
        ax.axhline(score(d["q_threshold"]),color=QUIET,lw=.66,ls="--",gid="q-cutoff")
        for sign in (1,-1):
            ax.axvline(sign*d["effect_threshold"],color=QUIET,lw=.62,ls="--",gid=f"effect-cut-{sign}")
        marks={"lower":"v","other":"o","higher":"^"}
        legend(fig,[Line2D([],[],marker=marks[k],linestyle="none",markerfacecolor=s["colors"][k],
                    markeredgecolor=WHITE,markersize=5.25,label=k.title()) for k in marks],cfg)
        fig.text(.945,.819,d["contrast"],ha="right",va="top",size=s["tick_pt"],color=QUIET)
        for i,r in sorted(enumerate(d["rows"]),key=lambda obj:category(d,obj[1])!="other"):
            k=category(d,r)
            v=score(r["q"])
            mark(ax,r["effect"],v,f"volcano-{i}",s["colors"][k],marks[k],
                 s["marker_pt"] if k!="other" else .73*s["marker_pt"])
            if "offset" in r:
                annotate(ax,r["id"],r["effect"],v,r["offset"],s["tick_pt"])
    elif m=="enrichment":
        ax=axis(fig,cfg,d)
        cmap_,norm=cmap(cfg)
        grid(ax)
        axis_labels(ax,cfg,d["x_label"],"")
        ax.set_yticks(range(len(d["rows"])),[r["term"] for r in d["rows"]])
        ax.tick_params(axis="y",length=0,pad=8)
        ax.spines["left"].set_visible(False)
        area=s["area_per_count"]
        for i,r in enumerate(d["rows"]):
            mark(ax,r["count"]/r["denominator"],i,f"term-{i}",cmap_(norm(score(r["q"]))),
                 "o",math.sqrt(r["count"]*area))
        ca=fig.add_axes([.859,.244,.015,.491])
        cb=fig.colorbar(cm.ScalarMappable(norm=norm,cmap=cmap_),cax=ca)
        cb.ax.set_ylabel("−log₁₀ q",fontsize=s["body_pt"],labelpad=4)
        cb.outline.set_linewidth(.55)
        cb.ax.tick_params(labelsize=s["tick_pt"],length=2,width=.55)
        cb.set_ticks(ticks(s["color_limits"],6))
        fig.text(.177,.817,"Matched features",color=QUIET,fontsize=s["tick_pt"],va="top")
        handles_=[Line2D([],[],linestyle="none",marker="o",markersize=math.sqrt(n*area),
                  markerfacecolor=WHITE,markeredgecolor=QUIET,markeredgewidth=.65,label=str(n))
                  for n in s["size_keys"]]
        fig.legend(handles=handles_,loc="upper left",bbox_to_anchor=(.337,.849),
                   ncol=len(handles_),frameon=False,fontsize=s["tick_pt"])
    elif m=="spectrum":
        legend(fig,handles(cfg,True),cfg,y=.876)
        for j,p in enumerate(d["panels"]):
            ax=axis(fig,cfg,p,j,box=True)
            title(fig,cfg,j,p["name"])
            axis_labels(ax,cfg,p["x_label"],p["y_label"])
            for i,t in enumerate(p["traces"]):
                group=s["groups"][t["group"]]
                y=[np.nan if v is None else v for v in t["y"]]
                ax.plot(t["x"],y,color=group["color"],lw=group.get("linewidth",1.05),
                        ls=group.get("line","-"),gid=f"trace-{j}-{i}")
    elif m=="landscape":
        ax=axis(fig,cfg,d,box=True)
        axis_labels(ax,cfg,d["x_label"],d["y_label"])
        cmap_,norm=cmap(cfg)
        xx,yy=d["x_edges"],d["y_edges"]
        for j,(y0,y1) in enumerate(zip(yy,yy[1:])):
            for i,(x0,x1) in enumerate(zip(xx,xx[1:])):
                v=d["values"][j][i]
                fill=s["missing_color"] if v is None else cmap_(norm(v))
                ax.fill([x0,x1,x1,x0],[y0,y0,y1,y1],facecolor=fill,lw=0,gid=f"cell-{j}-{i}")
        for i,b in enumerate(d["basins"]):
            mark(ax,b["x"],b["y"],f"basin-{i}",WHITE,"o",s["marker_pt"],s["basin_color"],.9)
            ax.annotate(b["id"],(b["x"],b["y"]),xytext=(6,5),textcoords="offset points",
                        color=s["basin_color"],fontsize=s["body_pt"],fontweight="bold")
        ca=fig.add_axes([.855,.238,.017,.50])
        cb=fig.colorbar(cm.ScalarMappable(norm=norm,cmap=cmap_),cax=ca)
        cb.ax.set_ylabel(d["quantity_label"],fontsize=s["body_pt"],labelpad=4)
        cb.outline.set_linewidth(.55)
        cb.ax.tick_params(labelsize=s["tick_pt"],width=.55,length=2)
        cb.set_ticks(ticks(s["color_limits"],6))
    else:
        ax=fig.add_axes(AXIS[m][0],xlim=(0,1),ylim=(0,1))
        ax.set_axis_off()
        nodes={r["id"]:r for r in d["nodes"]}
        boxes={}
        for i,r in enumerate(d["nodes"]):
            x,y=r["pos"]
            box=FancyBboxPatch((x-.101,y-.063),.202,.126,boxstyle="round,pad=.006,rounding_size=.015",
                  facecolor=s["colors"][r["state"]],edgecolor=QUIET,linewidth=.65,
                  linestyle="--" if r["state"]=="missing" else "-",gid=f"node-{i}",zorder=3)
            boxes[r["id"]]=box
            ax.add_patch(box)
            ax.text(x,y+.026,r["label"],ha="center",va="center",color=INK,fontsize=s["body_pt"],
                    zorder=5,gid=f"node-name-{i}")
            effect="Missing" if r["effect"] is None else f"{r['effect']:+.2f}"
            ax.text(x,y-.029,effect,ha="center",va="center",color=QUIET,fontsize=s["tick_pt"],
                    gid=f"node-effect-{i}")
        for i,e in enumerate(d["edges"]):
            a,b=e["from"],e["to"]
            branch=e["kind"]=="branch"
            edge=FancyArrowPatch(nodes[a]["pos"],nodes[b]["pos"],patchA=boxes[a],patchB=boxes[b],
                 arrowstyle="-|>",shrinkA=3,shrinkB=3,mutation_scale=9,lw=.85,
                 linestyle="--" if branch else "-",color=s["branch_color"] if branch else INK,
                 gid=f"route-edge-{i}",zorder=1)
            ax.add_patch(edge)
        legend(fig,[Line2D([],[],color=c,lw=.95,ls=ls,label=label) for c,ls,label in
               [(INK,"-","Proposed step"),(s["branch_color"],"--","Proposed branch")]],cfg)
        fig.text(.95,.829,"Node value = log₂ abundance ratio",ha="right",va="top",
                 fontsize=s["tick_pt"],color=QUIET)
    fig.text(.048,.027,d["note"],fontsize=s["tick_pt"],color=QUIET,va="bottom")

def audit(cfg,root):
    m,d,s=cfg["method"],cfg["data"],cfg["style"]
    zero_x,zero_y,W,H=map(float,root.get("viewBox").split())
    need((zero_x,zero_y)==(0.,0.),"nonzero SVG origin")
    by_id={tag.get("id"):tag for tag in root.iter() if tag.get("id")}
    def node(gid,tag):
        item=by_id[gid].find(".//{*}"+tag)
        need(item is not None,f"SVG {gid} has no {tag}")
        return item
    def projected(x,y,p,j=0):
        l,b,w,h=AXIS[m][j]
        xl,yl=limits(p)
        return W*(l+w*(x-xl[0])/(xl[1]-xl[0])), H*(1-b-h*(y-yl[0])/(yl[1]-yl[0]))
    def close(a,b,gid):
        need(np.shape(a)==np.shape(b) and np.allclose(a,b,atol=.001,rtol=0),f"data mismatch at {gid}")
    def glyph(gid,pt,p,j=0,c=None,area=None):
        u=node(gid,"use")
        close([float(u.attrib[k]) for k in ("x","y")],projected(*pt,p,j),gid)
        if c is not None:
            style=u.get("style","")
            need("fill: "+colors.to_hex(c) in style,f"wrong marker color {gid}")
        if area is not None:
            href=u.attrib["{http://www.w3.org/1999/xlink}href"].lstrip("#")
            xy=path_xy(by_id[href])
            close(np.ptp(xy[:,0])**2,area,gid+" (marker area parameter)")
    def path_xy(p):
        return np.array([float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?",p.get("d"))]).reshape(-1,2)
    def points(gid,coords,p,j=0):
        close(path_xy(node(gid,"path")), [projected(*xy,p,j) for xy in coords],gid)
    if m in ("scatter","embedding"):
        for j,p in enumerate(d["panels"] if m=="embedding" else [d]):
            for i,r in enumerate(p["points"]):
                glyph(f"point-{j}-{i}",(r["x"],r["y"]),p,j,s["groups"][r["group"]]["color"])
        if m=="scatter" and d.get("model"):
            points("scatter-model",model_xy(d),d)
        return ["Point coordinates and group colors match input"]
    if m=="volcano":
        for i,r in enumerate(d["rows"]):
            glyph(f"volcano-{i}",(r["effect"],score(r["q"])),d,c=s["colors"][category(d,r)])
        points("q-cutoff",[(x,score(d["q_threshold"])) for x in d["xlim"]],d)
        for sign in (1,-1):
            points(f"effect-cut-{sign}",[(sign*d["effect_threshold"],y) for y in d["ylim"]],d)
        return ["Effect and q coordinates, threshold lines and category colors match"]
    if m=="enrichment":
        scale,norm=cmap(cfg)
        for i,r in enumerate(d["rows"]):
            glyph(f"term-{i}",(r["count"]/r["denominator"],i),d,c=scale(norm(score(r["q"]))),
                  area=r["count"]*s["area_per_count"])
        return ["Ratios, q colors and marker size parameters match"]
    if m=="spectrum":
        for j,p in enumerate(d["panels"]):
            for i,r in enumerate(p["traces"]):
                gid=f"trace-{j}-{i}"
                coords=[(x,y) for x,y in zip(r["x"],r["y"]) if y is not None]
                points(gid,coords,p,j)
                path=node(gid,"path").get("d")
                prior=False
                segments=0
                for y in r["y"]:
                    if y is not None and not prior:
                        segments+=1
                    prior=y is not None
                need(path.count("M")==segments,"spectrum bridge across missing observation")
        return ["Every observed spectral coordinate and missing segment matches"]
    if m=="landscape":
        scale,norm=cmap(cfg)
        for j,(y0,y1) in enumerate(zip(d["y_edges"],d["y_edges"][1:])):
            for i,(x0,x1) in enumerate(zip(d["x_edges"],d["x_edges"][1:])):
                gid=f"cell-{j}-{i}"
                points(gid,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],d)
                v=d["values"][j][i]
                expected=colors.to_hex(s["missing_color"] if v is None else scale(norm(v)))
                patch=node(gid,"path")
                need(patch.get("d").strip().endswith("z"),"open landscape cell")
                actual=patch.get("style","")
                need("fill: "+expected in actual,f"wrong color for {gid}")
        for i,b in enumerate(d["basins"]):
            glyph(f"basin-{i}",(b["x"],b["y"]),d)
        return ["Grid geometry, energies, masked cells and basin coordinates match"]
    p={"xlim":[0,1],"ylim":[0,1]}
    for i,r in enumerate(d["nodes"]):
        x,y=r["pos"]
        hull=path_xy(node(f"node-{i}","path"))
        close((hull.min(0)+hull.max(0))/2,projected(x,y,p),f"node-{i}")
        need(node(f"node-name-{i}","text").text==r["label"],"wrong node label")
        effect="Missing" if r["effect"] is None else f"{r['effect']:+.2f}"
        need(node(f"node-effect-{i}","text").text==effect,"wrong abundance effect")
    pos={r["id"]:np.array(projected(*r["pos"],p)) for r in d["nodes"]}
    for i,r in enumerate(d["edges"]):
        a,b=pos[r["from"]],pos[r["to"]]
        g=f"route-edge-{i}"
        obj=node(g,"path")
        xyz=path_xy(obj)
        need(np.dot(xyz[-1]-xyz[0],b-a)>0,"reversed branch")
        need(np.linalg.norm(xyz[0]-a)<np.linalg.norm(xyz[0]-b),"edge starts near wrong node")
        need(np.linalg.norm(xyz[-1]-b)<np.linalg.norm(xyz[-1]-a),"edge ends near wrong node")
        need(("stroke-dasharray" in obj.get("style",""))==(r["kind"]=="branch"),"wrong edge style")
    return ["Node positions, abundance labels and edge direction/styles match"]


