const {chromium}=require('playwright');const fs=require('fs');
const LOGO='data:image/png;base64,'+fs.readFileSync('logo_w.png').toString('base64');
const N=JSON.parse(fs.readFileSync('narration.json')).chapters;
const T=Object.fromEntries(N.map(c=>[c.id,c.title]));T.c0='';T.outro='';
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
for(const [id,title] of Object.entries(T)){
 await p.setContent(`<html><head><link href="https://fonts.googleapis.com/css2?family=Jost:wght@500;600&family=Inter:wght@500&display=swap" rel="stylesheet"></head>
 <body style="margin:0;width:1080px;height:1920px;background:linear-gradient(165deg,#1A56DB 0%,#1C1678 70%,#141056 100%);position:relative;overflow:hidden">
 <div style="position:absolute;left:-200px;top:-260px;width:700px;height:700px;border-radius:50%;background:rgba(255,255,255,.05)"></div>
 <div style="position:absolute;right:-260px;bottom:-200px;width:800px;height:800px;border-radius:50%;background:rgba(255,255,255,.04)"></div>
 <img src="${LOGO}" style="position:absolute;left:50%;transform:translateX(-50%);top:${title?46:92}px;width:${title?230:300}px">
 ${title?`<div style="position:absolute;left:0;right:0;top:118px;text-align:center;color:#fff;font:600 46px Jost,sans-serif;letter-spacing:-.3px">${title}</div>`:''}
 <div style="position:absolute;left:187px;top:204px;width:706px;height:1492px;border-radius:60px;background:#0b0f19;box-shadow:0 30px 80px rgba(0,0,0,.45),inset 0 0 0 3px #2a3142"></div>
 </body></html>`);
 await p.waitForTimeout(1200);await p.screenshot({path:`top_${id}.png`});}
await b.close();console.log('ok')})();
