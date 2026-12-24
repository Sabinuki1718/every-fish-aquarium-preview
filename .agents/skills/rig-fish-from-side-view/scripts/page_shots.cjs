// 確認ページの撮影: node page_shots.cjs 出力フォルダ/index.html 出力の前置き 幅 高さ '[[{"act":"spawn","view":"side"},4.3], ...]'
const {chromium}=require('playwright'),path=require('path');(async()=>{const[,,pg,out,w,h,L]=process.argv;const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const p=await b.newPage({viewport:{width:+w,height:+h}});p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>m.type()==='error'&&console.log('CON',m.text()));await p.goto('file://'+path.resolve(pg));await p.waitForFunction('window.__ready');
let i=0;for(const[o,t]of JSON.parse(L)){for(let k=0;k<2;k++)await p.evaluate(([o,t])=>window.__shot({who:'pair',view:'side',...o},t),[o,t]);await p.screenshot({path:`${out}${i++}.png`})}
console.log('撮影',i,'横はみ出し',await p.evaluate('document.documentElement.scrollWidth-innerWidth'));await b.close()})();
