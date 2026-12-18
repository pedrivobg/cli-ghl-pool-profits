const {chromium}=require('playwright');const fs=require('fs');const PW=fs.readFileSync('pw.txt','utf8');
(async()=>{const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:1440,height:900}});const p=await ctx.newPage();
await p.goto('https://app.poolprofits.com/',{waitUntil:'networkidle',timeout:60000}).catch(()=>{});
await p.fill('input[type=email], input[name=email]','pedro+loomdemo@poolprofits.com');await p.fill('input[type=password]',PW);
await p.click('button:has-text("Sign in")');await p.waitForTimeout(8000);await p.screenshot({path:'l1.png'});console.log('url',p.url());
let txt=await p.evaluate(()=>document.body.innerText.slice(0,500));console.log(txt.replace(/\n+/g,' | '));
if(/send code|send security code|email/i.test(txt) && !/enter/i.test(txt)){const s=await p.$('button:has-text("Send")');if(s){await s.click();await p.waitForTimeout(4000);await p.screenshot({path:'l1b.png'});txt=await p.evaluate(()=>document.body.innerText.slice(0,500));console.log('after send',txt.replace(/\n+/g,' | '));}}
if(/code|OTP|verif/i.test(txt)){
  console.log('WAITING_OTP');
  for(let i=0;i<150&&!fs.existsSync('otp.txt');i++) await p.waitForTimeout(2000);
  const code=fs.readFileSync('otp.txt','utf8').trim();const ins=await p.$$('input:visible');
  if(ins.length>=6){for(let i=0;i<6;i++) await ins[i].fill(code[i])} else await ins[0].fill(code);
  const c=await p.$('button:has-text("Confirm")')||await p.$('button:has-text("Verify")');if(c) await c.click(); else await p.keyboard.press('Enter');
  await p.waitForTimeout(12000);console.log('url2',p.url());await p.screenshot({path:'l2.png'});}
await ctx.storageState({path:'state_demo.json'});await b.close()})();
