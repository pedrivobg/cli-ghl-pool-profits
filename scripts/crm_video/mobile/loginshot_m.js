const {chromium,devices}=require('playwright');
(async()=>{const b=await chromium.launch();const c=await b.newContext({...devices['iPhone 14 Pro'],deviceScaleFactor:2});const p=await c.newPage();
await p.goto('https://app.poolprofits.com/',{waitUntil:'networkidle',timeout:90000}).catch(()=>{});
await p.getByText('Sign into your account').waitFor({timeout:60000});await p.waitForTimeout(12000);
await p.screenshot({path:'login_m.png'});await b.close();console.log('ok')})();
