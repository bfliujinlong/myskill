import io, re, base64, hashlib, colorsys, html, copy
from lxml import etree
from pptx import Presentation
from PIL import Image

A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
SVGNS='{http://schemas.microsoft.com/office/drawing/2016/SVG/main}'
EMU=914400

class Ctx:
    def __init__(self, path, W=1600):
        self.prs=Presentation(path)
        self.sw=self.prs.slide_width; self.sh=self.prs.slide_height
        self.W=W; self.H=round(W*self.sh/self.sw)
        self.k=W/self.sw            # px per EMU
        self.theme=self._theme()
        self.images={}              # sha -> (cls, css)
        m=self.prs.slide_masters[0]._element
        self.txStyles=m.find(P+'txStyles')
        self.defText=etree.fromstring(self.prs.part.blob).find(P+'defaultTextStyle')
    def _theme(self):
        for rel in self.prs.slide_masters[0].part.rels.values():
            if 'theme' in rel.reltype:
                x=etree.fromstring(rel.target_part.blob)
                cs=x.find('.//'+A+'clrScheme')
                d={c.tag.split('}')[1]:(c[0].get('lastClr') if c[0].tag.endswith('sysClr') else c[0].get('val')) or '000000' for c in cs}
                d.update({'tx1':d['dk1'],'bg1':d['lt1'],'tx2':d['dk2'],'bg2':d['lt2']})
                return d
    def px(self,v): return v*self.k
    def ptpx(self,pt): return pt*self.W/(self.sw/EMU)/72

# ---------------- colours ----------------
def _hex2rgb(h): return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
def color_of(ctx, el, fallback=None):
    """el = element that *contains* a colour choice (srgbClr/schemeClr/prstClr/sysClr)."""
    if el is None: return fallback
    c=None
    for ch in el:
        tag=ch.tag.split('}')[1]
        if tag=='srgbClr': base=ch.get('val'); c=ch; break
        if tag=='schemeClr':
            v=ch.get('val'); v=getattr(ctx,'cmap',{}).get(v,v); base=ctx.theme.get(v,'000000') if v!='phClr' else (fallback or '000000'); c=ch; break
        if tag=='sysClr': base=ch.get('lastClr') or '000000'; c=ch; break
        if tag=='prstClr': base={'black':'000000','white':'FFFFFF'}.get(ch.get('val'),'000000'); c=ch; break
    if c is None: return fallback
    r,g,b=_hex2rgb(base); a=1.0
    for m in c:
        t=m.tag.split('}')[1]; v=int(m.get('val'))/100000
        if t in ('lumMod','lumOff'):
            h,l,s=colorsys.rgb_to_hls(r,g,b)
            l = l*v if t=='lumMod' else min(1,l+v)
            r,g,b=colorsys.hls_to_rgb(h,l,s)
        elif t=='shade': r,g,b=r*v,g*v,b*v
        elif t=='tint': r,g,b=1-(1-r)*v,1-(1-g)*v,1-(1-b)*v
        elif t=='alpha': a=v
    rgb=tuple(max(0,min(255,round(x*255))) for x in (r,g,b))
    return f'rgba({rgb[0]},{rgb[1]},{rgb[2]},{a:.3f})' if a<0.999 else '#%02X%02X%02X'%rgb

# ---------------- images ----------------
def image_class(ctx, blob, kind_hint=None, disp_w=None):
    sha=hashlib.sha1(blob).hexdigest()[:12]
    if sha in ctx.images: return ctx.images[sha][0]
    cls='im'+sha
    if kind_hint=='svg':
        uri='data:image/svg+xml;base64,'+base64.b64encode(blob).decode()
    else:
        im=Image.open(io.BytesIO(blob))
        has_alpha = im.mode in ('RGBA','LA','P') and ('transparency' in im.info or im.mode in ('RGBA','LA'))
        if im.mode=='P': im=im.convert('RGBA')
        if has_alpha and im.mode=='RGBA':
            ext=im.getchannel('A').getextrema()
            if ext[0]==255: has_alpha=False
        maxside = 1400
        if disp_w: maxside=min(1400,max(64,int(disp_w*2.2)))
        if max(im.size)>maxside:
            s=maxside/max(im.size); im=im.resize((max(1,int(im.width*s)),max(1,int(im.height*s))),Image.LANCZOS)
        b=io.BytesIO()
        if has_alpha:
            im.save(b,'PNG',optimize=True); mime='png'
        else:
            im.convert('RGB').save(b,'JPEG',quality=82,optimize=True,progressive=True); mime='jpeg'
        uri=f'data:image/{mime};base64,'+base64.b64encode(b.getvalue()).decode()
    ctx.images[sha]=(cls,f'.{cls}{{background-image:url({uri})}}')
    return cls

# ---------------- inheritance helpers ----------------
def ph_info(sp):
    ph=sp.find('.//'+P+'nvPr/'+P+'ph')
    if ph is None: return None
    return (ph.get('type') or 'body', ph.get('idx'))
def find_ph(container, info):
    if container is None or info is None: return None
    typ,idx=info
    cands=[]
    for sp in container.iter(P+'sp'):
        pi=ph_info(sp)
        if pi is None: continue
        cands.append((pi,sp))
    for pi,sp in cands:
        if idx is not None and pi[1]==idx: return sp
    norm=lambda t: {'ctrTitle':'title','subTitle':'body','obj':'body'}.get(t,t)
    for pi,sp in cands:
        if pi[0]==typ: return sp
    for pi,sp in cands:
        if norm(pi[0])==norm(typ): return sp
    return None

def chain_for(ctx, slide, sp):
    """list of sp elements: slide, layout, master (placeholders only)."""
    out=[sp]; info=ph_info(sp)
    if info:
        lsp=find_ph(slide.slide_layout._element, info)
        if lsp is not None: out.append(lsp)
        msp=find_ph(slide.slide_layout.slide_master._element, info)
        if msp is not None: out.append(msp)
    return out

def xfrm_of(chain):
    for sp in chain:
        x=sp.find(P+'spPr/'+A+'xfrm')
        if x is None: x=sp.find(P+'grpSpPr/'+A+'xfrm')
        if x is not None and x.find(A+'off') is not None:
            o=x.find(A+'off'); e=x.find(A+'ext')
            return int(o.get('x')),int(o.get('y')),int(e.get('cx')),int(e.get('cy'))
    return None

def lvl_props(ctx, chain, lvl, ph_type):
    """Return merged pPr (dict attrs) and defRPr element list (highest priority first) for level lvl."""
    tag=f'lvl{lvl+1}pPr'
    ppr=[]; 
    for sp in chain:
        ls=sp.find(P+'txBody/'+A+'lstStyle')
        if ls is not None:
            e=ls.find(A+tag)
            if e is not None: ppr.append(e)
    if ph_type is not None:
        st={'title':'titleStyle','ctrTitle':'titleStyle'}.get(ph_type,'bodyStyle')
        if ph_type in ('dt','ftr','sldNum'): st='otherStyle'
        s=ctx.txStyles.find(P+st)
        if s is not None and s.find(A+tag) is not None: ppr.append(s.find(A+tag))
    else:
        if ctx.defText is not None and ctx.defText.find(A+tag) is not None: ppr.append(ctx.defText.find(A+tag))
    return ppr

def first_attr(elems, attr):
    for e in elems:
        if e is not None and e.get(attr) is not None: return e.get(attr)
    return None
def first_child(elems, tag):
    for e in elems:
        if e is None: continue
        c=e.find(A+tag)
        if c is not None: return c
    return None

def body_pr(chain):
    out={}
    for sp in reversed(chain):
        b=sp.find(P+'txBody/'+A+'bodyPr')
        if b is None: continue
        for k,v in b.attrib.items(): out[k]=v
        na=b.find(A+'normAutofit')
        if na is not None: out['_fontScale']=na.get('fontScale')
        if b.find(A+'spAutoFit') is not None: out['_spAuto']='1'
    return out

# ---------------- text ----------------
CJK=re.compile(r'[\u2E80-\u9FFF\uFF00-\uFFEF\u3000-\u303F]')
def esc(t): return html.escape(t).replace('\t','&emsp;')

def render_txbody(ctx, txBody, chain, ph_type, style_font_color, scale=1.0):
    """chain: list of sp-like elements providing lstStyle; txBody: element"""
    parts=[]; plain=[]
    paras=txBody.findall(A+'p')
    for p in paras:
        pPr=p.find(A+'pPr'); lvl=int(pPr.get('lvl',0)) if pPr is not None else 0
        inh=lvl_props(ctx, [ (lambda e: e) (chain[0]) ] + chain[1:] if chain else [], lvl, ph_type) if chain else []
        local_ls=[]
        lst=txBody.find(A+'lstStyle')
        if lst is not None and lst.find(A+f'lvl{lvl+1}pPr') is not None: local_ls=[lst.find(A+f'lvl{lvl+1}pPr')]
        ppr_chain=([pPr] if pPr is not None else [])+local_ls+inh
        algn=first_attr(ppr_chain,'algn') or 'l'
        marL=int(first_attr(ppr_chain,'marL') or 0); indent=int(first_attr(ppr_chain,'indent') or 0)
        def spc(tag):
            e=first_child(ppr_chain,tag)
            if e is None: return None
            if e.find(A+'spcPct') is not None: return ('pct',int(e.find(A+'spcPct').get('val'))/100000)
            if e.find(A+'spcPts') is not None: return ('pts',int(e.find(A+'spcPts').get('val'))/100)
        ln=spc('lnSpc'); sb=spc('spcBef'); sa=spc('spcAft')
        defr=[first_child([x],'defRPr') for x in ppr_chain]
        defr=[d for d in defr if d is not None]
        endp=p.find(A+'endParaRPr')
        runs=[]
        for el in p:
            t=el.tag.split('}')[1]
            if t in ('r','fld'):
                runs.append(('t',el))
            elif t=='br': runs.append(('br',el))
        # compute sizes
        def rprop(rp, attr):
            v = rp.get(attr) if rp is not None else None
            if v is None: v=first_attr(defr,attr)
            return v
        def rcolor(rp):
            for e in ([rp] if rp is not None else [])+defr:
                sf=e.find(A+'solidFill') if e is not None else None
                if sf is not None: return color_of(ctx,sf)
            return style_font_color or '#131317'
        def rfont(rp):
            for e in ([rp] if rp is not None else [])+defr:
                if e is None: continue
                l=e.find(A+'latin')
                if l is not None and l.get('typeface'): return l.get('typeface')
            return ''
        spans=[]; maxsz=0; ptxt=''
        for kind,el in runs:
            if kind=='br':
                spans.append('<br>'); ptxt+='\n'; continue
            rp=el.find(A+'rPr'); tx=el.find(A+'t'); s=(tx.text or '') if tx is not None else ''
            sz=int(rprop(rp,'sz') or 1800)/100*scale; maxsz=max(maxsz,sz)
            b=rprop(rp,'b'); i=rprop(rp,'i'); u=rprop(rp,'u')
            fnt=rfont(rp)
            bold = (b=='1') or bool(re.search(r'Bold|Black|Heavy',fnt))
            col=rcolor(rp)
            st=[f'font-size:{ctx.ptpx(sz):.2f}px',f'color:{col}']
            if bold: st.append('font-weight:700')
            if i=='1': st.append('font-style:italic')
            if u and u!='none': st.append('text-decoration:underline')
            cap=rprop(rp,'cap')
            if cap=='all': st.append('text-transform:uppercase')
            elif cap=='small': st.append('font-variant:small-caps')
            bl=rp.get('baseline') if rp is not None else None
            if bl and bl!='0': st.append('vertical-align:%s;font-size:%.2fpx'%('super' if int(bl)>0 else 'sub',ctx.ptpx(sz*0.7)))
            spans.append(f'<span style="{";".join(st)}">{esc(s)}</span>'); ptxt+=s
        if maxsz==0:
            sz=int((endp.get('sz') if endp is not None and endp.get('sz') else None) or first_attr(defr,'sz') or 1800)/100*scale
            maxsz=sz
        # bullets
        bullet=''
        if first_child(ppr_chain,'buNone') is None or (pPr is not None and (pPr.find(A+'buChar') is not None or pPr.find(A+'buAutoNum') is not None)):
            # determine nearest bullet spec
            bspec=None
            for e in ppr_chain:
                if e is None: continue
                if e.find(A+'buNone') is not None: bspec=None; break
                if e.find(A+'buChar') is not None: bspec=('c',e.find(A+'buChar').get('char')); break
                if e.find(A+'buAutoNum') is not None: bspec=('n',e.find(A+'buAutoNum').get('type')); break
            if bspec and ptxt.strip():
                bc=first_child(ppr_chain,'buClr')
                bcol=color_of(ctx,bc) if bc is not None else None
                ch=bspec[1] if bspec[0]=='c' else '•'
                ch={'Ø':'›','§':'▪','ü':'✓','Ÿ':'•','l':'•','q':'▪','n':'■'}.get(ch,ch)
                bst=f'color:{bcol};' if bcol else ''
                bullet=f'<span class="bu" data-b="{esc(ch)}" style="{bst}font-size:{ctx.ptpx(maxsz):.2f}px"></span>'
        lh = 1.2
        lhcss=''
        if ln:
            if ln[0]=='pct': lhcss=f'line-height:{max(0.8,ln[1]*1.2):.3f};'
            else: lhcss=f'line-height:{ctx.ptpx(ln[1]):.2f}px;'
        else: lhcss='line-height:1.2;'
        mt = (ctx.ptpx(sb[1]) if sb and sb[0]=='pts' else (ctx.ptpx(maxsz*sb[1]*1.2) if sb else 0))
        mb = (ctx.ptpx(sa[1]) if sa and sa[0]=='pts' else (ctx.ptpx(maxsz*sa[1]*1.2) if sa else 0))
        ta={'l':'left','ctr':'center','r':'right','just':'justify','dist':'justify'}.get(algn,'left')
        pl=ctx.px(marL); ti=ctx.px(indent)
        empty = not ptxt.strip()
        content=''.join(spans) if not empty else '&nbsp;'
        fs=f'font-size:{ctx.ptpx(maxsz):.2f}px;'
        if bullet:
            parts.append(f'<p style="{fs}{lhcss}margin:{mt:.1f}px 0 {mb:.1f}px 0;text-align:{ta};padding-left:{pl:.1f}px;text-indent:{ti:.1f}px">{bullet}{content}</p>')
        else:
            parts.append(f'<p style="{fs}{lhcss}margin:{mt:.1f}px 0 {mb:.1f}px 0;text-align:{ta};padding-left:{pl:.1f}px;text-indent:{ti:.1f}px">{content}</p>')
        plain.append(ptxt)
    return ''.join(parts), '\n'.join(plain)

# ---------------- geometry ----------------
def custgeom_path(cg, w, h):
    out=[]
    for path in cg.iter(A+'path'):
        pw=int(path.get('w') or 1) or 1; phh=int(path.get('h') or 1) or 1
        sx=w/pw; sy=h/phh
        for c in path:
            t=c.tag.split('}')[1]
            pts=[(int(pt.get('x'))*sx,int(pt.get('y'))*sy) for pt in c.findall(A+'pt')]
            if t=='moveTo': out.append('M%.2f %.2f'%pts[0])
            elif t=='lnTo': out.append('L%.2f %.2f'%pts[0])
            elif t=='cubicBezTo': out.append('C'+' '.join('%.2f %.2f'%p for p in pts))
            elif t=='quadBezTo': out.append('Q'+' '.join('%.2f %.2f'%p for p in pts))
            elif t=='close': out.append('Z')
    return ' '.join(out)

def blockarc_path(w,h,adj1,adj2,adj3):
    import math
    cx,cy=w/2,h/2; rx,ry=w/2,h/2
    t=adj3/100000*min(w,h)
    irx,iry=max(0.1,rx-t),max(0.1,ry-t)
    a1=adj1/60000; a2=adj2/60000
    sweep=(a2-a1)%360
    if sweep==0: sweep=360
    def pt(r1,r2,a): return (cx+r1*math.cos(math.radians(a)), cy+r2*math.sin(math.radians(a)))
    large=1 if sweep>180 else 0
    p1=pt(rx,ry,a1); p2=pt(rx,ry,a1+sweep); p3=pt(irx,iry,a1+sweep); p4=pt(irx,iry,a1)
    return (f'M{p1[0]:.2f} {p1[1]:.2f} A{rx:.2f} {ry:.2f} 0 {large} 1 {p2[0]:.2f} {p2[1]:.2f} '
            f'L{p3[0]:.2f} {p3[1]:.2f} A{irx:.2f} {iry:.2f} 0 {large} 0 {p4[0]:.2f} {p4[1]:.2f} Z')

# ---------------- shape rendering ----------------
def style_colors(ctx, sp):
    st=sp.find(P+'style')
    if st is None: return None,None,None,0,0
    def ref(tag):
        r=st.find(A+tag)
        if r is None: return None,0
        iv=r.get('idx') or '0'
        return color_of(ctx,r), (int(iv) if iv.isdigit() else 1)
    fc,fi=ref('fillRef'); lc,li=ref('lnRef'); fo,_=ref('fontRef')
    return (fc if fi>0 else None),(lc if li>0 else None),fo,fi,li

def fill_and_line(ctx, sp, chain):
    spPr=None
    for s in chain:
        e=s.find(P+'spPr')
        if e is not None and (e.find(A+'solidFill') is not None or e.find(A+'noFill') is not None or e.find(A+'ln') is not None or e.find(A+'gradFill') is not None):
            spPr=e; break
    if spPr is None: spPr=sp.find(P+'spPr')
    sfill,sline,sfont,fi,li=style_colors(ctx,sp)
    fill=None
    if spPr is not None and spPr.find(A+'noFill') is not None: fill=None
    elif spPr is not None and spPr.find(A+'solidFill') is not None: fill=color_of(ctx,spPr.find(A+'solidFill'))
    elif spPr is not None and spPr.find(A+'gradFill') is not None:
        gs=spPr.find(A+'gradFill').find(A+'gsLst'); fill=color_of(ctx,gs[0]) if gs is not None else None
    else: fill=sfill
    line=None; lw=0
    ln=spPr.find(A+'ln') if spPr is not None else None
    if ln is not None:
        if ln.find(A+'noFill') is not None: line=None
        elif ln.find(A+'solidFill') is not None: line=color_of(ctx,ln.find(A+'solidFill')); lw=int(ln.get('w') or 9525)
        else: line=sline; lw=int(ln.get('w') or 9525) if sline else 0
    else:
        line=sline; lw={1:9525,2:19050,3:28575}.get(li,9525) if sline else 0
    dash=None
    if ln is not None and ln.find(A+'prstDash') is not None and ln.find(A+'prstDash').get('val')!='solid': dash=ln.find(A+'prstDash').get('val')
    return fill,line,lw,sfont,dash

class Renderer:
    def __init__(self, ctx):
        self.ctx=ctx; self.counter=0; self.texts=[]
    def nid(self): self.counter+=1; return self.counter

    def slide_html(self, slide, sidx):
        ctx=self.ctx; self.texts=[]
        cmap=None
        mcm=slide.slide_layout.slide_master._element.find(P+'clrMap')
        cmap=dict(mcm.attrib) if mcm is not None else {}
        for e in (slide.slide_layout._element, slide._element):
            ov=e.find(P+'clrMapOvr')
            if ov is not None and ov.find(A+'overrideClrMapping') is not None: cmap=dict(ov.find(A+'overrideClrMapping').attrib)
        ctx.cmap=cmap
        bg=self.bg_color(slide)
        items=[]
        # layout + master decorative (non-placeholder) shapes
        for cont in (slide.slide_layout.slide_master, slide.slide_layout):
            if cont is slide.slide_layout.slide_master and slide.slide_layout._element.get('showMasterSp')=='0': continue
            for el in cont.shapes._spTree:
                tag=el.tag.split('}')[1]
                if tag in ('sp','pic','cxnSp','grpSp') and ph_info(el) is None:
                    items.append(self.shape(el, cont, slide, (0,0,1,1,0,0), deco=True))
        for el in slide.shapes._spTree:
            tag=el.tag.split('}')[1]
            if tag in ('sp','pic','cxnSp','grpSp','graphicFrame'):
                items.append(self.shape(el, slide, slide, (0,0,1,1,0,0)))
        body=''.join(x for x in items if x)
        return bg, body, self.texts

    def bg_color(self, slide):
        for e in (slide._element, slide.slide_layout._element, slide.slide_layout.slide_master._element):
            bg=e.find('.//'+P+'bg')
            if bg is None: continue
            bp=bg.find(P+'bgPr')
            if bp is not None and bp.find(A+'solidFill') is not None: return color_of(self.ctx,bp.find(A+'solidFill'))
            br=bg.find(P+'bgRef')
            if br is not None: return color_of(self.ctx,br)
        return '#FFFFFF'

    def tf(self, x,y,w,h, T):
        ox,oy,sx,sy,cx0,cy0=T
        return ox+(x-cx0)*sx, oy+(y-cy0)*sy, w*sx, h*sy

    def shape(self, el, part_owner, slide, T, deco=False):
        ctx=self.ctx; tag=el.tag.split('}')[1]
        nv=el.find('.//'+P+'cNvPr')
        if nv is not None and nv.get('hidden')=='1': return ''
        name=nv.get('name') if nv is not None else ''
        if tag=='grpSp':
            x=el.find(P+'grpSpPr/'+A+'xfrm')
            o=x.find(A+'off'); e=x.find(A+'ext'); co=x.find(A+'chOff'); ce=x.find(A+'chExt')
            gx,gy,gw,gh=self.tf(int(o.get('x')),int(o.get('y')),int(e.get('cx')),int(e.get('cy')),T)
            cw=int(ce.get('cx')) or 1; ch=int(ce.get('cy')) or 1
            T2=(gx,gy,gw/cw,gh/ch,int(co.get('x')),int(co.get('y')))
            inner=''.join(self.shape(c,part_owner,slide,T2) for c in el if c.tag.split('}')[1] in ('sp','pic','cxnSp','grpSp','graphicFrame'))
            gcls='grp'
            if '环形图' in name or 'donut' in name.lower(): gcls+=' donut'
            return f'<div class="{gcls}" data-name="{esc(name)}">{inner}</div>'
        chain=chain_for(ctx,slide,el) if (tag=='sp' and not deco) else [el]
        if tag=='pic' and not deco: chain=chain_for(ctx,slide,el)
        xf=xfrm_of(chain) if tag!='graphicFrame' else None
        if tag=='graphicFrame':
            x=el.find(P+'xfrm'); o=x.find(A+'off'); e=x.find(A+'ext')
            xf=(int(o.get('x')),int(o.get('y')),int(e.get('cx')),int(e.get('cy')))
        if tag=='cxnSp':
            x=el.find(P+'spPr/'+A+'xfrm')
            if x is None: return ''
            o=x.find(A+'off'); e=x.find(A+'ext'); xf=(int(o.get('x')),int(o.get('y')),int(e.get('cx')),int(e.get('cy')))
        if xf is None: return ''
        X,Y,Wd,Ht=self.tf(*xf,T)
        # skip off-slide
        if X>=ctx.sw or Y>=ctx.sh or X+Wd<=0 or Y+Ht<=0: return ''
        L,Tp,Wp,Hp=ctx.px(X),ctx.px(Y),ctx.px(Wd),ctx.px(Ht)
        pos=f'left:{L:.2f}px;top:{Tp:.2f}px;width:{max(Wp,0.5):.2f}px;height:{max(Hp,0.5):.2f}px'
        xfr=el.find('.//'+A+'xfrm')
        flip=''
        if xfr is not None and (xfr.get('flipH')=='1' or xfr.get('flipV')=='1'):
            flip=f';transform:scale({-1 if xfr.get("flipH")=="1" else 1},{-1 if xfr.get("flipV")=="1" else 1})'
        if tag=='cxnSp':
            fill,line,lw,_,dash=fill_and_line(ctx,el,[el])
            if not line: return ''
            sw=max(1,ctx.px(lw))
            x1,y1,x2,y2=0,0,Wp,Hp
            if xfr.get('flipH')=='1': x1,x2=x2,x1
            if xfr.get('flipV')=='1': y1,y2=y2,y1
            da=' stroke-dasharray="6 4"' if dash else ''
            return (f'<svg class="el ln" style="position:absolute;left:{L:.2f}px;top:{Tp:.2f}px;overflow:visible" width="{max(Wp,1):.2f}" height="{max(Hp,1):.2f}">'
                    f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{line}" stroke-width="{sw:.2f}"{da}/></svg>')
        if tag=='pic':
            return self.picture(el, part_owner, pos, Wp, Hp, flip, name)
        if tag=='graphicFrame':
            tbl=el.find('.//'+A+'tbl')
            if tbl is None: return ''
            return self.table(tbl, slide, pos, Wp, Hp)
        # sp
        g=el.find(P+'spPr/'+A+'prstGeom')
        if g is None:
            for s in chain[1:]:
                g=s.find(P+'spPr/'+A+'prstGeom')
                if g is not None: break
        cg=el.find(P+'spPr/'+A+'custGeom')
        prst=g.get('prst') if g is not None else ('cust' if cg is not None else 'rect')
        fill,line,lw,sfont,dash=fill_and_line(ctx,el,chain)
        shape_html=''
        cls='el'
        bw=ctx.px(lw) if line else 0
        if prst in ('rect','roundRect','snip1Rect','flowChartProcess','flowChartAlternateProcess') or prst=='':
            st=[pos]
            if fill: st.append(f'background:{fill}')
            if line: st.append(f'box-shadow:inset 0 0 0 {max(1,bw):.2f}px {line}')
            box=';'.join(st)
        elif prst=='ellipse':
            st=[pos,'border-radius:50%']
            if fill: st.append(f'background:{fill}')
            if line: st.append(f'box-shadow:inset 0 0 0 {max(1,bw):.2f}px {line}')
            box=';'.join(st)
        else:
            # vector shape via svg
            box=pos
            if prst=='blockArc':
                av={gd.get('name'):int(gd.get('fmla').split()[1]) for gd in g.iter(A+'gd')}
                d=blockarc_path(Wp,Hp,av.get('adj1',10800000),av.get('adj2',0),av.get('adj3',25000))
                cls+=' arc'
            elif prst=='cust' and cg is not None:
                d=custgeom_path(cg,Wp,Hp)
            elif prst in ('triangle',):
                d=f'M{Wp/2:.2f} 0 L{Wp:.2f} {Hp:.2f} L0 {Hp:.2f} Z'
            elif prst in ('trapezoid',):
                av={gd.get('name'):int(gd.get('fmla').split()[1]) for gd in g.iter(A+'gd')} if g is not None else {}
                a=av.get('adj',25000)/100000*min(Wp,Hp)
                flipv = xfr is not None and xfr.get('flipV')=='1'
                d=f'M{a:.2f} 0 L{Wp-a:.2f} 0 L{Wp:.2f} {Hp:.2f} L0 {Hp:.2f} Z'
            elif prst in ('homePlate','chevron','pentagon'):
                av={gd.get('name'):int(gd.get('fmla').split()[1]) for gd in g.iter(A+'gd')} if g is not None else {}
                a=av.get('adj',50000)/100000*min(Wp,Hp)
                if prst=='chevron': d=f'M0 0 L{Wp-a:.2f} 0 L{Wp:.2f} {Hp/2:.2f} L{Wp-a:.2f} {Hp:.2f} L0 {Hp:.2f} L{a:.2f} {Hp/2:.2f} Z'
                else: d=f'M0 0 L{Wp-a:.2f} 0 L{Wp:.2f} {Hp/2:.2f} L{Wp-a:.2f} {Hp:.2f} L0 {Hp:.2f} Z'
            elif prst in ('rightArrow',):
                d=f'M0 {Hp*0.25:.2f} L{Wp*0.7:.2f} {Hp*0.25:.2f} L{Wp*0.7:.2f} 0 L{Wp:.2f} {Hp/2:.2f} L{Wp*0.7:.2f} {Hp:.2f} L{Wp*0.7:.2f} {Hp*0.75:.2f} L0 {Hp*0.75:.2f} Z'
            elif prst=='line':
                d=f'M0 0 L{Wp:.2f} {Hp:.2f}'
            else:
                d=f'M0 0 H{Wp:.2f} V{Hp:.2f} H0 Z'
            fl=fill or 'none'
            strk=f' stroke="{line}" stroke-width="{max(1,bw):.2f}"' if line else ''
            shape_html=f'<svg class="geo" width="{Wp:.2f}" height="{Hp:.2f}" style="position:absolute;left:0;top:0;overflow:visible{flip}"><path d="{d}" fill="{fl}"{strk}/></svg>'
        # text
        txt_html=''
        tb=el.find(P+'txBody')
        plain=''
        if tb is not None and ''.join(tb.itertext()).strip():
            pi=ph_info(el); ph_type=pi[0] if pi else None
            bp=body_pr(chain)
            fsc=int(bp['_fontScale'])/100000 if bp.get('_fontScale') else 1.0
            lI=ctx.px(int(bp.get('lIns',91440))); rI=ctx.px(int(bp.get('rIns',91440)))
            tI=ctx.px(int(bp.get('tIns',45720))); bI=ctx.px(int(bp.get('bIns',45720)))
            anchor=bp.get('anchor','t'); jc={'t':'flex-start','ctr':'center','b':'flex-end'}.get(anchor,'flex-start')
            wrap=bp.get('wrap','square')
            font_color=None
            if sfont: font_color=sfont
            inner,plain=render_txbody(ctx,tb,chain,ph_type,font_color,fsc)
            ws='white-space:nowrap;' if wrap=='none' else ''
            vert=bp.get('vert')
            vcss='writing-mode:vertical-rl;' if vert in ('vert','eaVert') else ''
            kind='tt' if ph_type in ('title','ctrTitle') else 'tx'
            txt_html=(f'<div class="{kind}" style="position:absolute;left:0;top:0;right:0;bottom:0;padding:{tI:.2f}px {rI:.2f}px {bI:.2f}px {lI:.2f}px;'
                      f'display:flex;flex-direction:column;justify-content:{jc};{ws}{vcss}"><div class="ti">{inner}</div></div>')
            self.texts.append(plain)
        if not shape_html and not txt_html and not fill and not line: return ''
        dn=f' data-name="{esc(name)}"'
        return f'<div class="{cls}"{dn} style="{box}{flip if not shape_html else ""}">{shape_html}{txt_html}</div>'

    def picture(self, el, owner, pos, Wp, Hp, flip, name):
        ctx=self.ctx
        blip=el.find('.//'+A+'blip')
        if blip is None: return ''
        rid=blip.get(R+'embed'); svg=None
        for ext in blip.iter(SVGNS+'svgBlip'):
            svg=ext.get(R+'embed')
        part=owner.part
        cls=None
        try:
            if rid:
                ip=part.related_part(rid); cls=image_class(ctx, ip.blob, None, Wp)
            elif svg:
                ip=part.related_part(svg); cls=image_class(ctx, ip.blob, 'svg')
        except Exception as e:
            return ''
        if cls is None: return ''
        cg=el.find('.//'+A+'custGeom')
        clip=''
        if cg is not None:
            d=custgeom_path(cg,Wp,Hp)
            clip=f";clip-path:path('{d}');-webkit-clip-path:path('{d}')"
        zoom=' zoom' if (Wp>250 and Hp>120 and 'Placeholder' not in name and 'Graphic' not in name) else ''
        return f'<div class="el pic {cls}{zoom}" data-name="{esc(name)}" style="{pos}{clip}{flip}"></div>'

    def table(self, tbl, slide, pos, Wp, Hp):
        ctx=self.ctx
        cols=[ctx.px(int(g.get('w'))) for g in tbl.find(A+'tblGrid')]
        rows=tbl.findall(A+'tr')
        out=[f'<div class="el tbl" style="{pos}"><table style="width:{sum(cols):.2f}px"><colgroup>'+''.join(f'<col style="width:{c:.2f}px">' for c in cols)+'</colgroup>']
        for tr in rows:
            h=ctx.px(int(tr.get('h') or 0))
            out.append(f'<tr style="height:{h:.2f}px">')
            for tc in tr.findall(A+'tc'):
                if tc.get('hMerge')=='1' or tc.get('vMerge')=='1': continue
                span=''
                if tc.get('gridSpan'): span+=f' colspan="{tc.get("gridSpan")}"'
                if tc.get('rowSpan'): span+=f' rowspan="{tc.get("rowSpan")}"'
                tcPr=tc.find(A+'tcPr')
                st=[]
                if tcPr is not None:
                    if tcPr.find(A+'solidFill') is not None: st.append('background:'+color_of(ctx,tcPr.find(A+'solidFill')))
                    for side,tag in (('left','lnL'),('right','lnR'),('top','lnT'),('bottom','lnB')):
                        ln=tcPr.find(A+tag)
                        if ln is not None and ln.find(A+'solidFill') is not None:
                            st.append(f'border-{side}:{max(1,ctx.px(int(ln.get("w") or 9525))):.2f}px solid {color_of(ctx,ln.find(A+"solidFill"))}')
                        elif ln is not None and ln.find(A+'noFill') is not None:
                            st.append(f'border-{side}:none')
                    mL=ctx.px(int(tcPr.get('marL',91440))); mR=ctx.px(int(tcPr.get('marR',91440)))
                    mT=ctx.px(int(tcPr.get('marT',45720))); mB=ctx.px(int(tcPr.get('marB',45720)))
                    st.append(f'padding:{mT:.1f}px {mR:.1f}px {mB:.1f}px {mL:.1f}px')
                    st.append('vertical-align:'+{'ctr':'middle','b':'bottom'}.get(tcPr.get('anchor'),'top'))
                tb=tc.find(A+'txBody')
                inner,plain=render_txbody(ctx,tb,[tc],None,None) if tb is not None else ('','')
                self.texts.append(plain)
                out.append(f'<td{span} style="{";".join(st)}">{inner}</td>')
            out.append('</tr>')
        out.append('</table></div>')
        return ''.join(out)

def slide_kind(slide):
    n=slide.slide_layout.name
    if 'Chapter' in n: return 'chapter'
    if n=='Title Slide': return 'cover'
    if n=='Final Slide': return 'final'
    return 'content'

def slide_title(slide):
    for sh in slide.shapes:
        if sh.is_placeholder and sh.placeholder_format.type is not None and str(sh.placeholder_format.type).startswith(('TITLE','CENTER_TITLE')):
            return sh.text_frame.text.replace('\x0b',' ').replace('\n',' ').strip()
    for sh in slide.shapes:
        if sh.has_text_frame and sh.text_frame.text.strip(): return sh.text_frame.text.split('\n')[0][:40]
    return ''

def convert(path):
    ctx=Ctx(path)
    r=Renderer(ctx)
    slides=[]
    for i,s in enumerate(ctx.prs.slides,1):
        bg,body,texts=r.slide_html(s,i)
        slides.append(dict(idx=i,kind=slide_kind(s),bg=bg,body=body,texts=texts,title=slide_title(s)))
    css='\n'.join(v[1] for v in ctx.images.values())
    return ctx, slides, css
