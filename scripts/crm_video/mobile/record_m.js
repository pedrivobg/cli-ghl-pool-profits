// Phone version: records the CRM walkthrough in an iPhone viewport as screencast frames, timed to timing.json.
const {chromium,devices}=require('playwright');const fs=require('fs');
const L='hmzX5j1dPhOQKX2dH4kf';const B='https://app.poolprofits.com/v2/location/'+L;
const TM=Object.fromEntries(JSON.parse(fs.readFileSync('timing.json')).map(c=>[c.id,c]));
const LEAD=0.5, TAIL=0.7, DEBUG=!!process.env.DEBUG;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const b64=f=>'data:image/png;base64,'+fs.readFileSync(f).toString('base64');
const FONT=`<link href="https://fonts.googleapis.com/css2?family=Jost:wght@500;600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">`;
fs.rmSync('frames',{recursive:true,force:true});fs.mkdirSync('frames',{recursive:true});fs.mkdirSync('dbg',{recursive:true});
const MODAL_CSS=`.crm-opportunities-modal-body .grid.grid-cols-2{grid-template-columns:1fr!important}`;

(async()=>{
 const b=await chromium.launch();
 const LOGO=b64('logo_w.png');
 const ctx=await b.newContext({...devices['iPhone 14 Pro'],viewport:{width:393,height:852},deviceScaleFactor:2,storageState:'state_demo.json'});
 await ctx.addInitScript({content:"try{localStorage.setItem('contact-details-sidebar-active-option-id','contact')}catch(e){}"});
 await ctx.addInitScript({content:fs.readFileSync('overlay.js','utf8')});
 await ctx.addInitScript({content:fs.readFileSync('fixmodal.js','utf8')});
 const p=await ctx.newPage();
 const W=390,H=844;
 const dbg=async n=>{if(DEBUG)await p.screenshot({path:`dbg/${n}.png`,scale:'css'})};
 const go=async u=>{await p.goto(B+u,{waitUntil:'domcontentloaded',timeout:90000});await p.waitForTimeout(12000);
   await p.getByText('Not now',{exact:true}).click({timeout:1500}).catch(()=>{});
   await p.addStyleTag({content:MODAL_CSS});await p.evaluate(()=>window.__ov.ensure());};
 const ov=(fn,...a)=>p.evaluate(([fn,a])=>window.__ov[fn](...a),[fn,a]);
 let cx=200,cy=500;
 const move=async(x,y,ms=700)=>{await ov('cur',x,y,ms);await sleep(ms);cx=x;cy=y;};
 const tapXY=async(x,y)=>{await move(x,y,600);await ov('rip',x,y);await p.mouse.click(x,y);await sleep(250)};
 const tapLoc=async loc=>{const bb=await loc.first().boundingBox({timeout:4000}).catch(()=>null);if(!bb){console.log('no box');return}await tapXY(bb.x+Math.min(bb.width/2,140),bb.y+bb.height/2)};
 const box=async loc=>loc.first().boundingBox({timeout:2500}).catch(()=>null);
 const pad=(r,d=4)=>r&&{x:r.x-d,y:r.y-d,width:r.width+2*d,height:r.height+2*d};
 const esc=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
 const colHead=name=>p.locator('div,span').filter({hasText:new RegExp('^\\W*'+esc(name)+'$')}).last();
 const scroller=()=>p.evaluate(()=>{const s=document.querySelector('.opportunities-scroll');if(s)s.setAttribute('data-board','1');return !!s});
 const scrollBoard=dx=>p.evaluate(dx=>{const s=document.querySelector('[data-board]');if(s)s.scrollBy({left:dx,behavior:'smooth'})},dx);
 const colJS=(name,h,doScroll)=>p.evaluate(([name,h,doScroll])=>{
   const s=document.querySelector('.opportunities-scroll');if(!s)return null;
   const norm=t=>(t||'').replace(/^[^A-Za-z0-9]+/,'').trim();
   let hit=null;for(const e of s.querySelectorAll('div,span')){if(e.children.length>3)continue;if(norm(e.innerText)===name)hit=e;}
   if(!hit)return null;let x=hit;while(x.parentElement&&x.getBoundingClientRect().width<240)x=x.parentElement;
   if(doScroll){const r=x.getBoundingClientRect(),sr=s.getBoundingClientRect();s.scrollBy({left:r.x-sr.x-4,behavior:'smooth'});return {scrolled:true}}
   const r=x.getBoundingClientRect();return {x:r.x,y:r.y,width:Math.min(r.width,330),height:Math.max(r.height,h)}},[name,h||150,!!doScroll]);
 const colRect=(name,h)=>colJS(name,h,false);
 const col=async(name,h)=>{let ok=await colJS(name,h,true);for(let i=0;!ok&&i<16;i++){await p.evaluate(()=>document.querySelector('.opportunities-scroll').scrollBy({left:290}));await sleep(250);ok=await colJS(name,h,true)}if(!ok){console.log('col not found',name);return null}await sleep(750);return colRect(name,h)};
 const home=async()=>{await scroller();await p.evaluate(()=>{const s=document.querySelector('[data-board]');if(s)s.scrollTo({left:0})});await sleep(700)};
 const waitDrawer=async()=>{await p.locator('#record-details-new-ui').first().waitFor({state:'visible',timeout:8000}).catch(()=>console.log('drawer wait timeout'));await sleep(500)};
 const tab=async y=>{await tapXY(367,y);await sleep(1400)};
 const closeModal=async()=>{for(let i=0;i<3;i++){const x=p.locator('button[aria-label="Close"], .hr-modal__close, [class*="close"]').filter({visible:true});
   if(await p.locator('#record-details-new-ui, .crm-opportunities-modal-body').filter({visible:true}).count()===0)break;
   await p.keyboard.press('Escape');await sleep(900)}};
 const openEdit=async name=>{await p.locator('#record-details-new-ui').getByText(name).first().click();await sleep(2500);await p.evaluate(()=>window.__fixModal());await sleep(300)};
 const stageItem=()=>p.locator('#opportunitiesForm .hr-form-item').filter({hasText:/^Stage/}).first();

 // screencast
 const cdp=await ctx.newCDPSession(p);const frames=[];let n=0;
 cdp.on('Page.screencastFrame',async f=>{n++;const fn=`frames/f${String(n).padStart(6,'0')}.jpg`;fs.writeFileSync(fn,Buffer.from(f.data,'base64'));
   frames.push({f:fn,t:f.metadata.timestamp});cdp.send('Page.screencastFrameAck',{sessionId:f.sessionId}).catch(()=>{});});
 const marks=[];let t0=0;
 const begin=async id=>{lastId=id;await sleep(400);t0=Date.now()/1000;marks.push({id,t0,dur:TM[id].dur+LEAD+TAIL});
   await p.evaluate(()=>{const c=document.getElementById('__ov');c.style.opacity=.999;requestAnimationFrame(()=>c.style.opacity=1)});};
 let lastId='';const at=async s=>{const w=(t0+LEAD+s)*1000-Date.now();if(w>0)await sleep(w);else console.log('late',lastId,s.toFixed(1),(-w/1000).toFixed(1),'s')};
 const cue=(id,k)=>TM[id].cues[k]||0;
 const end=async id=>{await at(TM[id].dur+TAIL-0.05)};

 await go('/opportunities/list');await scroller();
 await cdp.send('Page.startScreencast',{format:'jpeg',quality:92,maxWidth:786,maxHeight:1704,everyNthFrame:1});
 await ov('cur',200,500,0);

 // ---------- c0 intro
 const intro=`${FONT}<div style="position:absolute;inset:0;background:linear-gradient(160deg,#1A56DB 0%,#1C1678 100%);display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff;text-align:center;padding:0 28px">
  <style>@keyframes up{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:none}}.a{opacity:0;animation:up .9s cubic-bezier(.2,.7,.2,1) forwards}
  .sw{transition:opacity .6s}.pill{font:500 14px Inter,sans-serif;padding:9px 14px;border-radius:999px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.28)}</style>
  <img src="${LOGO}" class="a" style="width:200px;animation-delay:.2s">
  <div class="a" style="font:600 38px/1.1 Jost,sans-serif;margin-top:30px;letter-spacing:-.3px;animation-delay:.6s">Managing your leads</div>
  <div class="a" style="font:500 19px Inter,sans-serif;margin-top:10px;color:#cfe0ff;animation-delay:1s">from your phone</div>
  <div id="appbox" class="sw" style="opacity:0;margin-top:40px;display:flex;flex-direction:column;align-items:center;gap:12px">
   <div style="font:600 18px Inter,sans-serif">📱 Pool Profits app</div>
   <div style="display:flex;gap:10px"><span class="pill"> App Store</span><span class="pill">▶ Google Play</span></div>
   <div style="font:400 15px/1.4 Inter,sans-serif;color:#cfe0ff;margin-top:4px">Same login as<br><b style="color:#fff;font-weight:600">app.poolprofits.com</b></div>
  </div></div>`;
 await ov('card',intro);await sleep(700);
 await begin('c0');
 await at(cue('c0','app'));await p.evaluate(()=>document.getElementById('appbox').style.opacity=1);
 await end('c0');

 // ---------- c1 where leads live
 await ov('card',null);await sleep(700);
 await begin('c1');
 await ov('curShow',1);
 {const side=await box(p.locator('a',{hasText:'Opportunities'}).filter({visible:true}));
  if(side){await move(side.x+28,side.y+side.height/2,700);await ov('hl',pad(side,2),'<b>Opportunities</b>')}}
 await at(cue('c1','opps')+1.6);
 {const pipe=await box(p.getByText('Pool Leads',{exact:true}));if(pipe){await move(pipe.x+60,pipe.y+pipe.height/2,700);await ov('hl',{x:pipe.x-14,y:pipe.y-10,width:250,height:pipe.height+20},'Pipeline: <b>Pool Leads</b>')}}
 await at(cue('c1','newlead'));{const nl=await colRect('New Lead',100);if(nl)await ov('hl',nl,'Every new lead lands here <b>automatically</b>')}
 await at(cue('c1','card'));{const sc=await box(p.getByText('Sarah Mitchell – inbound call'));
  if(sc){await move(sc.x+sc.width/2,sc.y+30,700);let card=await p.getByText('Sarah Mitchell – inbound call').first().evaluate(e=>{let x=e;while(x.parentElement&&x.getBoundingClientRect().height<150)x=x.parentElement;const r=x.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height}}).catch(()=>null);
   if(!card||card.height>300)card={x:sc.x-12,y:sc.y-20,width:290,height:150};await ov('hl',card,'Name + source (<b>inbound call</b>)','above')}}
 await dbg('c1');
 await end('c1');

 // ---------- c2 stages
 await ov('hl',null);await home();await sleep(600);
 await begin('c2');
 await at(cue('c2','swipe'));
 {const r=await colRect('New Lead',100);if(r){await move(330,r.y+300,500);await move(120,r.y+300,800);}}
 const st=[['s_nr','No Response - Follow Up','<b>3 texts over ~5 days</b>, then Lost<br>A reply stops them'],
  ['s_ic','In Communication','<b>Nothing is sent</b>'],['s_ic2','Scheduled','<b>Nothing is sent</b>'],
  ['s_qs','Quote Sent','Sends <b>2 follow-up texts</b>'],['s_won','Won - Weekly Pool Service','<b>Welcome</b> + later a <b>review request</b>']];
 for(const [k,name,lab] of st){const t=k==='s_ic2'?cue('c2','s_ic')+1.4:cue('c2',k)-0.6;await at(t);await ov('hl',null);
   const r=await col(name,120);if(r){await ov('hl',r,lab);await move(r.x+r.width/2,r.y+r.height/2+30,500)}}
 await dbg('c2');
 await end('c2');

 // ---------- c3 moving a card (phone: open card -> Opportunity -> Stage)
 await ov('hl',null);await home();await sleep(500);
 await begin('c3');
 await at(cue('c3','open'));
 await tapLoc(p.getByText('Sarah Mitchell – inbound call'));await waitDrawer();
 await dbg('c3a');
 await at(cue('c3','opptab')-0.6);await tab(238);await p.locator('#record-details-new-ui').getByText('Primary Opportunity').first().waitFor({state:'visible',timeout:5000}).catch(()=>console.log('opps tab not loaded'));
 {const oc=await box(p.locator('#record-details-new-ui').getByText('Sarah Mitchell – inbound call'));
  if(oc){await ov('hl',{x:oc.x-14,y:oc.y-34,width:300,height:110},null);await tapXY(oc.x+60,oc.y+oc.height/2);await ov('hl',null);}
  await sleep(2400);await ov('hl',null);await p.evaluate(()=>window.__fixModal());}
 await dbg('c3b');
 await at(cue('c3','stage')-0.3);
 {const si=stageItem();await si.scrollIntoViewIfNeeded().catch(()=>{});await sleep(500);
  const sel=si.locator('[class*=select]').first();const bb=await box(sel);if(bb){await ov('hl',pad(bb,6),null);await tapXY(bb.x+bb.width/2,bb.y+bb.height/2)}await sleep(700)}
 await dbg('c3c');
 await at(cue('c3','pick'));
 {const opt=p.locator('.hr-base-select-option').filter({hasText:'In Communication'}).first();const bb=await box(opt);
  if(bb){await ov('hl',pad(bb,3),null);await sleep(500);await tapXY(bb.x+bb.width/2,bb.y+bb.height/2)}await sleep(600)}
 {const sel=stageItem().locator('[class*=select]').first();const bb=await box(sel);if(bb)await ov('hl',pad(bb,6),'New stage: <b>In Communication</b>','below')}
 await at(cue('c3','save'));
 {const up=p.locator('button').filter({hasText:/^\s*Update\s*$/}).filter({visible:true}).last();const bb=await box(up);
  if(bb){await ov('hl',pad(bb,4),'Tap <b>Update</b> · the stage triggers the follow-ups','above');await sleep(800);await tapXY(bb.x+bb.width/2,bb.y+bb.height/2)}}
 await sleep(2500);await ov('hl',null);await dbg('c3d');
 await end('c3');

 // ---------- c4 won and lost (reopen the stage list)
 if(await p.locator('#opportunitiesForm').filter({visible:true}).count()===0){
   if(await p.locator('#record-details-new-ui').filter({visible:true}).count()===0){await tapLoc(p.getByText('Sarah Mitchell – inbound call'));await waitDrawer();await tab(238);await sleep(1500);}
   await openEdit('Sarah Mitchell – inbound call');}
 {const si=stageItem();await si.scrollIntoViewIfNeeded().catch(()=>{});await sleep(400)}
 await dbg('c4pre');
 await begin('c4');
 await at(cue('c4','won'));
 {const sel=stageItem().locator('[class*=select]').first();const bb=await box(sel);if(bb)await tapXY(bb.x+bb.width/2,bb.y+bb.height/2);await sleep(700);
  const w1=p.locator('.hr-base-select-option').filter({hasText:'Won - Pool Construction'}).first();await w1.scrollIntoViewIfNeeded().catch(()=>{});await sleep(500);
  const a=await box(p.locator('.hr-base-select-option').filter({hasText:'Won - Weekly'}));const c=await box(w1);
  if(a&&c)await ov('hl',{x:a.x-2,y:a.y-2,width:a.width+4,height:c.y+c.height-a.y+4},'Closed the deal? Pick the <b>right Won stage</b>','above');}
 await dbg('c4a');
 await at(cue('c4','lost'));
 {await p.evaluate(()=>{const o=[...document.querySelectorAll('.hr-base-select-option')].pop();let x=o;while(x&&!(x.scrollHeight>x.clientHeight+5&&/(auto|scroll)/.test(getComputedStyle(x).overflowY)))x=x.parentElement;if(x)x.scrollBy({top:600,behavior:'smooth'})});await sleep(900);
  const sp=p.locator('.hr-base-select-option').filter({hasText:/Spam/}).first();
  const a=await box(p.locator('.hr-base-select-option').filter({hasText:/Not Qualified/}));const c=await box(sp);
  if(a&&c)await ov('hl',{x:a.x-2,y:Math.min(a.y,c.y)-2,width:a.width+4,height:Math.abs(c.y+c.height-a.y)+4},'Not a fit: <b>Lost / Not Qualified</b><br>Spam: <b>Spam</b>','above');}
 await dbg('c4b');
 await end('c4');

 // ---------- c5 contact details + notes (Maria)
 await ov('hl',null);await p.keyboard.press('Escape');await sleep(600);
 {const c=p.locator('button').filter({hasText:/^\s*Cancel\s*$/}).filter({visible:true}).last();if(await c.count())await c.click().catch(()=>{});await sleep(1200)}
 await closeModal();await sleep(800);
 await home();const mr=await col('In Communication',100);await sleep(600);
 await dbg('c5pre');
 await begin('c5');
 await p.evaluate(()=>localStorage.setItem('contact-details-sidebar-active-option-id','contact'));
 await at(cue('c5','contact'));
 await tapLoc(p.getByText('Maria Lopez – Google Ads form'));await waitDrawer();
 await p.locator('#record-details-new-ui').getByText('First name',{exact:true}).first().waitFor({state:'visible',timeout:8000}).catch(()=>console.log('contact fields not loaded'));await sleep(700);
 {const em=await box(p.locator('#record-details-new-ui').getByText('Phone',{exact:true}));
  const bot=em?Math.min(em.y+em.height+52,800):560;await ov('hl',{x:14,y:60,width:322,height:bot-60},'Phone · email · tags','above');}
 await dbg('c5a');
 await at(cue('c5','notes')-0.4);await ov('hl',null);await tab(318);await p.locator('#record-details-new-ui').getByText(/Called back/).first().waitFor({state:'visible',timeout:5000}).catch(()=>{});await ov('hl',{x:12,y:60,width:322,height:250},'A note after <b>every call</b>');
 await dbg('c5b');
 await at(cue('c5','tasks')-0.4);await ov('hl',null);await tab(278);await p.locator('#record-details-new-ui').getByText(/Send weekly service quote/).first().waitFor({state:'visible',timeout:5000}).catch(()=>{});await ov('hl',{x:12,y:60,width:322,height:250},'Tasks: <b>call-back reminders</b>');
 await dbg('c5c');
 await end('c5');

 // ---------- c6 conversations (Linda) + notifications
 await ov('hl',null);await closeModal();await sleep(600);
 await home();await col('Quote Sent',100);await sleep(500);
 for(let i=0;i<12&&!(await p.getByText('Linda Parker – website form').count());i++){await scrollBoard(290);await sleep(400)}
 await begin('c6');
 await at(cue('c6','convs'));
 await tapLoc(p.getByText('Linda Parker – website form'));await waitDrawer();await tab(118);
 await ov('hl',{x:12,y:60,width:322,height:860},'Every text and call, <b>in one thread</b>');
 await dbg('c6a');
 await at(cue('c6','reply')-0.3);
 {const inp=p.locator('input[placeholder="Type a message"]').filter({visible:true}).last();const bb=await box(inp);
  if(bb){await move(bb.x+60,bb.y+bb.height/2,600);await ov('hl',{x:24,y:bb.y-14,width:300,height:bb.height+28},'Reply right from your phone','above');}}
 await dbg('c6b');
 await at(cue('c6','notif')-0.4);
 // clear the typed (never sent) text, then close
 await ov('hl',null);await closeModal();await sleep(500);
 {const bell=await box(p.locator('[aria-label="Notifications"],[title="Notifications"],#notification-bell, .notification-bell').filter({visible:true}));
  const r=bell?pad(bell,4):{x:296,y:6,width:40,height:40};await move(r.x+r.width/2,r.y+r.height/2,600);await ov('hl',r,'Turn on <b>notifications</b> in the app');}
 await dbg('c6c');
 await end('c6');

 // ---------- c7 keep in mind
 await ov('hl',null);await ov('curShow',0);
 const items=[['🚫','Don\'t move old customers into <b>New Lead, No Response or Quote Sent</b>','They\'d get lead texts.'],
  ['🗂️','Don\'t delete a lead: move it to <b>Lost</b> or <b>Spam</b>','Keeps the history and reports right.'],
  ['💬','A reply <b>stops the follow-ups</b> on its own','Nothing to do on your side.'],
  ['🙋','Questions? <b>Just message us</b>','We\'re happy to help.']];
 const careful=`${FONT}<div style="position:absolute;inset:0;background:rgba(15,26,38,.55);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center">
  <style>.it{opacity:0;transform:translateX(-14px);transition:all .6s cubic-bezier(.2,.7,.2,1)}.it.on{opacity:1;transform:none}</style>
  <div style="width:350px;background:#fff;border-radius:15px;padding:26px 24px;box-shadow:0 30px 80px rgba(0,0,0,.35)">
   <div style="font:600 28px Jost,sans-serif;color:#1C1678;margin-bottom:12px">Keep in mind</div>
   ${items.map((it,i)=>`<div class="it" id="it${i}" style="display:flex;gap:12px;align-items:flex-start;padding:13px 0;border-top:${i?'1px solid #DCE6F0':'none'}">
    <div style="font-size:24px;line-height:28px">${it[0]}</div><div><div style="font:500 16px/1.35 Inter,sans-serif;color:#0F1A26">${it[1].replace(/<b>/g,'<b style="color:#1A56DB;font-weight:600">')}</div>
    <div style="font:400 14px Inter,sans-serif;color:#3F444B;margin-top:3px">${it[2]}</div></div></div>`).join('')}
  </div></div>`;
 await home();await ov('card',careful);await sleep(800);
 await begin('c7');
 for(const [i,k] of ['b1','b2','b3','b4'].entries()){await at(cue('c7',k));await p.evaluate(i=>document.getElementById('it'+i).classList.add('on'),i)}
 await end('c7');

 // ---------- outro
 const outro=`${FONT}<div style="position:absolute;inset:0;background:linear-gradient(160deg,#1A56DB 0%,#1C1678 100%);display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff;text-align:center;padding:0 24px">
  <style>@keyframes up{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}.a{opacity:0;animation:up .9s cubic-bezier(.2,.7,.2,1) forwards}</style>
  <img src="${LOGO}" class="a" style="width:190px;animation-delay:.1s">
  <div class="a" style="font:600 32px/1.15 Jost,sans-serif;margin-top:28px;animation-delay:.5s">Questions?<br>Just message us.</div>
  <div class="a" style="font:500 17px Inter,sans-serif;margin-top:12px;color:#cfe0ff;animation-delay:.9s">We're happy to help.</div></div>`;
 await ov('card',outro);await sleep(300);
 t0=Date.now()/1000;marks.push({id:'outro',t0,dur:4.5});await sleep(4800);

 await cdp.send('Page.stopScreencast');await sleep(500);
 fs.writeFileSync('frames.json',JSON.stringify({frames,marks},null,0));
 console.log('frames',frames.length,'marks',marks.map(m=>m.id+':'+m.dur.toFixed(1)).join(' '));
 await b.close();
})().catch(e=>{console.error('ERR',e.stack.slice(0,800));process.exit(1)});
