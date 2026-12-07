// Scan client websites: which pages carry a CRM (Pool Profits / GHL) form and which carry another form.
// node scripts/pp_site_forms_scan.js <in.json [{slug,name,url}]> <out.json>      (read-only, public pages)
const { chromium } = require('playwright');
const fs = require('fs');
const [,, inp, outp] = process.argv;
const sites = JSON.parse(fs.readFileSync(inp));
const KEY = /contact|quote|estimate|free|get-started|request|schedule|book|service-request|sign-up|signup/i;
const OTHER = [['wpcf7','Contact Form 7'],['wpforms','WPForms'],['gform_','Gravity Forms'],['elementor-form','Elementor'],
  ['nf-form','Ninja Forms'],['fluentform','Fluent Forms'],['frm_form','Formidable'],['jotform','JotForm'],['hsforms','HubSpot'],
  ['typeform','Typeform'],['wixstatic.com','Wix'],['wix-forms','Wix'],['squarespace','Squarespace'],['forminator','Forminator'],
  ['housecallpro','Housecall Pro'],['jobber','Jobber'],['getskimmer','Skimmer'],['skimmer.app','Skimmer'],['servicetitan','ServiceTitan'],
  ['godaddy','GoDaddy'],['weebly','Weebly'],['duda','Duda'],['formspree','Formspree'],['webflow','Webflow']];
async function scan(page, url) {
  const r = { url, ghl: [], other: [], htmlForms: 0, ghlSite: false, err: null };
  try {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await page.waitForTimeout(6000);
    const d = await page.evaluate(() => {
      const srcs = [...document.querySelectorAll('iframe,script')].map(e => e.src || e.getAttribute('data-src') || '').filter(Boolean);
      const forms = [...document.querySelectorAll('form')].filter(f => f.querySelector('input[type=email],input[type=tel],input[name*=phone i],input[name*=email i],textarea'));
      const fdet = forms.map(f => [f.id, (f.className || '').toString().slice(0, 60), (f.getAttribute('action') || '').slice(0, 80),
        f.querySelectorAll('input,textarea,select').length].join(' | '));
      const frames = [...document.querySelectorAll('iframe')].map(e => e.src || e.getAttribute('data-src') || e.getAttribute('data-lazy-src') || '').filter(Boolean);
      return { srcs, nforms: forms.length, fdet, frames, html: document.documentElement.outerHTML.slice(0, 600000),
        links: [...document.querySelectorAll('a[href]')].map(a => a.href), final: location.href };
    });
    r.final = d.final;
    const ghlRe = /(widget\/(form|survey|booking)\/|form_embed\.js|leadconnectorhq\.com|msgsndr\.com|link\.poolprofits\.com|api\.leadconnectorhq)/i;
    r.ghl = [...new Set(d.srcs.filter(s => ghlRe.test(s)).map(s => s.replace(/\?.*$/, '')))].slice(0, 6);
    r.ghlSite = /msgsndr\.com|leadconnectorhq|hl-app|funnel-builder|stcdn\.leadconnectorhq/i.test(d.html);
    if (r.ghlSite && /class="[^"]*(form-builder|c-form)|hl_form|ghl-form/i.test(d.html)) r.ghl.push('native form on CRM-built page');
    const low = d.html.toLowerCase();
    r.other = [...new Set(OTHER.filter(([k]) => low.includes(k)).map(([, n]) => n))];
    r.htmlForms = d.nforms;
    r.forms = d.fdet;
    r.frames = [...new Set(d.frames.map(x => x.replace(/\?.*$/, '')))].filter(x => !/youtube|google\.com\/maps|vimeo|facebook|recaptcha|googletagmanager/i.test(x)).slice(0, 6);
    r.links = d.links;
  } catch (e) { r.err = String(e).slice(0, 120); }
  return r;
}
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36' });
  const res = [];
  for (const s of sites) {
    const page = await ctx.newPage();
    const home = await scan(page, s.url);
    const pages = [home];
    if (!home.err) {
      let host; try { host = new URL(home.final || s.url).hostname.replace(/^www\./, ''); } catch { host = ''; }
      const cand = [...new Set((home.links || []).filter(h => { try { const u = new URL(h); return u.hostname.replace(/^www\./, '') === host && KEY.test(u.pathname); } catch { return false; } }).map(h => h.split('#')[0]))].slice(0, 4);
      for (const c of cand) pages.push(await scan(page, c));
    }
    for (const p of pages) delete p.links;
    res.push({ ...s, pages });
    console.log(s.slug, pages.map(p => `${p.url} ghl=${p.ghl.length} other=${p.other.join('/')} forms=${p.htmlForms}${p.err ? ' ERR' : ''}`).join(' || '));
    await page.close();
    fs.writeFileSync(outp, JSON.stringify(res, null, 1));
  }
  await b.close();
})();
