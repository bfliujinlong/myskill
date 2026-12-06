import json, re

SHELL_CSS = r"""
:root{--ink:#131317;--muted:#646E76;--blue:#005BFF}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:#0d0f11;overflow:hidden;-webkit-font-smoothing:antialiased}
body{font-family:Arial,"Helvetica Neue","Microsoft YaHei","PingFang SC","Noto Sans SC",sans-serif;font-variant-numeric:tabular-nums;color:var(--ink)}
#viewport{position:fixed;inset:0}
#stage{position:absolute;left:50%;top:50%;width:1600px;height:900px;transform-origin:center center;transform:translate(-50%,-50%)}
.slide{position:absolute;inset:0;overflow:hidden;opacity:0;visibility:hidden;transition:opacity .45s ease-out,visibility 0s linear .45s}
.slide.active{opacity:1;visibility:visible;transition:opacity .45s ease-out}
.el{position:absolute}
.grp{position:absolute;left:0;top:0;width:1600px;height:900px;pointer-events:none}
.grp .zoom{pointer-events:auto}
.pic{background-size:100% 100%;background-repeat:no-repeat;background-position:center}
.zoom{cursor:zoom-in}
.tx,.tt{overflow:visible}
.ti{width:100%}
.ti p{margin:0;word-break:normal;overflow-wrap:anywhere}
.tt .ti{font-family:Arial,"Helvetica Neue","Microsoft YaHei","PingFang SC",sans-serif;font-weight:700}
.bu{display:inline-block;width:1.05em;text-indent:0}
.bu::before{content:attr(data-b)}
.tbl table{border-collapse:collapse;table-layout:fixed}
.tbl td{overflow:hidden}
.tbl td p{margin:0}
/* reveal */
.slide [data-r]{opacity:0;transform:translateY(10px)}
.slide.built [data-r]{opacity:1;transform:none;transition:opacity .5s cubic-bezier(.2,.7,.2,1) calc(var(--d,0)*1ms),transform .5s cubic-bezier(.2,.7,.2,1) calc(var(--d,0)*1ms)}
.slide .donut .arc{opacity:0;transform:scale(.86) rotate(-12deg);transform-box:fill-box;transform-origin:center}
.slide.built .donut .arc{opacity:1;transform:none;transition:opacity .45s ease-out calc(var(--a,0)*90ms + 250ms),transform .6s cubic-bezier(.2,.7,.2,1) calc(var(--a,0)*90ms + 250ms)}
.slide.chapter .pic{transform:scale(1.04);transform-origin:70% 50%}
.slide.chapter.built .pic,.slide.cover.built .pic,.slide.final.built .pic{transform:none;transition:transform 5s ease-out}
.slide.cover .pic{transform:scale(1.03);transform-origin:80% 50%}
/* chrome */
#prog{position:fixed;left:0;top:0;height:3px;width:100%;background:var(--blue);transform-origin:left;transform:scaleX(0);transition:transform .45s ease;z-index:20}
.chrome{position:fixed;right:18px;bottom:16px;display:flex;align-items:center;gap:6px;z-index:20;font:600 12px/1 Arial,sans-serif;color:#9AA3AA;opacity:0;transition:opacity .25s}
.chrome:hover,.chrome.show{opacity:1}
.chrome button{width:34px;height:34px;display:grid;place-items:center;background:rgba(19,19,23,.86);color:#fff;border:1px solid #2E3439;cursor:pointer;font:inherit;font-size:15px}
.chrome button:hover{background:var(--blue);border-color:var(--blue)}
.chrome .ct{padding:0 10px;color:#C9CED3;background:rgba(19,19,23,.86);height:34px;display:grid;place-items:center;border:1px solid #2E3439}
#menu{position:fixed;inset:0;background:rgba(0,0,0,.78);z-index:30;display:none;align-items:center;justify-content:center}
#menu.open{display:flex}
#menu .pn{background:#131317;color:#fff;width:min(620px,92vw);max-height:84vh;overflow:auto;padding:18px 0;border:1px solid #2E3439}
#menu .hd{font:600 12px/1 Arial,sans-serif;color:#7E878E;padding:0 24px 12px}
#menu button{display:flex;gap:14px;width:100%;text-align:left;padding:9px 24px;font:500 15px/1.35 Arial,"Microsoft YaHei",sans-serif;color:#DDE1E4;background:none;border:0;cursor:pointer}
#menu button:hover,#menu button.cur{background:#22272B;color:#fff}
#menu button b{font:600 12px/1.7 Arial,sans-serif;color:var(--blue);min-width:26px}
#lb{position:fixed;inset:0;background:rgba(0,0,0,.9);z-index:40;display:none;align-items:center;justify-content:center;cursor:zoom-out}
#lb.open{display:flex}
#lb div{width:92vw;height:90vh;background-size:contain;background-repeat:no-repeat;background-position:center}
@media (prefers-reduced-motion: reduce){
  .slide,.slide [data-r],.slide .donut .arc,.slide .pic{transition:none!important;transform:none!important}
  .slide [data-r],.slide .donut .arc{opacity:1!important}
}
@media print{
  @page{size:1600px 900px;margin:0}
  html,body{overflow:visible;height:auto;background:#fff}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
  #viewport{position:static}
  #stage{position:static;transform:none!important}
  .slide{position:relative;opacity:1!important;visibility:visible!important;width:1600px;height:900px;break-after:page;page-break-after:always;transition:none}
  .slide [data-r],.slide .donut .arc,.slide .pic{opacity:1!important;transform:none!important}
  .chrome,#prog,#menu,#lb{display:none!important}
}
"""

SHELL_JS = r"""
(function(){
  var stage=document.getElementById('stage');
  var slides=[].slice.call(document.querySelectorAll('.slide'));
  var N=slides.length, cur=-1;
  var reduce=false; try{ reduce=window.matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(_){}
  function pad(n){return (n<10?'0':'')+n;}
  function fit(){var k=Math.min(window.innerWidth/1600,window.innerHeight/900); stage.style.transform='translate(-50%,-50%) scale('+k+')';}
  window.addEventListener('resize',fit); fit();
  // reveal setup: stagger top-level visual items
  slides.forEach(function(s){
    var items=[].slice.call(s.children), k=0;
    items.forEach(function(el){
      if(s.classList.contains('content') && el.getAttribute('data-ph')==='frame') return;
      if(el.classList.contains('donut')){ [].slice.call(el.querySelectorAll('.arc')).forEach(function(a,i){a.style.setProperty('--a',i);}); }
      el.setAttribute('data-r',''); el.style.setProperty('--d',Math.min(80+k*22,620)); k++;
    });
  });
  function autofit(root){
    var LIMIT=818;
    [].slice.call(root.querySelectorAll('.tx,.tt')).forEach(function(box){
      var ti=box.firstElementChild; if(!ti) return;
      ti.style.zoom=''; var host=box.parentElement; var top=host.offsetTop;
      if(host.parentElement && host.parentElement.classList.contains('grp')) top=host.offsetTop;
      var cs=getComputedStyle(box), pt=parseFloat(cs.paddingTop)||0;
      var nowrap=/nowrap/.test(box.getAttribute('style')||''), wl=box.clientWidth+2;
      function bad(){ var bottom=top+pt+ti.scrollHeight*(parseFloat(ti.style.zoom)||1); return (top<LIMIT && bottom>LIMIT+2) || (nowrap && ti.scrollWidth>wl); }
      var z=1,g=0;
      while(g<12 && bad() && z>0.8){ z=Math.round((z-0.02)*100)/100; ti.style.zoom=z; g++; }
    });
  }
  function go(n){
    n=Math.max(0,Math.min(N-1,n)); if(n===cur) return;
    if(cur>=0) slides[cur].classList.remove('active','built');
    cur=n; var el=slides[cur]; el.classList.add('active');
    try{ autofit(el); }catch(_){}
    var raf=window.requestAnimationFrame||function(f){return setTimeout(f,16);};
    raf(function(){raf(function(){el.classList.add('built');});});
    document.getElementById('prog').style.transform='scaleX('+((cur+1)/N)+')';
    document.getElementById('ct').textContent=pad(cur+1)+' / '+pad(N);
    try{ if(window.history && history.replaceState) history.replaceState(null,'','#'+(cur+1)); }catch(_){}
    [].slice.call(menuList.children).forEach(function(b,i){b.classList.toggle('cur',i===cur);});
  }
  var menu=document.getElementById('menu'), menuList=document.getElementById('menuList');
  slides.forEach(function(s,i){var b=document.createElement('button'); b.innerHTML='<b>'+pad(i+1)+'</b>'+s.getAttribute('data-title'); b.onclick=function(){go(i);menu.classList.remove('open');}; menuList.appendChild(b);});
  menu.addEventListener('click',function(e){if(e.target===menu) menu.classList.remove('open');});
  var lb=document.getElementById('lb'), lbi=lb.firstElementChild;
  [].slice.call(document.querySelectorAll('.zoom')).forEach(function(z){z.addEventListener('click',function(e){e.stopPropagation(); var bg=''; try{bg=getComputedStyle(z).backgroundImage;}catch(_){} lbi.style.backgroundImage=bg; lb.classList.add('open');});});
  lb.addEventListener('click',function(){lb.classList.remove('open');});
  function full(){try{ if(!document.fullscreenElement){var r=document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen(); if(r&&r.catch) r.catch(function(){});} else {var r2=document.exitFullscreen&&document.exitFullscreen(); if(r2&&r2.catch) r2.catch(function(){});} }catch(_){}}
  document.getElementById('bPrev').onclick=function(){go(cur-1);};
  document.getElementById('bNext').onclick=function(){go(cur+1);};
  document.getElementById('bMenu').onclick=function(){menu.classList.toggle('open');};
  document.getElementById('bFull').onclick=full;
  window.addEventListener('keydown',function(e){
    if(lb.classList.contains('open')){ if(e.key==='Escape') lb.classList.remove('open'); return; }
    if(menu.classList.contains('open') && (e.key==='Escape'||e.key==='m'||e.key==='M')){menu.classList.remove('open');return;}
    if(['ArrowRight','PageDown',' ','Enter'].indexOf(e.key)>=0){e.preventDefault();go(cur+1);}
    else if(['ArrowLeft','PageUp','Backspace'].indexOf(e.key)>=0){e.preventDefault();go(cur-1);}
    else if(e.key==='Home') go(0); else if(e.key==='End') go(N-1);
    else if(e.key==='f'||e.key==='F') full(); else if(e.key==='m'||e.key==='M') menu.classList.toggle('open');
  });
  var x0=null;
  window.addEventListener('touchstart',function(e){x0=e.touches[0].clientX;},{passive:true});
  window.addEventListener('touchend',function(e){if(x0===null)return; var dx=e.changedTouches[0].clientX-x0; if(Math.abs(dx)>50) go(cur+(dx<0?1:-1)); x0=null;});
  var ch=document.getElementById('chrome'), ht;
  window.addEventListener('mousemove',function(){ch.classList.add('show'); clearTimeout(ht); ht=setTimeout(function(){ch.classList.remove('show');},1800);});
  window.addEventListener('beforeprint',function(){slides.forEach(function(s){s.classList.add('built'); try{autofit(s);}catch(_){}});});
  var start=0; try{ start=Math.max(1,Math.min(N,parseInt((location.hash||'').slice(1),10)||1))-1; }catch(_){}
  go(start);
  try{ if(document.fonts && document.fonts.ready){ document.fonts.ready.then(function(){ try{autofit(slides[cur]);}catch(_){} }).catch(function(){}); } }catch(_){}
  window.__deck={go:go,N:N,autofit:autofit,cur:function(){return cur;}};
})();
"""

def build(slides, css_images, lang, title, chrome_labels):
    head=f'<!DOCTYPE html>\n<html lang="{lang}"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>\n<style>{SHELL_CSS}\n{css_images}</style></head><body>'
    parts=[head,'<div id="prog"></div><div id="viewport"><div id="stage">']
    for s in slides:
        t=s['title'].replace('"','&quot;')
        parts.append(f'<section class="slide {s["kind"]}" id="s{s["idx"]}" data-title="{t}" style="background:{s["bg"]}">{s["body"]}</section>')
    m,p,n,f,hd=chrome_labels
    parts.append(f'</div></div><div class="chrome" id="chrome"><button id="bMenu" title="{m}" aria-label="{m}">≡</button><button id="bPrev" title="{p}" aria-label="{p}">‹</button><span class="ct" id="ct">01 / {len(slides):02d}</span><button id="bNext" title="{n}" aria-label="{n}">›</button><button id="bFull" title="{f}" aria-label="{f}">⤢</button></div>')
    parts.append(f'<div id="menu"><div class="pn"><div class="hd">{hd}</div><nav id="menuList"></nav></div></div><div id="lb"><div></div></div>')
    parts.append('<script>'+SHELL_JS+'</script></body></html>')
    return ''.join(parts)
