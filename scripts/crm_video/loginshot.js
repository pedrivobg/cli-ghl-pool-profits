const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const c=await b.newContext({viewport:{width:1600,height:900},deviceScaleFactor:1.2});const p=await c.newPage();
await p.goto('https://app.poolprofits.com/',{waitUntil:'networkidle',timeout:90000}).catch(()=>{});
await p.getByText('Sign into your account').waitFor({timeout:60000});await p.waitForTimeout(15000);

await p.screenshot({path:'login.png'});await b.close();console.log('ok')})();
