// Prints the HTTP status of each URL as a real browser sees it (Cloudflare's "Just a moment" challenge answers 403 to
// requests/curl/WebFetch on sites.ludicrous.cloud, even when the page is live; South OC 21/12).
const {chromium} = require('playwright');
(async () => {
  const b = await chromium.launch({args: ['--disable-blink-features=AutomationControlled']});
  const p = await (await b.newContext({userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'})).newPage();
  for (const u of process.argv.slice(2)) {
    let code = 0;
    try {
      const r = await p.goto(u, {waitUntil: 'domcontentloaded', timeout: 40000});
      await p.waitForTimeout(12000);  // challenge reloads the page
      const t = await p.title();
      code = /404|not found/i.test(t) ? 404 : (/just a moment/i.test(t) ? 403 : (r ? r.status() : 0));
      if (code === 403 && !/just a moment/i.test(t)) code = 200;  // challenge solved: first response was the 403
    } catch (e) { code = 0; }
    console.log(code + ' ' + u);
  }
  await b.close();
})();
