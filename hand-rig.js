import * as THREE from 'three';
const V=(x=0,y=0,z=0)=>new THREE.Vector3(x,y,z);
const normalizeWeights=map=>{const a=[...map].sort((x,y)=>y[1]-x[1]).slice(0,4),sum=a.reduce((n,p)=>n+p[1],0)||1;return new Map(a.map(([i,w])=>[i,w/sum]));};
function mixWeights(items){const map=new Map();for(const [weights,factor]of items)for(const [bone,w]of weights)map.set(bone,(map.get(bone)||0)+w*factor);return normalizeWeights(map);}
export function createHandRig(gltf,material){
 const source=gltf.scene;source.updateMatrixWorld(true);let original;source.traverse(n=>{if(n.isSkinnedMesh)original=n;});original.skeleton.update();
 const wrist=source.getObjectByName('wrist').getWorldPosition(V()),up=source.getObjectByName('middle-finger-phalanx-proximal').getWorldPosition(V()).sub(wrist).normalize();const across=V(0,0,-1);across.addScaledVector(up,-across.dot(up)).normalize();const front=across.clone().cross(up).normalize();
 function canonical(world){const p=world.clone().sub(wrist),y=p.dot(up);return V(p.dot(across)*.91,y+.15*Math.max(0,y-.067),p.dot(front)*.94);}
 const rest=original.skeleton.bones.map(b=>canonical(b.getWorldPosition(V()))),names=original.skeleton.bones.map(b=>b.name),byName=Object.fromEntries(names.map((n,i)=>[n,i])),wristIndex=byName.wrist;
 const raw=[],indices=original.geometry.index.array,skinIndex=original.geometry.attributes.skinIndex,skinWeight=original.geometry.attributes.skinWeight;
 for(let i=0;i<original.geometry.attributes.position.count;i++){const p=V();original.getVertexPosition(i,p);p.applyMatrix4(original.matrixWorld);const weights=new Map();for(let k=0;k<4;k++){const weight=skinWeight.array[i*4+k];if(weight>0)weights.set(skinIndex.array[i*4+k],weight);}raw.push({p:canonical(p),weights:normalizeWeights(weights)});}
 let vertices=[],triangles=[];const unique=new Map();
 function vertex(item){const key=item.p.toArray().map(x=>Math.round(x*1e6)).join(',');if(unique.has(key))return unique.get(key);const index=vertices.length;vertices.push(item);unique.set(key,index);return index;}
 const cut=-.003;
 for(let i=0;i<indices.length;i+=3){const polygon=[raw[indices[i]],raw[indices[i+1]],raw[indices[i+2]]],out=[];for(let j=0;j<3;j++){const a=polygon[j],b=polygon[(j+1)%3],ai=a.p.y>=cut,bi=b.p.y>=cut;if(ai)out.push(a);if(ai!==bi){const t=(cut-a.p.y)/(b.p.y-a.p.y);out.push({p:a.p.clone().lerp(b.p,t),weights:mixWeights([[a.weights,1-t],[b.weights,t]])});}}for(let j=1;j+1<out.length;j++)triangles.push(vertex(out[0]),vertex(out[j]),vertex(out[j+1]));}
 const edges=new Map();for(let i=0;i<triangles.length;i+=3)for(const [a,b]of [[triangles[i],triangles[i+1]],[triangles[i+1],triangles[i+2]],[triangles[i+2],triangles[i]]]){const key=[Math.min(a,b),Math.max(a,b)].join(',');if(!edges.has(key))edges.set(key,{a,b,count:0});edges.get(key).count++;}
 const boundary=[...edges.values()].filter(e=>e.count===1),next=new Map(boundary.map(e=>[e.a,e.b]));let ring=[];if(boundary.length){let current=boundary[0].a;const seen=new Set();while(current!==undefined&&!seen.has(current)){seen.add(current);ring.push(current);current=next.get(current);}}
 if(ring.length>5){
 const center=V();for(const i of ring)center.add(vertices[i].p);center.divideScalar(ring.length);
 const rx=Math.max(...ring.map(i=>Math.abs(vertices[i].p.x-center.x))),rz=Math.max(...ring.map(i=>Math.abs(vertices[i].p.z-center.z)));
 let previous=ring;
 for(let row=1;row<=24;row++){
  const t=row/24,following=[],blend=Math.min(1,t/.3);const eased=blend*blend*(3-2*blend);
  for(const i of ring){const p=vertices[i].p,angle=Math.atan2((p.z-center.z)/rz,(p.x-center.x)/rx);const ex=rx*Math.cos(angle),ez=rz*Math.sin(angle);
   const x=(p.x-center.x)*(1-eased)+ex*eased,z=(p.z-center.z)*(1-eased)+ez*eased;
   following.push(vertices.length);vertices.push({p:V(center.x+x*(1+.25*t+.07*Math.sin(Math.PI*t))-.003*t*Math.sin(Math.PI*t),cut-.19*t,center.z+z*(1+.22*t)),weights:new Map([[wristIndex,1]])});
  }
  for(let j=0;j<ring.length;j++){const k=(j+1)%ring.length;triangles.push(previous[j],following[j],following[k],previous[j],following[k],previous[k]);}previous=following;
 }
}
 // Subdivide positions and skin weights together; each finger remains independently articulated.
 for(let iteration=0;iteration<1;iteration++){
  const adjacent=vertices.map(()=>new Set()),ed=new Map();for(let i=0;i<triangles.length;i+=3){const a=triangles[i],b=triangles[i+1],c=triangles[i+2];for(const [x,y,z]of [[a,b,c],[b,c,a],[c,a,b]]){adjacent[x].add(y);adjacent[y].add(x);const key=[Math.min(x,y),Math.max(x,y)].join(',');if(!ed.has(key))ed.set(key,{a:x,b:y,opposite:[]});ed.get(key).opposite.push(z);}}
  const bounds=vertices.map(()=>[]);for(const e of ed.values())if(e.opposite.length===1){bounds[e.a].push(e.b);bounds[e.b].push(e.a);}
  const newer=vertices.map((item,i)=>{const ns=[...adjacent[i]],boundary=bounds[i],items=[];if(boundary.length===2){items.push([i,.75],...boundary.map(j=>[j,.125]));}else{const beta=ns.length===3?3/16:3/(8*ns.length);items.push([i,1-ns.length*beta],...ns.map(j=>[j,beta]));}const p=V();items.forEach(([j,w])=>p.addScaledVector(vertices[j].p,w));return {p,weights:mixWeights(items.map(([j,w])=>[vertices[j].weights,w]))};});
  for(const e of ed.values()){const items=e.opposite.length===2?[[e.a,.375],[e.b,.375],...e.opposite.map(j=>[j,.125])]:[[e.a,.5],[e.b,.5]],p=V();items.forEach(([j,w])=>p.addScaledVector(vertices[j].p,w));e.index=newer.length;newer.push({p,weights:mixWeights(items.map(([j,w])=>[vertices[j].weights,w]))});}
  const middle=(a,b)=>ed.get([Math.min(a,b),Math.max(a,b)].join(',')).index,newTriangles=[];for(let i=0;i<triangles.length;i+=3){const a=triangles[i],b=triangles[i+1],c=triangles[i+2],ab=middle(a,b),bc=middle(b,c),ca=middle(c,a);newTriangles.push(a,ab,ca,ab,b,bc,ca,bc,c,ab,bc,ca);}vertices=newer;triangles=newTriangles;
 }
 // Subtle dorsal knuckle volumes preserve the finger joints instead of a smooth glove shape.
 for(const item of vertices){for(const name of names){if(!/phalanx-(proximal|intermediate)/.test(name)||name.startsWith('thumb'))continue;const j=rest[byName[name]],dx=item.p.x-j.x,dy=item.p.y-j.y,r=name.includes('proximal')?.007:.0047,dorsal=Math.max(0,Math.min(1,(j.z-item.p.z)/.004));item.p.z-=(name.includes('proximal')?.0013:.00075)*Math.exp(-(dx*dx+dy*dy)/(r*r))*dorsal;}}
 const positions=[],joints=[],weights=[];for(const item of vertices){positions.push(...item.p.toArray());const items=[...item.weights];for(let k=0;k<4;k++){joints.push(items[k]?.[0]??0);weights.push(items[k]?.[1]??0);}}
 const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));geo.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(joints,4));geo.setAttribute('skinWeight',new THREE.Float32BufferAttribute(weights,4));geo.setIndex(triangles);geo.computeVertexNormals();
 const group=new THREE.Group(),bones=names.map((name,i)=>{const b=new THREE.Bone();b.name=name;b.position.copy(rest[i]);group.add(b);return b;});
 const mesh=new THREE.SkinnedMesh(geo,material);mesh.frustumCulled=false;group.add(mesh);group.updateMatrixWorld(true);const skeleton=new THREE.Skeleton(bones);skeleton.calculateInverses();mesh.bind(skeleton);
 const fingertipBones=new Set([byName['index-finger-phalanx-distal'],byName['index-finger-tip']]);let longest=-Infinity;for(const item of vertices)if([...item.weights].some(([i,w])=>fingertipBones.has(i)&&w>.25))longest=Math.max(longest,item.p.y);
 let contactIndex=0,maxZ=-Infinity;vertices.forEach((item,i)=>{if(item.p.y>longest-.006&&[...item.weights].some(([j,w])=>fingertipBones.has(j)&&w>.25)&&item.p.z>maxZ){contactIndex=i;maxZ=item.p.z;}});
 const fingers=['thumb','index-finger','middle-finger','ring-finger','pinky-finger'];
 // Nail shading belongs to the skin surface, avoiding detached rigid nail pieces.
 const colors=[];for(const item of vertices){let nail=0;for(const name of fingers){const distal=byName[name+'-phalanx-distal'],tip=byName[name+'-tip'];if(distal===undefined||tip===undefined)continue;const center=rest[distal].clone().lerp(rest[tip],.52),dx=(item.p.x-center.x)/.004,dy=(item.p.y-center.y)/.006,dorsal=Math.max(0,Math.min(1,(center.z-item.p.z)/.004));nail=Math.max(nail,Math.exp(-(dx*dx+dy*dy)*1.4)*dorsal);}colors.push(1+.12*nail,1+.11*nail,1+.10*nail);}geo.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));material.vertexColors=true;
 let padIndex=contactIndex,bestPad=-Infinity;vertices.forEach((item,i)=>{if(item.p.y>longest-.018&&item.p.y<longest-.010&&[...item.weights].some(([j,w])=>fingertipBones.has(j)&&w>.25)&&item.p.z>bestPad){padIndex=i;bestPad=item.p.z;}});
 let contactRoll=0;
 function rotate(ids,pivot,axis,angle){const q=new THREE.Quaternion().setFromAxisAngle(axis,angle);for(const id of ids){bones[id].position.sub(pivot).applyQuaternion(q).add(pivot);bones[id].quaternion.premultiply(q);}}
 let angles=[];
 function pose(time,gesture={}){
  bones.forEach((b,i)=>{b.position.copy(rest[i]);b.quaternion.identity();});angles=[];
  const pressure=gesture.pressure??0,lift=gesture.lift??0,progress=gesture.progress??0;
  contactRoll=Math.min(1,pressure*.78);
  for(let f=0;f<fingers.length;f++){
   const name=fingers[f],stages=f===0?['metacarpal','phalanx-proximal','phalanx-distal','tip']:['phalanx-proximal','phalanx-intermediate','phalanx-distal','tip'],ids=stages.map(s=>byName[name+'-'+s]);
   const direction=rest[ids.at(-1)].clone().sub(rest[ids[0]]);
   const spread=Math.atan2(direction.x,direction.y)*(f===0?.48:.45)+(f-2)*(.012*lift-.004*pressure);
   rotate(ids,bones[ids[0]].position.clone(),V(0,0,1),spread);
   const axis=V(1,0,0).applyAxisAngle(V(0,0,1),spread);
   const follow=Math.max(0,pressure*(1-.08*f)+.06*Math.sin(Math.PI*progress)*f);
   const base=[[.16,.20,.11],[.07,.08,.035],[.34,.52,.20],[.46,.64,.23],[.57,.73,.26]][f];
   const gain=[[.15,.14,.08],[.27,.22,.12],[.29,.30,.14],[.27,.28,.13],[.25,.26,.12]][f];
   const values=base.map((a,k)=>Math.max(.015,a+gain[k]*(f===1?pressure:follow)-lift*(f===1?.04:.08)));
   values.forEach((a,k)=>rotate(ids.slice(k),bones[ids[k]].position.clone(),axis,a));angles.push(values);
  }
  group.updateMatrixWorld(true);skeleton.update();
 }
 function contactPoint(){group.updateMatrixWorld(true);skeleton.update();return mesh.getVertexPosition(contactIndex,V()).lerp(mesh.getVertexPosition(padIndex,V()),contactRoll);}
 pose(0,{});return {group,mesh,bones,pose,contactPoint,get angles(){return angles;}};
}
