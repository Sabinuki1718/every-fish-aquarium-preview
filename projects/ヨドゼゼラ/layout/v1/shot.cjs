// 使い方: node shot.cjs（リポジトリの three-offline.js と承認済みGLBを読み、画像を4枚書き出す）
const fs=require('fs'),path=require('path'),os=require('os'),{chromium}=require('playwright');
(async()=>{const d=__dirname,P=path.join(d,'../..'),t=fs.mkdtempSync(path.join(os.tmpdir(),'lay')),g=n=>fs.readFileSync(path.join(P,'species/biwia-yodoensis/model/glb',n)).toString('base64');
fs.copyFileSync(path.join(d,'scene.html'),t+'/scene.html');fs.copyFileSync(path.join(P,'../../.agents/skills/fish-to-3d-aquarium/assets/three-offline.js'),t+'/lib.js');
fs.writeFileSync(t+'/male.js','const MALE_GLB="'+g('yodo_m-v1.glb')+'"');fs.writeFileSync(t+'/female.js','const FEMALE_GLB="'+g('yodo_f-v3.glb')+'"');fs.writeFileSync(t+'/layout.js','const LAYOUT='+fs.readFileSync(d+'/layout.json','utf8'));
const b=await chromium.launch(),p=await b.newPage({viewport:{width:1600,height:1060}});p.on('pageerror',e=>console.log('ERR',String(e)));p.on('console',m=>m.type()=='error'&&console.log(m.text()));
await p.goto('file://'+t+'/scene.html');await p.waitForFunction('window.ok',null,{timeout:60000});console.log(JSON.stringify(await p.evaluate('info')));
for(const n of ['front','quarter','top','fish']){await p.evaluate(n=>shot(n),n);await p.locator('canvas').screenshot({path:d+'/'+n+'.png'})}
await b.close();fs.rmSync(t,{recursive:true})})()
