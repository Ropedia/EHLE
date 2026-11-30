(()=>{
const roman=n=>['','I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII','XIII'][Number(n)]||String(n);
const $=id=>document.getElementById(id),root=$('film-orbit'),frames=$('film-frames'),dialog=$('viewer'),reduced=matchMedia('(prefers-reduced-motion: reduce)');let cases=[],buttons=[],dividers=[],positions=[],active=-1,pinned=null,phase=0,last=0,raf=null,mobile=false,geometry={},video=null,playToken=0,ready=false,hovering=false;
const traits={1:['presence'],2:['presence','identity'],3:['identity'],4:['presence'],5:['identity','motion'],6:['occlusion','identity'],7:['occlusion'],8:['presence','motion'],9:['presence'],10:['appearance'],11:['appearance'],12:['motion'],13:['motion','appearance']};
function open(item){document.dispatchEvent(new CustomEvent('xhand:open-case',{detail:{kind:'benchmark',categoryId:item.categoryId,recordIndex:item.recordIndex}}));}
function pausePreview(){playToken++;buttons.forEach(b=>b.classList.remove('is-playing'));}
function choose(index){if(index===active)return;if(active>=0)buttons[active].classList.remove('active');active=index;const item=cases[index%cases.length],button=buttons[index];button.classList.add('active');$('film-current-title').textContent=item.categoryTitle;document.querySelectorAll('[data-trait]').forEach(n=>n.classList.toggle('lit',traits[item.categoryId].includes(n.dataset.trait)));root.dataset.activeCase=item.id;document.querySelectorAll('.orbit-frame').forEach((b,i)=>b.setAttribute('aria-current',i===index?'true':'false'));}
// The rails, perforations and frame outlines share one projected ribbon surface.
function sample(distance,height=0){
 const g=geometry,d=((distance%g.total)+g.total)%g.total;let lo=1,hi=g.arc.length-1;
 while(lo<hi){const mid=(lo+hi)>>1;if(g.arc[mid].length<d)lo=mid+1;else hi=mid;}
 const a=g.arc[lo-1],b=g.arc[lo],theta=a.angle+(b.angle-a.angle)*(d-a.length)/(b.length-a.length);
 // An upright ribbon wound around a horizontal loop. Height is the film's vertical width.
 const x=g.rx*Math.cos(theta),z=g.depthRadius*Math.sin(theta),y=height;
 const cameraDepth=z*Math.cos(g.elevation)+y*Math.sin(g.elevation);
 const scale=g.focal/(g.focal-cameraDepth);
 return {x:g.cx+x*scale,y:g.cy+(z*Math.sin(g.elevation)-y*Math.cos(g.elevation))*scale,z:cameraDepth,scale,front:Math.sin(theta)>=0,theta};
}
function railPoints(height,start=0,end=1){const points=[];for(let i=0;i<=180;i++){const p=sample((start+(end-start)*i/180)*geometry.total,height);points.push([p.x,p.y]);}return points;}
function svgPath(points,closed=true){return points.map((p,i)=>(i?'L':'M')+p[0].toFixed(2)+','+p[1].toFixed(2)).join(' ')+(closed?' Z':'');}
function surfacePath(start,end,half){return svgPath([...railPoints(half,start,end),...railPoints(-half,start,end).reverse()]);}
function drawRails(){
 const half=geometry.fh/2+16;
 $('film-bed-back').setAttribute('d',surfacePath(.5,1,half));$('film-bed').setAttribute('d',surfacePath(0,.5,half));
 $('film-shadow').setAttribute('d',svgPath([...railPoints(half,0,.5),...railPoints(-half,0,.5).reverse()].map(([x,y])=>[x,y+4])));
 for(const [id,height]of [['film-rim-outer',half],['film-rim-inner',-half],['film-holes-outer',half-8],['film-holes-inner',-half+8]])$(id).setAttribute('d',svgPath(railPoints(height)));
}
function drawDivider(i){
 const n=buttons.length,g=geometry,d=(i/n+phase/(Math.PI*2))*g.total+g.total/(n*2),p=sample(d),before=sample(d-.5),after=sample(d+.5),angle=Math.atan2(after.y-before.y,after.x-before.x),scale=p.scale||1;
 const node=dividers[i];if(!node)return;node.style.width=Math.max(4,5*scale).toFixed(2)+'px';node.style.height=Math.max(24,g.fh*.68*scale).toFixed(2)+'px';node.style.transform='translate3d('+(p.x-node.offsetWidth/2).toFixed(2)+'px,'+(p.y-node.offsetHeight/2).toFixed(2)+'px,0) rotate('+(angle*180/Math.PI).toFixed(2)+'deg)';node.style.zIndex=String(Math.round(p.z+1600));
}
function draw(){
 if(!ready)return;const g=geometry;let best=-1,nearest=Infinity;const viewing=mobile?{x:innerWidth/2,y:72}:sample(g.total*.25);
 buttons.forEach((button,i)=>{
  let x,y,angle=0,fw=g.fw,fh=g.fh,points;
  if(mobile){x=((i*g.spacing+phase)%g.length+g.length)%g.length-g.spacing;y=72;points=[[0,0],[fw,0],[fw,fh],[0,fh]];button.classList.remove('back-face');button.dataset.face='front';}
  else{
   const d=(i/buttons.length+phase/(Math.PI*2))*g.total,p=sample(d),raw=[];x=p.x;y=p.y;
   // The video window bends with the film surface. Its vertical edges stay vertical.
   for(let k=0;k<=16;k++){const q=sample(d-g.fw/2+k/16*g.fw,g.fh/2);raw.push([q.x,q.y]);}
   for(let k=16;k>=0;k--){const q=sample(d-g.fw/2+k/16*g.fw,-g.fh/2);raw.push([q.x,q.y]);}
   const minX=Math.min(...raw.map(p=>p[0])),maxX=Math.max(...raw.map(p=>p[0])),minY=Math.min(...raw.map(p=>p[1])),maxY=Math.max(...raw.map(p=>p[1]));
   fw=Math.max(1,maxX-minX);fh=Math.max(1,maxY-minY);points=raw.map(([x,y])=>[x-minX,y-minY]);x=(minX+maxX)/2;y=(minY+maxY)/2;
   button.classList.toggle('back-face',!p.front);button.dataset.face=p.front?'front':'back';
   button.style.setProperty('--frame-light',String(.63+.15*Math.max(0,p.z/g.depthRadius)));
   button.style.zIndex=String(Math.round(p.z+1500));
  }
  button.style.width=fw.toFixed(2)+'px';button.style.height=fh.toFixed(2)+'px';
  const shape=points.map(([x,y])=>x.toFixed(2)+'px '+y.toFixed(2)+'px').join(',');button.style.clipPath='polygon('+shape+')';
  button.querySelector('.film-outline').setAttribute('viewBox','0 0 '+fw.toFixed(2)+' '+fh.toFixed(2));button.querySelector('.film-outline path').setAttribute('d',svgPath(points));
  button.style.transform='translate3d('+(x-fw/2).toFixed(2)+'px,'+(y-fh/2).toFixed(2)+'px,0) rotate('+(angle*180/Math.PI).toFixed(3)+'deg)';positions[i]={x,y};
  const dist=Math.hypot(x-viewing.x,(y-viewing.y)*2);if(dist<nearest){nearest=dist;best=i;}
 });
 if(pinned===null&&best>=0)choose(best);
}
function resize(){
 if(!ready)return;mobile=false;const w=$('hands-stage').clientWidth,h=$('hands-stage').clientHeight;
 if(mobile)geometry={fw:146,fh:104,spacing:158,length:buttons.length*158};
 else{
  const elevation=.62,rx=w/2-(w<1051?108:152),depthRadius=Math.max(210,h*.275)/Math.sin(elevation),arc=[{length:0,angle:0}];let total=0,previous={x:rx,y:0};
  for(let i=1;i<=720;i++){const angle=i/720*Math.PI*2,x=rx*Math.cos(angle),y=depthRadius*Math.sin(angle);total+=Math.hypot(x-previous.x,y-previous.y);arc.push({length:total,angle});previous={x,y};}
  const fw=Math.min(w<1051?165:215,total/buttons.length*.85),fh=w<1051?96:120;
  geometry={cx:w/2,cy:h*.465,rx,depthRadius,fw,fh,arc,total,elevation,focal:Math.max(1850,w*1.5)};drawRails();
 }
 phase=0;active=-1;pinned=null;buttons.forEach(b=>{b.classList.remove('active');b.style.removeProperty('z-index');});draw();
}
function tick(now){raf=null;if(!ready||document.hidden||dialog.open)return;if(last&&now-last<32){raf=requestAnimationFrame(tick);return;}const dt=last?Math.min((now-last)/1000,.12):0;last=now;if(pinned===null&&!hovering&&!reduced.matches){phase+=dt*(mobile?24:.12);draw();}raf=requestAnimationFrame(tick);}
function resume(){last=0;if(!raf)raf=requestAnimationFrame(tick);if(!reduced.matches&&!dialog.open&&!document.hidden)buttons.forEach(b=>b.querySelector('video')?.play().catch(()=>{}));}
async function init(){if(ready)return;try{const data=await(window.__xhandCatalogPromise||(window.__xhandCatalogPromise=fetch('gallery-data.json').then(r=>{if(!r.ok)throw Error('Catalog unavailable');return r.json()})));cases=data.categories.flatMap(category=>category.examples.map((example,recordIndex)=>({...example,categoryId:category.id,categoryTitle:category.title,categoryGroup:category.group,recordIndex})));
for(let i=0;i<cases.length;i++){const item=cases[i],b=document.createElement('button');b.type='button';b.className='orbit-frame';b.setAttribute('aria-label','View '+item.categoryTitle);const img=document.createElement('img');img.src=item.gtPoster||item.poster;img.alt='';img.decoding='async';const outline=document.createElementNS('http://www.w3.org/2000/svg','svg');outline.classList.add('film-outline');outline.setAttribute('aria-hidden','true');outline.append(document.createElementNS('http://www.w3.org/2000/svg','path'));b.append(img,outline);const frameVideo=document.createElement('video');frameVideo.muted=true;frameVideo.loop=true;frameVideo.autoplay=false;frameVideo.playsInline=true;frameVideo.preload='none';frameVideo.setAttribute('aria-hidden','true');frameVideo.dataset.src=item.filmVideo||item.annotatedWeb||item.preview;frameVideo.addEventListener('loadeddata',()=>frameVideo.play().catch(()=>{}),{once:true});frameVideo.addEventListener('playing',()=>b.classList.add('is-playing'));b.append(frameVideo);setTimeout(()=>{frameVideo.src=frameVideo.dataset.src;frameVideo.load();frameVideo.play().catch(()=>{});},i<4?0:600+(i-4)*250);b.addEventListener('pointerenter',e=>{if(e.pointerType==='touch')return;pinned=i;choose(i);});b.addEventListener('pointerleave',()=>{if(document.activeElement!==b)pinned=null;});b.addEventListener('focus',()=>{pinned=i;choose(i);});b.addEventListener('blur',()=>{pinned=null;});b.addEventListener('click',()=>open(item));frames.append(b);buttons.push(b);}
ready=true;resize();document.body.classList.add('film-ready');resume();
}catch(error){console.error(error);document.body.dataset.filmError=String(error.message||error);}}
$('film-current').addEventListener('click',()=>{if(active>=0)open(cases[active%cases.length].id)});window.addEventListener('resize',resize);document.addEventListener('visibilitychange',()=>{if(document.hidden){cancelAnimationFrame(raf);raf=null;pausePreview();}else resume();});new MutationObserver(()=>{if(dialog.open){cancelAnimationFrame(raf);raf=null;pausePreview();}else resume();}).observe(dialog,{attributes:true,attributeFilter:['open']});reduced.addEventListener('change',()=>{if(reduced.matches)pausePreview();else resume();});
// Load the film only after the first-view hand assets have finished.
if(document.body.dataset.ready==='true')init();else{const o=new MutationObserver(()=>{if(document.body.dataset.ready==='true'){o.disconnect();init();}});o.observe(document.body,{attributes:true,attributeFilter:['data-ready']});}
window.__film={get active(){return active>=0?cases[active%cases.length]:null},select(id){const index=cases.findIndex(c=>c.id===id);if(index>=0){pinned=index;choose(index);}},release(){pinned=null;},get geometry(){return geometry}};
})();