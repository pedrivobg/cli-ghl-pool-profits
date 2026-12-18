// Records the CRM walkthrough scenes as crisp screencast frames, timed to the narration (timing.json).
const {chromium}=require('playwright');const fs=require('fs');
const L='hmzX5j1dPhOQKX2dH4kf';const B='https://app.poolprofits.com/v2/location/'+L;
const TM=Object.fromEntries(JSON.parse(fs.readFileSync('timing.json')).map(c=>[c.id,c]));
const LEAD=0.5, TAIL=0.7;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const b64=f=>'data:image/png;base64,'+fs.readFileSync(f).toString('base64');
const FONT=`<link href="https://fonts.googleapis.com/css2?family=Jost:wght@500;600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">`;
fs.mkdirSync('frames',{recursive:true});

(async()=>{
 const b=await chromium.launch();
 const LOGIN=b64('login.png'), LOGO=b64('logo_w.png');

 const ctx=await b.newContext({storageState:'state_demo.json',viewport:{width:1600,height:900},deviceScaleFactor:1.2});
 await ctx.addInitScript({content:fs.readFileSync('overlay.js','utf8')});
 const p=await ctx.newPage();
 const go=async u=>{await p.goto(B+u,{waitUntil:'domcontentloaded',timeout:90000});await p.waitForTimeout(11000);
   await p.getByText('Not now',{exact:true}).click({timeout:1500}).catch(()=>{});
   await p.evaluate(()=>window.__ov.ensure());};
 const ov=(fn,...a)=>p.evaluate(([fn,a])=>window.__ov[fn](...a),[fn,a]);
 let cx=800,cy=450;
 const move=async(x,y,ms=900)=>{await ov('cur',x,y,ms);const steps=Math.max(2,Math.round(ms/30));
   for(let i=1;i<=steps;i++){await p.mouse.move(cx+(x-cx)*i/steps,cy+(y-cy)*i/steps);await sleep(ms/steps)}cx=x;cy=y;};
 const click=async(x,y)=>{await move(x,y,700);await ov('rip',x,y);await p.mouse.click(x,y);await sleep(300)};
 const box=async(loc)=>{const bb=await loc.first().boundingBox();return bb};
 const union=(...bs)=>{bs=bs.filter(Boolean);const x=Math.min(...bs.map(b=>b.x)),y=Math.min(...bs.map(b=>b.y));
   return {x,y,width:Math.max(...bs.map(b=>b.x+b.width))-x,height:Math.max(...bs.map(b=>b.y+b.height))-y}};
 const clip=b=>{if(!b||!isFinite(b.x))return null;const x0=Math.max(244,b.x),x1=Math.min(1590,b.x+b.width);return {x:x0,y:b.y,width:x1-x0,height:b.height}};
 const colHead=name=>p.locator('div,span').filter({hasText:new RegExp('^\\W*'+name.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'$')}).last();
 const scroller=()=>colHead('New Lead').evaluate(e=>{let x=e;while(x&&!(x.scrollWidth>x.clientWidth+20&&/(auto|scroll)/.test(getComputedStyle(x).overflowX)))x=x.parentElement;
   if(x)x.setAttribute('data-board','1');return !!x}).catch(()=>false);
 const find=async name=>{for(let i=0;i<10;i++){const l=colHead(name);if(await l.count())return l;
   await p.evaluate(()=>{const s=document.querySelector('[data-board]');if(s)s.scrollBy({left:650,behavior:'smooth'})});await sleep(650)}return null};
 const col=async(name,h=230)=>{const l=await find(name);if(!l)return null;await l.evaluate(e=>e.scrollIntoView({behavior:'smooth',inline:'center',block:'nearest'})).catch(()=>{});
   await sleep(900);const bb=await l.boundingBox();if(!bb)return null;return {x:bb.x-12,y:bb.y-14,width:300,height:h}};
 const colRect=async name=>{const l=colHead(name);if(!(await l.count()))return null;const bb=await l.boundingBox();return bb?{x:bb.x-12,y:bb.y-14,width:300,height:230}:null};
 const home=async()=>{await scroller();await p.evaluate(()=>{const s=document.querySelector('[data-board]');if(s)s.scrollTo({left:0})});await sleep(800)};

 // screencast
 const cdp=await ctx.newCDPSession(p);const frames=[];let n=0;
 cdp.on('Page.screencastFrame',async f=>{n++;const fn=`frames/f${String(n).padStart(6,'0')}.jpg`;fs.writeFileSync(fn,Buffer.from(f.data,'base64'));
   frames.push({f:fn,t:f.metadata.timestamp});cdp.send('Page.screencastFrameAck',{sessionId:f.sessionId}).catch(()=>{});});
 const marks=[];let t0=0;
 const begin=async id=>{await sleep(400);t0=Date.now()/1000;marks.push({id,t0,dur:TM[id].dur+LEAD+TAIL});
   // nudge a frame so the segment has a fresh first frame
   await p.evaluate(()=>{const c=document.getElementById('__ov');c.style.opacity=.999;requestAnimationFrame(()=>c.style.opacity=1)});};
 const at=async s=>{const w=(t0+LEAD+s)*1000-Date.now();if(w>0)await sleep(w)};
 const cue=(id,k)=>TM[id].cues[k]||0;
 const end=async id=>{await at(TM[id].dur+TAIL-0.05)};

 await go('/opportunities/list');
 await cdp.send('Page.startScreencast',{format:'jpeg',quality:92,maxWidth:1920,maxHeight:1080,everyNthFrame:1});
 await ov('cur',800,450,0);await scroller();

 // ---------- c0 intro
 const intro=`${FONT}<div style="position:absolute;inset:0;background:linear-gradient(135deg,#1A56DB 0%,#1C1678 100%);display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff">
  <style>@keyframes up{from{opacity:0;transform:translateY(24px)}to{opacity:1;transform:none}}.a{opacity:0;animation:up .9s cubic-bezier(.2,.7,.2,1) forwards}</style>
  <img src="${LOGO}" class="a" style="width:300px;animation-delay:.2s">
  <div class="a" style="font:600 64px Jost,sans-serif;margin-top:34px;letter-spacing:-.5px;animation-delay:.7s">Managing your leads</div>
  <div class="a" style="font:500 30px Inter,sans-serif;margin-top:10px;opacity:.9;animation-delay:1.1s;color:#cfe0ff">in the Pool Profits CRM</div>
  <div class="a" style="display:flex;gap:14px;margin-top:46px;animation-delay:1.8s">
   ${['Where leads land','Moving them through the pipeline','What sends messages for you'].map(t=>`<span style="font:500 19px Inter,sans-serif;padding:10px 18px;border-radius:999px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.25)">${t}</span>`).join('')}
  </div></div>`;
 await ov('card',intro);await sleep(700);
 await begin('c0');await end('c0');

 // ---------- c1 where leads live
 const login=`${FONT}<div style="position:absolute;inset:0;background:#EEF4FA;display:flex;align-items:center;justify-content:center">
  <div style="width:1180px;border-radius:15px;overflow:hidden;box-shadow:0 30px 70px rgba(15,26,38,.25);background:#fff">
   <div style="height:46px;background:#F6F9FC;border-bottom:1px solid #DCE6F0;display:flex;align-items:center;gap:8px;padding:0 16px">
    <i style="width:12px;height:12px;border-radius:50%;background:#ff5f57"></i><i style="width:12px;height:12px;border-radius:50%;background:#febc2e"></i><i style="width:12px;height:12px;border-radius:50%;background:#28c840"></i>
    <div style="margin-left:18px;flex:1;height:28px;border-radius:7px;background:#fff;border:1px solid #DCE6F0;font:500 15px Inter,sans-serif;color:#3F444B;display:flex;align-items:center;padding-left:12px">🔒 app.poolprofits.com</div></div>
   <img src="${LOGIN}" style="width:100%;display:block"></div>
  <div style="position:absolute;right:70px;bottom:70px;background:#0b1f4b;color:#fff;font:600 18px Inter,sans-serif;padding:14px 20px;border-radius:12px;box-shadow:0 10px 30px rgba(0,0,0,.25)">📱 Pool Profits app: same login</div></div>`;
 await ov('card',login);await ov('chip','1. Where leads live');await sleep(800);
 await begin('c1');
 await at(cue('c1','opps'));await ov('card',null);await ov('curShow',1);
 const sideOpp=await box(p.locator('a',{hasText:'Opportunities'}).first());
 await ov('cur',sideOpp.x+60,sideOpp.y+sideOpp.height/2,1000);await ov('hl',sideOpp,null);
 await at(cue('c1','opps')+2.2);const pipe=await box(p.getByText('Pool Leads',{exact:true}));
 await ov('cur',pipe.x+pipe.width/2,pipe.y+pipe.height/2,900);await ov('hl',{x:pipe.x-6,y:pipe.y-6,width:250,height:pipe.height+12},'Pipeline: <b>Pool Leads</b>');
 await at(cue('c1','newlead'));const nl=await colRect('New Lead');await ov('hl',nl,'Every new lead lands here <b>automatically</b>');
 await at(cue('c1','card'));const sc=await box(p.getByText('Sarah Mitchell – inbound call'));
 await ov('cur',sc.x+sc.width/2,sc.y+40,900);await ov('hl',{x:sc.x-10,y:sc.y-16,width:300,height:120},'Name · phone · source (<b>inbound call</b>)');
 await end('c1');

 // ---------- c2 stages
 await ov('hl',null);for(let i=0;i<8;i++){await p.evaluate(()=>{const s=document.querySelector('[data-board]');if(s)s.scrollBy({left:700})});await sleep(700)}await home();await sleep(1500);
 await ov('chip','2. The stages');
 await begin('c2');
 const st=[['s_new','New Lead','Missed call: <b>"sorry we missed your call"</b> text already sent'],
  ['s_nr','No Response - Follow Up','Sends <b>3 texts over ~5 days</b>, then Lost · a reply stops them'],
  ['s_ic','In Communication','<b>Nothing is sent</b>'],['s_sch','Scheduled','<b>Nothing is sent</b>'],
  ['s_qs','Quote Sent','Sends <b>2 follow-up texts</b>'],['s_ns','No Show','Sends <b>2 texts to reschedule</b>']];
 for(const [k,name,lab] of st){await at(cue('c2',k)-0.6);const r=await col(name);if(r){await ov('hl',r,lab);await ov('cur',r.x+150,r.y+170,600)}}
 await at(cue('c2','s_won')-0.8);
 {const a=await col('Won - Weekly Pool Service');const c=await colRect('Won - Pool Construction or Remodeling');
  if(a&&c)await ov('hl',clip(union(a,c)),'Weekly: <b>welcome email</b> · all Won: <b>review request</b> later');}
 await at(cue('c2','s_rest')-0.8);
 {await col('Lost');const a=await colRect('Recurring Customer')||await colRect('Current Customer');const c=await colRect('Spam');const all=clip(union(a,c));
  if(all)await ov('hl',all,'Lost: <b>feedback email after 2 days</b> · Spam: no more texts');}
 await end('c2');

 // ---------- c3 moving a card
 await ov('hl',null);await ov('chip','3. Moving a card');
 await home();
 await begin('c3');
 await at(cue('c3','drag'));
 {const s=await box(p.getByText('Sarah Mitchell – inbound call'));const tgt=await colRect('In Communication');
  const sx=s.x+s.width/2,sy=s.y+10;await move(sx,sy,900);await ov('hl',{x:s.x-10,y:s.y-16,width:300,height:120},'Drag the card…');
  await p.mouse.down();await sleep(250);await ov('hl',null);
  const tx=tgt.x+150,ty=tgt.y+230;const steps=24;
  for(let i=1;i<=steps;i++){const x=sx+(tx-sx)*i/steps,y=sy+(ty-sy)*i/steps;await p.mouse.move(x,y);await ov('cur',x,y,60);await sleep(20)}
  cx=tx;cy=ty;await sleep(300);await p.mouse.up();await sleep(900);}
 await at(cue('c3','drop'));
 {const tgt=await colRect('In Communication');if(tgt){tgt.height=360;await ov('hl',tgt,'…to the next stage. <b>The stage triggers the follow-ups.</b>')}}
 await end('c3');

 // ---------- c4 won and lost
 await ov('hl',null);await ov('chip','4. Won and Lost');
 await begin('c4');
 await at(cue('c4','open'));
 {const a=await col('Won - Weekly Pool Service');const c=await colRect('Won - Pool Construction or Remodeling');if(a&&c)await ov('hl',clip(union(a,c)),'Closed the deal? Pick the <b>right Won stage</b>');}
 await at(cue('c4','stages')+1.5);
 {const a=await colRect('Won - Weekly Pool Service');const c=await colRect('Won - Pool Construction or Remodeling');if(a&&c)await ov('hl',clip(union(a,c)),'It decides the <b>welcome</b> and the <b>review timing</b>');}
 await at(cue('c4','lost')-0.6);
 {await col('Spam');const a=await colRect('Not Qualified Stage');const c=await colRect('Spam');const all=clip(union(a,c));
  if(all)await ov('hl',all,'Not a fit: <b>Lost / Not Qualified</b> · Spam: <b>Spam</b>');}
 await end('c4');

 // ---------- c5 contact details
 await ov('hl',null);await ov('chip','5. Contact details and notes');
 await go('/contacts/detail/sVnfyBCTnZAVotu6KmkO');await move(700,300,300);
 await begin('c5');
 await at(cue('c5','contact'));await ov('hl',{x:256,y:150,width:288,height:720},'Phone · email · address · tags');
 await at(cue('c5','notes')-1.5);await click(1573,244);await sleep(900);await ov('hl',{x:1203,y:110,width:345,height:150},'A note after <b>every call</b>');
 await at(cue('c5','tasks')-1.5);await click(1573,204);await sleep(900);await ov('hl',{x:1203,y:110,width:345,height:130},'Tasks: <b>call-back reminders</b>');
 await end('c5');

 // ---------- c6 conversations
 await ov('hl',null);await ov('chip','6. Calls, texts and activity');
 await go('/conversations/conversations/yopaby5BGqTTERhds3PU');
 await p.evaluate(()=>{for(const e of document.querySelectorAll('*')){if(e.children.length<3&&/^\s*Try again\s*$/.test(e.innerText||''))e.style.visibility='hidden'}
   for(const e of document.querySelectorAll('[class*="error"],[class*="failed"],[class*="warning"]'))if(e.getBoundingClientRect().width<40)e.style.visibility='hidden'});
 await move(900,400,300);
 await begin('c6');
 await at(cue('c6','convs'));await ov('hl',{x:592,y:110,width:620,height:760},'Every text and call with the lead, <b>in one thread</b>');
 await at(cue('c6','convs')+5.5);await ov('hl',{x:285,y:100,width:300,height:780},'Reply from the computer or the <b>Pool Profits app</b>');
 await at(cue('c6','notif'));{const bell=await box(p.locator('[aria-label="Notifications"],[title="Notifications"]'));
  const r=bell?{x:bell.x-4,y:bell.y-4,width:bell.width+8,height:bell.height+8}:{x:1505,y:8,width:34,height:34};
  await move(r.x+r.width/2,r.y+r.height/2,800);await ov('hl',r,'Turn on <b>notifications</b> in the app');}
 await end('c6');

 // ---------- c7 careful list
 await ov('hl',null);await ov('chip',null);await ov('curShow',0);
 const items=[['🚫','Don\'t drag old customers into <b>New Lead, No Response or Quote Sent</b>','They would get lead texts.'],
  ['🗂️','Don\'t delete a lead: move it to <b>Lost</b> or <b>Spam</b>','Keeps the history and your reports right.'],
  ['💬','When a lead replies, the follow-up texts <b>stop on their own</b>','Nothing to do on your side.'],
  ['🙋','Questions? <b>Just message us</b>','We\'re happy to help.']];
 const careful=`${FONT}<div style="position:absolute;inset:0;background:rgba(15,26,38,.55);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center">
  <style>.it{opacity:0;transform:translateX(-18px);transition:all .6s cubic-bezier(.2,.7,.2,1)}.it.on{opacity:1;transform:none}</style>
  <div style="width:1060px;background:#fff;border-radius:15px;padding:44px 52px;box-shadow:0 30px 80px rgba(0,0,0,.35)">
   <div style="font:600 40px Jost,sans-serif;color:#1C1678;margin-bottom:26px">Be careful with</div>
   ${items.map((it,i)=>`<div class="it" id="it${i}" style="display:flex;gap:20px;align-items:flex-start;padding:16px 0;border-top:${i?'1px solid #DCE6F0':'none'}">
    <div style="font-size:34px;line-height:40px">${it[0]}</div><div><div style="font:500 24px Inter,sans-serif;color:#0F1A26">${it[1].replace(/<b>/g,'<b style="color:#1A56DB;font-weight:600">')}</div>
    <div style="font:400 19px Inter,sans-serif;color:#3F444B;margin-top:4px">${it[2]}</div></div></div>`).join('')}
  </div></div>`;
 await go('/opportunities/list');await ov('curShow',0);
 await ov('card',careful);await sleep(800);
 await begin('c7');
 for(const [i,k] of ['b1','b2','b3','b4'].entries()){await at(cue('c7',k));await p.evaluate(i=>document.getElementById('it'+i).classList.add('on'),i)}
 await end('c7');

 // ---------- outro (silent end card)
 const outro=`${FONT}<div style="position:absolute;inset:0;background:linear-gradient(135deg,#1A56DB 0%,#1C1678 100%);display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff">
  <style>@keyframes up{from{opacity:0;transform:translateY(20px)}to{opacity:1;transform:none}}.a{opacity:0;animation:up .9s cubic-bezier(.2,.7,.2,1) forwards}</style>
  <img src="${LOGO}" class="a" style="width:260px;animation-delay:.1s">
  <div class="a" style="font:600 46px Jost,sans-serif;margin-top:30px;animation-delay:.5s">Questions? Just message us.</div>
  <div class="a" style="font:500 24px Inter,sans-serif;margin-top:12px;color:#cfe0ff;animation-delay:.9s">We're happy to help.</div></div>`;
 await ov('card',outro);await sleep(300);
 t0=Date.now()/1000;marks.push({id:'outro',t0,dur:4.5});await sleep(4800);

 await cdp.send('Page.stopScreencast');await sleep(500);
 fs.writeFileSync('frames.json',JSON.stringify({frames,marks},null,0));
 console.log('frames',frames.length,'marks',marks.map(m=>m.id+':'+m.dur.toFixed(1)).join(' '));
 await ctx.storageState({path:'state_demo.json'});await b.close();
})().catch(e=>{console.error('ERR',e.stack.slice(0,800));process.exit(1)});
