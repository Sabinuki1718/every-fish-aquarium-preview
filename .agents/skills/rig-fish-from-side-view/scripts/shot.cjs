// node shot.cjs jobs.json : [{glb,out,w,h,bg,shots:[{clip,t,view:[dir],tgt:[x,y,z],size,persp}]}] -> contact sheets
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
const T=path.join(__dirname,'../../fish-to-3d-aquarium/assets/three-offline.js');
(async()=>{const jobs=JSON.parse(fs.readFileSync(process.argv[2]));
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
await Promise.all(jobs.map(async j=>{const p=await b.newPage({viewport:{width:j.w*(j.cols||1),height:j.h*Math.ceil(j.shots.length/(j.cols||1))}});p.on('pageerror',e=>console.log('ERR',e.message));
await p.setContent('<body style="margin:0"><canvas id=c></canvas>');await p.addScriptTag({path:T});
const d=fs.readFileSync(j.glb).toString('base64');
const r=await p.evaluate(async({j,d})=>{const L=window.THREE,X=window;const G=L.GLTFLoader||X.GLTFLoader,R=L.RoomEnvironment||X.RoomEnvironment;
const u=Uint8Array.from(atob(d),c=>c.charCodeAt(0));const g=await new Promise((a,e)=>new G().parse(u.buffer,'',a,e));
const cols=j.cols||1,rows=Math.ceil(j.shots.length/cols);const q=new L.WebGLRenderer({canvas:document.getElementById('c'),antialias:true,preserveDrawingBuffer:true});q.setSize(j.w*cols,j.h*rows);q.outputColorSpace=L.SRGBColorSpace;q.toneMapping=L.NoToneMapping;
const s=new L.Scene();s.background=new L.Color(j.bg||'#ffffff');if(R){const m=new L.PMREMGenerator(q);s.environment=m.fromScene(new R(),.04).texture;s.environmentIntensity=.55}
s.add(new L.HemisphereLight(0xffffff,0xcfd6d6,1.5));const k=new L.DirectionalLight(0xffffff,1.3);k.position.set(1.5,2.5,1);s.add(k);s.add(g.scene);
if(j.mode)g.scene.traverse(n=>{if(n.isMesh)n.material=j.mode==='map'?new L.MeshBasicMaterial({map:n.material.map}):new L.MeshNormalMaterial()});const mx=new L.AnimationMixer(g.scene);q.setScissorTest(true);
j.shots.forEach((o,i)=>{mx.stopAllAction();g.scene.traverse(n=>n.isSkinnedMesh&&n.skeleton.pose());
if(o.clip){const c=g.animations.find(a=>a.name===o.clip);const a=mx.clipAction(c);a.play();mx.setTime(o.t)}
const v=new L.Vector3(...(o.view||[1,0,0])).normalize(),t=new L.Vector3(...(o.tgt||[0,0,0])),z=o.size||1.1,as=j.w/j.h;const cam=new L.OrthographicCamera(-z/2,z/2,z/as/2,-z/as/2,.01,20);cam.position.copy(t).addScaledVector(v,4);if(Math.abs(v.y)>.95)cam.up.set(1,0,0);cam.lookAt(t);
const x=(i%cols)*j.w,y=(rows-1-Math.floor(i/cols))*j.h;q.setViewport(x,y,j.w,j.h);q.setScissor(x,y,j.w,j.h);q.render(s,cam)});
const bx=new L.Box3().setFromObject(g.scene);return {clips:g.animations.map(a=>[a.name,a.duration]),box:[bx.min.toArray(),bx.max.toArray()]}},{j,d});
await p.locator('#c').screenshot({path:j.out});console.log(j.out,JSON.stringify(r))}));await b.close()})();
