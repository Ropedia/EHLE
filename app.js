import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createHandRig } from './hand-rig.js';
const host=document.querySelector('#hands-stage'),status=document.querySelector('#render-status'),dialog=document.querySelector('#viewer');
document.querySelector('#explore')?.addEventListener('click',()=>dialog.showModal());
document.querySelector('#close-viewer').addEventListener('click',()=>dialog.close());
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
const v=(x=0,y=0,z=0)=>new THREE.Vector3(x,y,z);
const cycle=5.6,motionSpeed=.75;let renderer,scene,camera,art,hand,contact,skinMaterial,tipLocal,raf,clockStart=performance.now(),clockOffset=0,paused=false,debugTime=null;
let glyphMaterial,glowMaterial,glyphWidth=.19,rig,touchLight;const paths=[[],[]];
const clamp=x=>Math.max(0,Math.min(1,x));
const smooth=x=>{x=clamp(x);return x*x*(3-2*x)};
function pointOnStroke(which,t){const path=paths[which],scaled=clamp(t)*(path.length-1),i=Math.min(path.length-2,Math.floor(scaled));return path[i].clone().lerp(path[i+1],scaled-i);}
async function buildGlyph(){
 let family='XCalligraphy';
 try{const font=new FontFace(family,'url(assets/fonts/nothingyoucoulddo/NothingYouCouldDo.ttf)',{style:'normal',weight:'400'});await font.load();document.fonts.add(font);document.body.dataset.glyphFont='Nothing You Could Do';}catch(error){console.warn('Typeface fallback',error);family='Georgia';document.body.dataset.glyphFont='Georgia';}
 const original=document.createElement('canvas');original.width=1024;original.height=1024;const context=original.getContext('2d',{willReadFrequently:true});context.font='400 820px '+family;const metrics=context.measureText('X'),width=metrics.actualBoundingBoxLeft+metrics.actualBoundingBoxRight,height=metrics.actualBoundingBoxAscent+metrics.actualBoundingBoxDescent;
 context.fillStyle='white';context.fillText('X',(1024-width)/2+metrics.actualBoundingBoxLeft,(1024-height)/2+metrics.actualBoundingBoxAscent);
 const pixels=context.getImageData(0,0,1024,1024).data;let x0=1024,x1=0,y0=1024,y1=0;
 for(let y=0;y<1024;y++)for(let x=0;x<1024;x++)if(pixels[(y*1024+x)*4+3]>20){x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y);}
 const padding=44,bw=x1-x0+1,bh=y1-y0+1,canvas=document.createElement('canvas');canvas.width=bw+padding*2;canvas.height=bh+padding*2;const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(original,x0,y0,bw,bh,padding,padding,bw,bh);
 const alpha=ctx.getImageData(0,0,canvas.width,canvas.height).data;glyphWidth=.216*canvas.width/canvas.height;
 // Two uncluttered handwritten strokes, projected onto the actual ink.
 function inkAt(x,y){x=Math.round(x);y=Math.round(y);return x>=0&&y>=0&&x<canvas.width&&y<canvas.height&&alpha[(y*canvas.width+x)*4+3]>100;}
 function nearestInk(x,y){if(inkAt(x,y))return [x,y];let best=[x,y],distance=Infinity;for(let r=1;r<Math.max(bw,bh)*.20;r++){for(let k=-r;k<=r;k++){for(const [dx,dy]of [[k,-r],[k,r],[-r,k],[r,k]])if(inkAt(x+dx,y+dy)){const d=dx*dx+dy*dy;if(d<distance){distance=d;best=[x+dx,y+dy];}}}if(Number.isFinite(distance))break;}return best;}
 const gestures=[
  [[[.245,.025],[.36,.26],[.69,.69],[.96,.975]]],
  [[[.875,.105],[.79,.30],[.28,.76],[.055,.955]]]
 ];
 for(let branch=0;branch<2;branch++){
  const raw=[];
  for(const segment of gestures[branch])for(let i=0;i<=160;i++){
   const t=i/160,u=1-t,weights=[u*u*u,3*u*u*t,3*u*t*t,t*t*t];const x=segment.reduce((n,p,j)=>n+p[0]*weights[j],0),y=segment.reduce((n,p,j)=>n+p[1]*weights[j],0);raw.push(nearestInk(padding+x*bw,padding+y*bh));
  }
  for(let pass=0;pass<2;pass++){const copy=raw.map(p=>p.slice());for(let i=1;i<raw.length-1;i++)raw[i]=nearestInk((copy[i-1][0]+copy[i][0]*2+copy[i+1][0])/4,(copy[i-1][1]+copy[i][1]*2+copy[i+1][1])/4);}
  const distances=[0];for(let i=1;i<raw.length;i++)distances.push(distances.at(-1)+Math.hypot(raw[i][0]-raw[i-1][0],raw[i][1]-raw[i-1][1]));
  let cursor=1;for(let i=0;i<=240;i++){const d=distances.at(-1)*i/240;while(cursor<distances.length-1&&distances[cursor]<d)cursor++;const t=(d-distances[cursor-1])/Math.max(1e-9,distances[cursor]-distances[cursor-1]);const q=nearestInk(raw[cursor-1][0]*(1-t)+raw[cursor][0]*t,raw[cursor-1][1]*(1-t)+raw[cursor][1]*t);paths[branch].push(v((q[0]/canvas.width-.5)*glyphWidth,(.5-q[1]/canvas.height)*.216,0));}
 }
 const mask=new THREE.CanvasTexture(canvas);mask.colorSpace=THREE.NoColorSpace;
 const haloCanvas=document.createElement('canvas');haloCanvas.width=canvas.width;haloCanvas.height=canvas.height;const halo=haloCanvas.getContext('2d');halo.filter='blur(22px)';halo.drawImage(canvas,0,0);const haloMask=new THREE.CanvasTexture(haloCanvas);haloMask.colorSpace=THREE.NoColorSpace;
 const vertex=`varying vec2 uvv;void main(){uvv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;
 const uniforms={mask:{value:mask},spot:{value:new THREE.Vector2(.5,.5)},strength:{value:0},aspect:{value:canvas.width/canvas.height}};
 glyphMaterial=new THREE.ShaderMaterial({transparent:true,depthWrite:false,uniforms,vertexShader:vertex,fragmentShader:`uniform sampler2D mask;uniform vec2 spot;uniform float strength;uniform float aspect;varying vec2 uvv;void main(){float a=texture2D(mask,uvv).a;if(a<.01)discard;vec2 d=(uvv-spot)*vec2(aspect,1.);float hot=exp(-dot(d,d)/.010)*strength;vec3 color=mix(vec3(.78,.97,.64),vec3(.96,1.,.82),hot);gl_FragColor=vec4(color,a);}`});
 const glyph=new THREE.Mesh(new THREE.PlaneGeometry(glyphWidth,.216),glyphMaterial);glyph.renderOrder=1;art.add(glyph);
 glowMaterial=new THREE.ShaderMaterial({transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,uniforms:{...uniforms,mask:{value:haloMask}},vertexShader:vertex,fragmentShader:`uniform sampler2D mask;uniform vec2 spot;uniform float strength;uniform float aspect;varying vec2 uvv;void main(){vec2 d=(uvv-spot)*vec2(aspect,1.);float hot=exp(-dot(d,d)/.024)*strength;gl_FragColor=vec4(.58,1.,.22,texture2D(mask,uvv).a*hot*1.05);}`});
 const glow=new THREE.Mesh(new THREE.PlaneGeometry(glyphWidth,.216),glowMaterial);glow.position.z=.001;glow.renderOrder=2;art.add(glow);
 window.__glyphPaths=paths;
}
let handScale=.98;
function setHand(target,gesture,time){
 rig.pose(time,gesture);const localTip=rig.contactPoint();
 const yaw=gesture.yaw,roll=.025+.12*gesture.pressure-.13*gesture.lift;
 const q=new THREE.Quaternion().setFromAxisAngle(v(0,0,1),yaw).multiply(new THREE.Quaternion().setFromAxisAngle(v(0,1,0),Math.PI-.10)).multiply(new THREE.Quaternion().setFromAxisAngle(v(1,0,0),roll));
 hand.quaternion.copy(q);hand.position.copy(target).sub(localTip.multiplyScalar(handScale).applyQuaternion(q));hand.visible=true;skinMaterial.opacity=1;
}
function poseAt(seconds){
 const t=((seconds%cycle)+cycle)%cycle;let a=0,b=0,ink=false,tilt=0,target,stage;
 if(t<1.9){a=smooth(t/1.9);target=pointOnStroke(0,a);ink=true;stage='stroke-1';}
 else if(t<2.8){a=1;const s=smooth((t-1.9)/.9);target=pointOnStroke(0,1).lerp(pointOnStroke(1,0),s);target.x+=.022*Math.sin(Math.PI*s);target.z=.052*Math.sin(Math.PI*s);tilt=-.12*Math.sin(Math.PI*s);stage='lift';}
 else if(t<4.7){a=1;b=smooth((t-2.8)/1.9);target=pointOnStroke(1,b);ink=true;stage='stroke-2';}
 else{a=b=1;const s=smooth((t-4.7)/.9);target=pointOnStroke(1,1).lerp(pointOnStroke(0,0),s);target.x-=.018*Math.sin(Math.PI*s);target.z=.052*Math.sin(Math.PI*s);tilt=-.12*Math.sin(Math.PI*s);stage='return';}
 const progress=stage==='stroke-1'?a:stage==='stroke-2'?b:0;
 const pressure=ink?Math.pow(Math.sin(Math.PI*progress),.70):0;
 const lift=Math.max(0,-tilt)/.12;
 let yaw=.08;
 if(stage==='stroke-1')yaw=.06+.28*a;
 else if(stage==='stroke-2')yaw=.38-.28*b;
 else if(stage==='lift')yaw=.34+.04*smooth((t-1.9)/.9);
 else yaw=.10-.04*smooth((t-4.7)/.9);
 setHand(target,{pressure,lift,progress,yaw},t);touchLight.position.set(target.x,target.y,.02);touchLight.intensity=ink?.0015:0;
 const active=stage==='stroke-1'?0:stage==='stroke-2'?1:-1;let strength=ink?1:0,spot=target;
 if(stage==='lift'){strength=1-smooth((t-1.9)/.14);spot=pointOnStroke(0,1);}if(stage==='return'){strength=1-smooth((t-4.7)/.14);spot=pointOnStroke(1,1);}
 glyphMaterial.uniforms.spot.value.set(spot.x/glyphWidth+.5,spot.y/.216+.5);glyphMaterial.uniforms.strength.value=strength;
 const actual=rig.contactPoint().multiplyScalar(handScale).applyQuaternion(hand.quaternion).add(hand.position);
 window.__drawingState={stage,time:t,stroke1:a,stroke2:b,baseXVisible:true,highlightStroke:active,handOpacity:1,contact:ink,pressure,fingerAngles:rig.angles,tipError:actual.distanceTo(target)};
 renderer.render(scene,camera);
}
function resize(){
 const w=host.clientWidth,h=host.clientHeight,mobile=w<651,half=.4,units=h/(2*half);renderer.setSize(w,h,false);camera.left=-half*w/h;camera.right=half*w/h;camera.top=half;camera.bottom=-half;camera.updateProjectionMatrix();
 handScale=mobile?.78:.98;if(hand)hand.scale.setScalar(handScale);
 const heading=document.querySelector('.wordmark h1'),slot=document.querySelector('#brand-x-slot'),font=parseFloat(getComputedStyle(heading).fontSize),strokeHeight=font*1.85;
 slot.style.width=(strokeHeight*glyphWidth/.216)+'px';
 const hostBox=host.getBoundingClientRect(),k=hostBox.width/w||1,raw=slot.getBoundingClientRect(),box={left:(raw.left-hostBox.left)/k,top:(raw.top-hostBox.top)/k,width:raw.width/k,height:raw.height/k},cx=box.left+box.width/2,cy=box.top+box.height*.52;
 art.visible=raw.width>0;art.scale.setScalar(strokeHeight/(.216*units));art.position.set((cx-w/2)/units,(h/2-cy)/units,0);
 const entry=document.querySelector('#x-entry');if(entry&&!raw.width)entry.style.display='none';else if(entry)Object.assign(entry.style,{left:(cx-glyphWidth*art.scale.x*units/2)+'px',top:(cy-.108*art.scale.x*units)+'px',width:(glyphWidth*art.scale.x*units)+'px',height:(.216*art.scale.x*units)+'px'});
 if(hand)poseAt(debugTime??(paused?0:clockOffset+(performance.now()-clockStart)/1000*motionSpeed));
}
function tick(now){raf=null;if(paused||document.hidden||dialog.open||debugTime!==null)return;poseAt(clockOffset+(now-clockStart)/1000*motionSpeed);raf=requestAnimationFrame(tick);}
function start(){if(raf===null||raf===undefined)raf=requestAnimationFrame(tick);}
async function init(){renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'});renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setClearColor(0x080908,0);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1;host.append(renderer.domElement);scene=new THREE.Scene();camera=new THREE.OrthographicCamera(-1,1,1,-1,.01,10);camera.position.set(0,0,2);art=new THREE.Group();scene.add(art);
 scene.add(new THREE.HemisphereLight(0xf3f0e7,0x484644,.8));const key=new THREE.DirectionalLight(0xffffff,1.6);key.position.set(-.7,.5,.65);scene.add(key);const fill=new THREE.DirectionalLight(0xe1e7e8,.3);fill.position.set(.7,-.3,.8);scene.add(fill);
 const [,data]=await Promise.all([buildGlyph(),new GLTFLoader().loadAsync('assets/models/right.glb')]);
 skinMaterial=new THREE.MeshPhysicalMaterial({color:0xe0d9cc,roughness:.64,metalness:0,clearcoat:.06,clearcoatRoughness:.8,side:THREE.DoubleSide,transparent:true});
 skinMaterial.onBeforeCompile=shader=>{
 shader.uniforms.pointDpr={value:Math.min(devicePixelRatio,2)};
 shader.vertexShader='varying float armY;\n'+shader.vertexShader;
 shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\narmY=position.y;');
 shader.fragmentShader='uniform float pointDpr;varying float armY;\n'+shader.fragmentShader;
 shader.fragmentShader=shader.fragmentShader.replace('#include <dithering_fragment>',`
  float luminance=clamp(dot(gl_FragColor.rgb,vec3(.2126,.7152,.0722)),0.,1.);
  vec2 cell=mod(gl_FragCoord.xy/pointDpr,2.65)-1.325;
  float radius=mix(.43,1.02,smoothstep(.12,.90,luminance));
  float coverage=1.-smoothstep(radius-.16,radius+.10,length(cell));
  if(coverage<.015)discard;
  gl_FragColor.rgb=vec3(.40+.58*luminance);
  gl_FragColor.a*=coverage*smoothstep(-.145,-.008,armY);
  #include <dithering_fragment>
 `);
 };
 rig=createHandRig(data,skinMaterial);hand=rig.group;hand.scale.setScalar(handScale);art.add(hand);
 touchLight=new THREE.PointLight(0xa6fc85,.002,.075,2);art.add(touchLight);
 resize();status.hidden=true;document.body.dataset.ready='true';window.addEventListener('resize',resize);start();
 document.addEventListener('visibilitychange',()=>{if(document.hidden){clockOffset+=(performance.now()-clockStart)/1000*motionSpeed;cancelAnimationFrame(raf);raf=null;}else{clockStart=performance.now();start();}});
 document.querySelector('#explore')?.addEventListener('click',()=>{clockOffset+=(performance.now()-clockStart)/1000*motionSpeed;cancelAnimationFrame(raf);raf=null;});dialog.addEventListener('close',()=>{debugTime=null;clockStart=performance.now();start();});
 window.__hands={scene,camera,render:renderer,composition:art,rig,resize,seek(t){debugTime=t;cancelAnimationFrame(raf);raf=null;poseAt(t);},play(){debugTime=null;clockOffset=0;clockStart=performance.now();paused=false;start();}};
}
init().catch(error=>{console.error(error);status.textContent='3D preview unavailable';document.body.classList.add('render-fallback')});
