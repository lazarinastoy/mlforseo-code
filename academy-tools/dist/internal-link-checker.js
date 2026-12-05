
/* ===========================================================================================
   The analysis core. It is self-contained on purpose: the bookmarklet and the console snippet
   embed this exact function (via toString), so the tool and the snippet classify links the same
   way. rawDoc = the HTML the server sent, parsed without running scripts; liveDoc = the page
   after JavaScript (the live document, or pasted rendered HTML).
   =========================================================================================== */
function mlfsLinkCore(rawDoc, liveDoc, pageUrl, opts){
  opts = opts || {};
  const SKIP = "mlfs-ilc-overlay";
  const NAV_JS = /(location|window\.open|navigate|router\.push|goto|href)/i;
  const NON_PAGE = /^(mailto|tel|sms|callto|fax|data|blob|about|file|ftp|whatsapp|skype|viber|intent):/i;
  const norm = s => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  const bare = h => String(h || "").toLowerCase().replace(/^www\./, "");
  const site = h => { const p = bare(h).split("."); return p.slice(p.length > 2 && p[p.length-2].length <= 3 && p[p.length-1].length === 2 ? -3 : -2).join("."); };

  function detectUrl(doc){
    if (!doc || !doc.querySelector) return "";
    const c = doc.querySelector('link[rel~="canonical"][href]') || doc.querySelector('meta[property="og:url"][content]');
    return c ? (c.getAttribute("href") || c.getAttribute("content") || "") : "";
  }
  let page = null;
  for (const cand of [pageUrl, detectUrl(rawDoc), detectUrl(liveDoc)]){
    try { if (cand){ const u = new URL(cand); if (/^https?:$/.test(u.protocol)){ page = u; break; } } } catch(e){}
  }
  const pageBase = page ? page.href : "https://page.invalid/";
  const pageNoHash = pageBase.split("#")[0];

  function resolve(href, base){
    try { const u = new URL(href, base); return /^https?:$/.test(u.protocol) ? u : null; } catch(e){ return null; }
  }
  function isInternal(u){
    if (!u) return true;                 // a pseudo-link with no URL: assume it's your own navigation
    const h = bare(u.hostname), p = page ? bare(page.hostname) : "page.invalid";
    return h === p || (!!opts.subdomains && site(h) === site(p));
  }
  function baseFor(doc){
    const b = doc.querySelector("base[href]");
    try { return b ? new URL(b.getAttribute("href"), pageBase).href : pageBase; } catch(e){ return pageBase; }
  }
  // An article's own header or footer is part of the content, not the page header or footer.
  const inContent = n => !!(n.parentElement && n.parentElement.closest("article, main, aside, [role=main]"));
  const HINTS = [
    ["nav", /(^|[\s_-])(nav|navbar|navigation|menu|breadcrumbs?)([\s_-]|$)/],
    ["header", /(^|[\s_-])(header|masthead|topbar)([\s_-]|$)/],
    ["footer", /(^|[\s_-])(footer|colophon)([\s_-]|$)/],
    ["aside", /(^|[\s_-])(sidebar|aside|widget-area)([\s_-]|$)/],
    ["content", /(^|[\s_-])(content|entry|article|post-body)([\s_-]|$)/]
  ];
  // Where on the page: the nearest landmark element, or a class/id hint when the theme has no landmarks.
  function where(el){
    for (let n = el; n && n.nodeType === 1; n = n.parentElement){
      const tag = n.localName, role = (n.getAttribute("role") || "").toLowerCase();
      let hit = "";
      if (tag === "noscript") return "noscript";
      if (tag === "nav" || role === "navigation") hit = "nav";
      else if (tag === "header" || role === "banner") hit = "header";
      else if (tag === "footer" || role === "contentinfo") hit = "footer";
      else if (tag === "aside" || role === "complementary") hit = "aside";
      else if (tag === "main" || tag === "article" || role === "main") hit = "content";
      else if (n !== el){
        const h = ((n.id || "") + " " + (typeof n.className === "string" ? n.className : "")).toLowerCase();
        for (const pair of HINTS){ if (pair[1].test(h)){ hit = pair[0]; break; } }
      }
      if ((hit === "header" || hit === "footer") && inContent(n)) hit = "";
      if (hit) return hit;
    }
    return "body";
  }
  function anchorText(el){
    let t = norm(el.textContent);
    if (!t){ const img = el.querySelector("img[alt]"); if (img) t = norm(img.getAttribute("alt")); }
    if (!t) t = norm(el.getAttribute("aria-label") || el.getAttribute("title") || "");
    return t.length > 140 ? t.slice(0, 137) + "..." : t;
  }
  const quoted = s => { const m = String(s || "").match(/['"]([^'"]*\/[^'"]*)['"]/); return m ? m[1] : ""; };

  function collect(doc, side){
    const out = []; let skipped = 0;
    if (!doc || !doc.querySelectorAll) return {out, skipped};
    const base = baseFor(doc);
    const root = doc.body || doc.documentElement;
    if (!root) return {out, skipped};
    function push(el, href, target, crawl, issue){
      const u = target && typeof target === "object" ? target : (target ? resolve(target, base) : null);
      let url = u ? u.href : "";
      if (u && crawl !== "jump") url = url.split("#")[0];
      const rel = norm(el.getAttribute("rel")).toLowerCase().split(" ")
        .filter(r => r === "nofollow" || r === "ugc" || r === "sponsored").join(" ");
      out.push({url, href: href == null ? "" : String(href), anchor: anchorText(el), where: where(el),
                crawl, issue, rel, internal: isInternal(u), tag: el.localName});
    }
    const SEL = "a, area, [onclick], [data-href], [routerlink], [ng-reflect-router-link], span[href], div[href], li[href], button[href]";
    root.querySelectorAll(SEL).forEach(el => {
      if (el.closest("#" + SKIP)) return;
      if (el.namespaceURI && el.namespaceURI !== "http://www.w3.org/1999/xhtml") return;
      if (side === "rendered" && el.closest("noscript")) return;
      const tag = el.localName, attr = n => el.getAttribute(n);
      const alt = attr("routerlink") || attr("ng-reflect-router-link") || attr("data-href") || attr("data-route") || quoted(attr("onclick"));
      if (tag === "a" || tag === "area"){
        const href = attr("href");
        if (href === null){
          if (!norm(el.textContent) && !el.querySelector("img") && !alt && !attr("onclick")) return;   // a named anchor
          push(el, "", alt, "no", "<a> without an href");
          return;
        }
        const h = href.trim();
        if (/^javascript:/i.test(h)){ push(el, h, alt || quoted(h), "no", "javascript: link"); return; }
        if (h === ""){ push(el, h, pageNoHash, "jump", "Empty href (points to this page)"); return; }
        if (h === "#" || /^#[!\/]/.test(h)){ push(el, h, alt, "no", h === "#" ? 'href="#" only' : "Hash route (#/ or #!)"); return; }
        if (h[0] === "#"){ push(el, h, pageNoHash + h, "jump", "Same-page jump"); return; }
        if (NON_PAGE.test(h)){ skipped++; return; }
        const u = resolve(h, base);
        if (!u){
          if (/^[a-z][a-z0-9+.-]*:/i.test(h)){ skipped++; return; }
          push(el, h, null, "no", "The href isn't a usable URL"); return;
        }
        if (u.hash && u.href.split("#")[0] === pageNoHash){ push(el, h, u, "jump", "Same-page jump"); return; }
        push(el, h, u, "yes", "");
        return;
      }
      // Not an <a>: onclick navigation, data-href, router attributes, or an href on a non-link element.
      if (el.closest("a[href]") || el.querySelector("a[href]")) return;   // a real link is already there
      const oc = attr("onclick");
      const target = attr("href") || alt;
      if (!target) return;
      if (oc && !NAV_JS.test(oc) && !attr("href") && !attr("data-href") && !attr("routerlink")) return;
      push(el, target, target, "no",
           oc ? "onclick only, no <a href>" : "No <a> element (" + (attr("href") ? "href" : attr("data-href") ? "data-href" : "router link") + " on a <" + tag + ">)");
    });
    return {out, skipped};
  }

  const R = collect(rawDoc, "raw"), L = collect(liveDoc, "rendered");
  const low = s => s.toLowerCase();

  // Pass 1: the same link (state, target, anchor, landmark) on both sides.
  const groups = new Map();
  function add(list, side){
    for (const r of list){
      const k = [r.crawl, r.url || "-", low(r.anchor), r.where].join("|");
      let g = groups.get(k);
      if (!g){ g = {rec: r, rawRec: null, raw: 0, rendered: 0, how: ""}; groups.set(k, g); }
      g[side]++;
      if (side === "raw" && !g.rawRec) g.rawRec = r;
      if (side === "rendered") g.rec = r;
    }
  }
  add(R.out, "raw"); add(L.out, "rendered");
  let rows = [...groups.values()];

  // Pass 2 and 3: pair what's left. Same target and anchor in a different place = moved;
  // same anchor in the same place with a different target or state = changed by JavaScript.
  function pair(keyFn, how){
    const liveOnly = new Map();
    rows.filter(g => !g.raw && g.rendered).forEach(g => {
      const k = keyFn(g.rec); if (!k) return;
      if (!liveOnly.has(k)) liveOnly.set(k, []);
      liveOnly.get(k).push(g);
    });
    const drop = new Set();
    rows.filter(g => g.raw && !g.rendered).forEach(g => {
      const k = keyFn(g.rawRec || g.rec); const list = k && liveOnly.get(k);
      if (!list || !list.length) return;
      const m = list.shift();
      m.raw = g.raw; m.rawRec = g.rawRec || g.rec; m.how = how; drop.add(g);
    });
    rows = rows.filter(g => !drop.has(g));
  }
  pair(r => [r.crawl, r.url || "-", low(r.anchor)].join("|"), "moved");
  pair(r => r.anchor ? [low(r.anchor), r.where].join("|") : "", "changed");

  const rawUrls = new Set(R.out.filter(r => r.crawl === "yes").map(r => r.url));
  const W = {"nav":"nav", "header":"header", "content":"content", "aside":"aside", "footer":"footer", "body":"body", "noscript":"noscript"};
  rows = rows.map(g => {
    const r = g.rec, rr = g.rawRec || r;
    let status = g.raw && g.rendered ? "both" : g.rendered ? "js" : "raw";
    let crawl = g.rendered ? r.crawl : rr.crawl;
    let issue = g.rendered ? r.issue : rr.issue;
    const notes = [];
    const rawCrawl = g.raw ? rr.crawl : "";
    if (g.how === "moved") notes.push("In " + W[rr.where] + " in the raw HTML, in " + W[r.where] + " after JavaScript");
    if (g.how === "changed"){
      if (rr.crawl !== "yes" && r.crawl === "yes"){ status = "js"; notes.push("In the raw HTML without a usable href (" + rr.issue + "); JavaScript adds it"); }
      else if (rr.crawl === "yes" && r.crawl !== "yes"){ notes.push("JavaScript removes the working href that the raw HTML had"); }
      else if (rr.url !== r.url){ notes.push("JavaScript changes the URL; the raw HTML had " + (rr.url || rr.href || "no URL")); }
    }
    if (status === "js" && crawl === "yes") notes.push(rawUrls.has(r.url) ? "The URL is also linked elsewhere in the raw HTML" : "The raw HTML doesn't link to this URL anywhere");
    if (status === "raw") notes.push("Removed or replaced by JavaScript");
    if (r.rel) notes.push("rel=" + r.rel);
    return {url: r.url, href: r.href, anchor: r.anchor, where: r.where, inRaw: g.raw, inRendered: g.rendered,
            rawCrawlable: rawCrawl, status, crawlable: crawl, issue, note: notes.join(". "), rel: r.rel,
            internal: r.internal, urlInRaw: !!r.url && rawUrls.has(r.url)};
  });
  const RANK = {no: 0, yes: 1, jump: 2}, SR = {js: 0, raw: 1, both: 2}, WR = {nav: 0, header: 1, content: 2, aside: 3, footer: 4, body: 5, noscript: 6};
  rows.sort((a, b) => {
    const pa = a.crawlable === "no" ? 0 : a.status === "js" ? 1 : a.status === "raw" ? 2 : a.crawlable === "jump" ? 4 : 3;
    const pb = b.crawlable === "no" ? 0 : b.status === "js" ? 1 : b.status === "raw" ? 2 : b.crawlable === "jump" ? 4 : 3;
    return pa - pb || (WR[a.where] - WR[b.where]) || (SR[a.status] - SR[b.status]) || (RANK[a.crawlable] - RANK[b.crawlable]);
  });

  return {url: page ? page.href : "", urlGuessed: !pageUrl && !!page, rows,
          skipped: R.skipped + L.skipped, rawFound: R.out.length, renderedFound: L.out.length};
}

/* Counts and the plain-language verdict. Also embedded in the snippet. */
function mlfsLinkSummary(result, opts){
  opts = opts || {};
  const rows = result.rows.filter(r => r.internal || opts.external);
  const pl = (n, one, many) => n + " " + (n === 1 ? one : many);
  const s = {
    total: rows.filter(r => r.crawlable !== "jump").length,
    inRaw: rows.filter(r => r.inRaw && r.rawCrawlable === "yes").length,
    js: rows.filter(r => r.status === "js" && r.crawlable === "yes").length,
    jsNew: rows.filter(r => r.status === "js" && r.crawlable === "yes" && !r.urlInRaw).length,
    notCrawlable: rows.filter(r => r.crawlable === "no").length,
    gone: rows.filter(r => r.status === "raw").length,
    jumps: rows.filter(r => r.crawlable === "jump").length
  };
  const lines = []; let level = "good";
  if (s.notCrawlable){
    level = "crit";
    lines.push(pl(s.notCrawlable, "link", "links") + " can't be reliably followed by Google: " + (s.notCrawlable === 1 ? "it isn't" : "they aren't") + " an <a> element with a real href (onclick, javascript:, # or no href at all).");
  }
  if (s.js){
    if (level === "good") level = "warn";
    lines.push(pl(s.js, "internal link only exists", "internal links only exist") + " after JavaScript runs. Google can find " + (s.js === 1 ? "it" : "them") + " once it renders the page, but rendering can come later than the crawl and not every crawler runs JavaScript. " +
      (s.jsNew ? pl(s.jsNew, "of them points to a URL", "of them point to URLs") + " that the raw HTML doesn't link to at all." : "Each of those URLs is also linked somewhere in the raw HTML."));
  }
  if (s.gone){
    if (level === "good") level = "warn";
    lines.push(pl(s.gone, "link is", "links are") + " in the server HTML but gone after JavaScript runs. Google indexes the rendered page, so check that's intended.");
  }
  if (!lines.length) lines.push(s.total ? "Every internal link on this page is in the server HTML as a crawlable <a href>. Nothing here depends on JavaScript." : "No internal links were found on this page.");
  const headline = level === "good" ? "Your internal links are in the HTML" : level === "crit" ? "Fix the links Google can't follow first" : "Some links depend on JavaScript";
  return {stats: s, level, headline, lines};
}

/* The bookmarklet / console snippet. Runs on the user's own page: fetches location.href (same origin,
   so no CORS problem), compares it with the live DOM and shows a summary with a "Copy JSON" button.
   Self-contained: it receives the core and summary functions as arguments. */
async function mlfsSnippetMain(core, summary){
  const ID = "mlfs-ilc-overlay", TOOL = "https://academy.mlforseo.com/tools/internal-link-checker/";
  const old = document.getElementById(ID); if (old) old.remove();
  let text = "", status = 0, finalUrl = location.href;
  try {
    const res = await fetch(location.href, {cache: "no-store", credentials: "same-origin", headers: {"Accept": "text/html,application/xhtml+xml"}});
    status = res.status; finalUrl = res.url || location.href; text = await res.text();
  } catch (e){
    alert("MLforSEO link checker: this page couldn't download its own HTML (" + e.message + "). Use the paste mode in the tool instead.");
    return;
  }
  const rawDoc = new DOMParser().parseFromString(text, "text/html");
  const result = core(rawDoc, document, location.href.split("#")[0], {});
  result.source = "mlforseo-internal-link-checker"; result.v = 1;
  result.checked = new Date().toISOString(); result.httpStatus = status; result.title = document.title;
  if (finalUrl.split("#")[0] !== location.href.split("#")[0]) result.redirectedTo = finalUrl;
  window.mlfsLinkCheck = result;
  const sum = summary(result, {});
  try { console.table(result.rows.filter(r => r.internal).map(r => ({link: r.url || r.href, anchor: r.anchor, where: r.where, raw: r.inRaw, rendered: r.inRendered, crawlable: r.crawlable, issue: r.issue}))); } catch (e){}

  const el = (tag, css, txt) => { const n = document.createElement(tag); if (css) n.setAttribute("style", css); if (txt != null) n.textContent = txt; return n; };
  const host = el("div", "position:fixed;top:12px;right:12px;z-index:2147483647;");
  host.id = ID;
  const root = host.attachShadow ? host.attachShadow({mode: "open"}) : host;
  const C = {ink: "#1A0B32", muted: "#6B5F80", line: "#E4DDF0", accent: "#8448ef", good: "#2E8B6F", warn: "#D98324", crit: "#C4384F"};
  const box = el("div", "all:initial;display:block;box-sizing:border-box;width:min(420px,calc(100vw - 24px));max-height:80vh;overflow:auto;background:#fff;color:" + C.ink + ";font:14px/1.5 Inter,system-ui,-apple-system,'Segoe UI',sans-serif;border:1px solid " + C.line + ";border-top:4px solid " + C[sum.level === "good" ? "good" : sum.level === "crit" ? "crit" : "warn"] + ";border-radius:6px;box-shadow:0 12px 40px -12px rgba(26,11,50,.45);padding:16px 18px;");
  box.appendChild(el("div", "font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:" + C.muted + ";font-weight:600;", "MLforSEO internal link checker"));
  box.appendChild(el("div", "font-size:18px;font-weight:700;margin:4px 0 8px;", sum.headline));
  const grid = el("div", "display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-bottom:10px;");
  [["Internal links", sum.stats.total, C.accent], ["In the raw HTML", sum.stats.inRaw, C.good],
   ["Only after JavaScript", sum.stats.js, sum.stats.js ? C.warn : C.good], ["Not crawlable", sum.stats.notCrawlable, sum.stats.notCrawlable ? C.crit : C.good]].forEach(t => {
    const c = el("div", "border:1px solid " + C.line + ";border-top:3px solid " + t[2] + ";border-radius:4px;padding:8px 10px;");
    c.appendChild(el("div", "font-size:11px;color:" + C.muted + ";font-weight:600;text-transform:uppercase;letter-spacing:.04em;", t[0]));
    c.appendChild(el("div", "font-size:22px;font-weight:800;", String(t[1])));
    grid.appendChild(c);
  });
  box.appendChild(grid);
  sum.lines.forEach(l => box.appendChild(el("p", "margin:0 0 8px;font-size:13px;", l)));
  const path = r => { if (!r.url) return r.href || ""; try { const u = new URL(r.url); return u.pathname + u.search; } catch (e){ return r.url; } };
  const issues = result.rows.filter(r => r.internal && (r.crawlable === "no" || r.status !== "both") && r.crawlable !== "jump").slice(0, 12);
  if (issues.length){
    const ul = el("ul", "margin:4px 0 10px;padding-left:18px;font-size:12px;");
    issues.forEach(r => ul.appendChild(el("li", "margin-bottom:3px;", (r.crawlable === "no" ? "Not crawlable" : r.status === "js" ? "JavaScript only" : "Gone after JS") + " · " + r.where + " · “" + (r.anchor || "(no text)") + "” " + path(r))));
    box.appendChild(ul);
  }
  if (result.redirectedTo) box.appendChild(el("p", "margin:0 0 8px;font-size:12px;color:" + C.warn + ";", "The re-fetch was redirected to " + result.redirectedTo + ", so the raw side may be a different page."));
  if (status && status !== 200) box.appendChild(el("p", "margin:0 0 8px;font-size:12px;color:" + C.warn + ";", "The re-fetch returned HTTP " + status + "."));
  const msg = el("div", "font-size:12px;color:" + C.muted + ";margin-top:8px;", "Full table, filters and CSV: copy the JSON and paste it into the checker.");
  const row = el("div", "display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;");
  const btn = (label, primary) => el("button", "all:initial;cursor:pointer;font:600 13px Inter,system-ui,sans-serif;padding:8px 12px;border-radius:3px;border:1px solid " + (primary ? C.accent : C.ink) + ";background:" + (primary ? C.accent : "#fff") + ";color:" + (primary ? "#fff" : C.ink) + ";", label);
  const copyBtn = btn("Copy JSON for the tool", true), openBtn = btn("Open the checker", false), closeBtn = btn("Close", false);
  const json = JSON.stringify(result);
  copyBtn.onclick = async () => {
    try { await navigator.clipboard.writeText(json); msg.textContent = "Copied. Paste it into the checker."; }
    catch (e){
      const ta = el("textarea", "width:100%;height:90px;font:11px monospace;margin-top:8px;box-sizing:border-box;");
      ta.value = json; box.appendChild(ta); ta.focus(); ta.select();
      msg.textContent = "Your browser blocked the clipboard: the JSON is selected below, copy it with Ctrl+C or Cmd+C.";
    }
  };
  openBtn.onclick = () => window.open(TOOL, "_blank", "noopener");
  closeBtn.onclick = () => host.remove();
  row.appendChild(copyBtn); row.appendChild(openBtn); row.appendChild(closeBtn);
  box.appendChild(row); box.appendChild(msg);
  root.appendChild(box);
  document.body.appendChild(host);
  return result;
}

/* =============================== the tool page =============================== */
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const SNIPPET = "(" + mlfsSnippetMain.toString() + ")(" + mlfsLinkCore.toString() + "," + mlfsLinkSummary.toString() + ");";

// void: a javascript: URL that returns a value would replace the page with it.
$("bm").href = "javascript:" + encodeURIComponent("void " + SNIPPET.replace(/;$/, ""));
$("bm").addEventListener("click", e => { e.preventDefault(); $("snipStatus").innerHTML = "<strong>Drag it to your bookmarks bar</strong>, then click it on the page you want to check."; });
$("snippetCode").value = SNIPPET;
$("copySnippet").onclick = async () => {
  try { await navigator.clipboard.writeText(SNIPPET); $("snipStatus").innerHTML = "<strong>Copied.</strong> Open your page, open the console (F12, or Cmd+Option+J on a Mac), paste and press Enter."; }
  catch (e){ $("snipStatus").textContent = "Your browser blocked the clipboard: open “See the snippet code” and copy it from there."; }
};

document.querySelectorAll(".tabs button").forEach(b => b.onclick = () => {
  document.querySelectorAll(".tabs button").forEach(x => x.setAttribute("aria-selected", x === b));
  $("pane-snippet").hidden = b.dataset.mode !== "snippet";
  $("pane-paste").hidden = b.dataset.mode !== "paste";
});

/* ---- built-in sample: a blog post on a fictional running shop, before and after its JavaScript.
   Tags that the page build strips (html, head, body, meta, link, script) start with a unicode escape for the less-than sign. ---- */
const SAMPLE_URL = "https://www.example.com/blog/how-to-choose-running-shoes/";
const SAMPLE_HEAD = `\u003c!doctype html>
\u003chtml lang="en">\u003chead>\u003cmeta charset="utf-8">
\u003ctitle>How to choose running shoes | Example Running Co.\u003c/title>
\u003clink rel="canonical" href="https://www.example.com/blog/how-to-choose-running-shoes/">
\u003cscript src="/assets/app.js" defer>\u003c/script>
\u003cscript src="https://cdn.linkapp.example/inject.js" async>\u003c/script>
\u003c/head>\u003cbody>`;
const SAMPLE_RAW = SAMPLE_HEAD + `
\u003cheader class="site-header">
  <a href="/" class="logo"><img src="/logo.svg" alt="Example Running Co."></a>
  <nav aria-label="Main">
    <a class="menu-toggle">Menu</a>
    <ul>
      <li><a href="/running-shoes/">Running shoes</a></li>
      <li><a href="/trail-shoes/">Trail shoes</a></li>
      <li><a href="/sale/">Sale</a></li>
      <li><a href="/blog/">Blog</a></li>
    </ul>
  </nav>
\u003c/header>
<main>
  <nav class="breadcrumbs"><a href="/">Home</a> / <a href="/blog/">Blog</a> / How to choose running shoes</nav>
  <article>
    <h1>How to choose running shoes</h1>
    <p><a href="#sizing">Jump to sizing</a></p>
    <p>Start with your gait. Our <a href="/guides/pronation/">pronation guide</a> explains the three types, and most runners do well in <a href="/running-shoes/neutral/">neutral running shoes</a>.</p>
    <p>If you run off-road, trail running needs more grip and a tougher upper.</p>
    <h2 id="sizing">Sizing</h2>
    <p>Check the <span class="text-link" onclick="location.href='/size-guide/'">size guide</span> before you order, and remember our <a href="javascript:void(0)" data-href="/returns/">free returns</a>.</p>
    <div id="related-products" data-product-ids="112,245,318"></div>
    <div class="reviews"><a href="#">Load more reviews</a></div>
  </article>
  <aside class="sidebar">
    <h2>Popular posts</h2>
    <ul>
      <li><a href="/blog/marathon-shoes/">Best marathon shoes</a></li>
      <li><a href="/blog/first-10k/">Your first 10K</a></li>
    </ul>
  </aside>
</main>
<footer class="site-footer">
  <a href="/about/">About us</a> <a href="/delivery/">Delivery</a> <a href="/contact/">Contact</a>
  <a data-route="/stores/">Find a store</a>
  <a href="https://www.instagram.com/example">Instagram</a> <a href="mailto:hello@example.com">Email us</a>
</footer>
\u003c/body>\u003c/html>`;
const SAMPLE_RENDERED = SAMPLE_HEAD + `
\u003cheader class="site-header">
  <a href="/" class="logo"><img src="/logo.svg" alt="Example Running Co."></a>
  <nav aria-label="Main">
    <a class="menu-toggle" aria-expanded="false">Menu</a>
    <ul>
      <li><a href="/running-shoes/">Running shoes</a></li>
      <li><a href="/trail-shoes/">Trail shoes</a></li>
      <li><a href="/sale/">Sale</a></li>
      <li><a href="/blog/">Blog</a></li>
      <li class="mega"><a href="/running-shoes/carbon-plate/">Carbon-plate shoes</a></li>
    </ul>
  </nav>
\u003c/header>
<main>
  <nav class="breadcrumbs"><a href="/">Home</a> / <a href="/blog/">Blog</a> / How to choose running shoes</nav>
  <article>
    <h1>How to choose running shoes</h1>
    <p><a href="#sizing">Jump to sizing</a></p>
    <p>Start with your gait. Our <a href="/guides/pronation/">pronation guide</a> explains the three types, and most runners do well in <a href="/running-shoes/neutral/">neutral running shoes</a>.</p>
    <p>If you run off-road, <a href="/trail-shoes/" class="lk-auto">trail running</a> needs more grip and a tougher upper.</p>
    <h2 id="sizing">Sizing</h2>
    <p>Check the <span class="text-link" onclick="location.href='/size-guide/'">size guide</span> before you order, and remember our <a href="javascript:void(0)" data-href="/returns/">free returns</a>.</p>
    <div id="related-products" data-product-ids="112,245,318">
      <h2>You might also like</h2>
      <div class="card" onclick="window.location='/products/cloudrunner-2/'">Cloudrunner 2</div>
      <div class="card"><a href="/products/trailblazer-gtx/">Trailblazer GTX</a></div>
      <div class="card"><a href="/products/tempo-lite/">Tempo Lite</a></div>
    </div>
    <div class="reviews"><a href="#">Load more reviews</a></div>
  </article>
  <aside class="sidebar">
    <h2>Recommended for you</h2>
    <ul>
      <li><a href="/blog/first-10k/">Your first 10K</a></li>
      <li><a href="/blog/carbon-plates-explained/">Carbon plates, explained</a></li>
    </ul>
  </aside>
</main>
<footer class="site-footer">
  <a href="/about/">About us</a> <a href="/delivery/">Delivery</a> <a href="/contact/">Contact</a>
  <a href="/stores/" data-route="/stores/">Find a store</a>
  <a href="https://www.instagram.com/example">Instagram</a> <a href="mailto:hello@example.com">Email us</a>
  <div id="chat-widget"><a href="https://chat.widget.example/start">Chat with us</a></div>
</footer>
\u003c/body>\u003c/html>`;

/* ---- run ---- */
let RESULT = null, FILTER = "all", WHERE = "all";
const opts = () => ({external: $("optExternal").checked, subdomains: $("optSub").checked});
const parse = html => new DOMParser().parseFromString(html, "text/html");
let LAST = null;   // how to re-run when an option changes

function runPaste(){
  const raw = $("rawIn").value.trim(), ren = $("renIn").value.trim();
  if (!raw || !ren){ $("pasteStatus").innerHTML = "<strong>Paste both versions first:</strong> the raw HTML and the rendered HTML."; return; }
  const res = mlfsLinkCore(parse(raw), parse(ren), $("pageUrl").value.trim(), opts());
  res.source = "paste";
  LAST = runPaste;
  $("pasteStatus").innerHTML = res.url
    ? (res.urlGuessed ? "Page URL taken from the canonical tag: <strong>" + esc(res.url) + "</strong>" : "Checked against <strong>" + esc(res.url) + "</strong>")
    : "<strong>No page URL or canonical tag found</strong>, so only relative links count as internal. Add the URL above for a full check.";
  show(res);
}
function runJson(){
  let data;
  try { data = JSON.parse($("jsonIn").value.trim()); }
  catch (e){ $("jsonStatus").innerHTML = "<strong>That isn't valid JSON.</strong> Copy it again with the snippet's button."; return; }
  if (!data || !Array.isArray(data.rows)){ $("jsonStatus").innerHTML = "<strong>That JSON didn't come from the snippet</strong> (no rows found)."; return; }
  LAST = null;
  $("jsonStatus").innerHTML = "Results for <strong>" + esc(data.url || "your page") + "</strong>" + (data.checked ? " &middot; checked " + esc(String(data.checked).slice(0, 16).replace("T", " ")) + " UTC" : "");
  show(data);
}
function runSample(){
  document.querySelector('.tabs button[data-mode="paste"]').click();
  $("pageUrl").value = SAMPLE_URL; $("rawIn").value = SAMPLE_RAW; $("renIn").value = SAMPLE_RENDERED;
  runPaste();
  $("results").scrollIntoView({behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start"});
}
$("compare").onclick = runPaste;
$("showJson").onclick = runJson;
$("sampleA").onclick = runSample;
$("sampleB").onclick = runSample;
$("clear").onclick = () => { $("rawIn").value = ""; $("renIn").value = ""; $("pageUrl").value = ""; $("results").hidden = true; RESULT = null; };
$("optExternal").onchange = () => { if (RESULT) render(); };
$("optSub").onchange = () => { if (LAST) LAST(); else if (RESULT) render(); };

/* ---- render ---- */
const STATUS = {
  all: ["All", () => true],
  js: ["Only after JavaScript", r => r.status === "js"],
  no: ["Not crawlable", r => r.crawlable === "no"],
  raw: ["Gone after JavaScript", r => r.status === "raw"],
  both: ["In both", r => r.status === "both" && r.crawlable === "yes"],
  jump: ["Same-page jumps", r => r.crawlable === "jump"]
};
const PLACES = ["nav", "header", "content", "aside", "footer", "body", "noscript"];

function show(res){
  RESULT = res; FILTER = "all"; WHERE = "all";
  render();
}
function visible(){ return RESULT.rows.filter(r => r.internal || $("optExternal").checked); }

// Internal links show as a path (shorter, easier to scan); the full URL is in the tooltip and the CSV.
function shortUrl(r){
  if (!r.url) return r.href || "(no URL)";
  if (!r.internal) return r.url;
  try { const u = new URL(r.url); return u.pathname + u.search + u.hash; } catch (e){ return r.url; }
}
function render(){
  const sum = mlfsLinkSummary(RESULT, opts()), s = sum.stats;
  $("results").hidden = false;
  const lvl = {good: "var(--good)", warn: "var(--warn)", crit: "var(--crit)"}[sum.level];
  $("verdict").style.setProperty("--lvl", lvl);
  $("verdict").innerHTML = `<h2>${esc(sum.headline)}</h2>${sum.lines.map(l => `<p>${esc(l)}</p>`).join("")}
    <p class="meta">${esc(RESULT.url || "Page URL unknown")} &middot; ${RESULT.rawFound} link elements in the raw HTML, ${RESULT.renderedFound} after JavaScript${s.jumps ? ` &middot; ${s.jumps} same-page ${s.jumps === 1 ? "jump" : "jumps"}` : ""}${RESULT.skipped ? ` &middot; ${RESULT.skipped} mailto/tel links skipped` : ""}${RESULT.redirectedTo ? ` &middot; the re-fetch was redirected to ${esc(RESULT.redirectedTo)}` : ""}</p>`;
  $("tiles").innerHTML = [
    [$("optExternal").checked ? "Links checked" : "Internal links", s.total, "by URL, anchor text and place", "var(--accent)"],
    ["In the raw HTML", s.inRaw, "crawlable before any JavaScript", "var(--good)"],
    ["Only after JavaScript", s.js, s.jsNew ? `${s.jsNew} to URLs the raw HTML never links` : "added when the page renders", s.js ? "var(--warn)" : "var(--good)"],
    ["Not crawlable", s.notCrawlable, "no <a href> Google can follow", s.notCrawlable ? "var(--crit)" : "var(--good)"],
    ["Gone after JavaScript", s.gone, "in the server HTML only", s.gone ? "var(--warn)" : "var(--good)"]
  ].map(([k, v, d, c]) => `<div class="tile" style="--lvl:${c}"><div class="k">${esc(k)}</div><div class="v">${v}</div><div class="d">${esc(d)}</div></div>`).join("");

  const rows = visible();
  $("filters").innerHTML = Object.entries(STATUS).map(([k, [label, fn]]) => {
    const n = rows.filter(fn).length;
    if (k !== "all" && !n && FILTER !== k) return "";
    return `<button data-f="${k}" aria-pressed="${FILTER === k}">${esc(label)} (${n})</button>`;
  }).join("");
  $("filters").querySelectorAll("button").forEach(b => b.onclick = () => { FILTER = b.dataset.f; render(); });
  const places = PLACES.filter(p => rows.some(r => r.where === p));
  $("whereSel").innerHTML = `<option value="all">Everywhere (${rows.length})</option>` +
    places.map(p => `<option value="${p}"${WHERE === p ? " selected" : ""}>${p} (${rows.filter(r => r.where === p).length})</option>`).join("");
  $("whereSel").onchange = e => { WHERE = e.target.value; render(); };

  const shown = rows.filter(STATUS[FILTER][1]).filter(r => WHERE === "all" || r.where === WHERE);
  if (!shown.length){ $("table").innerHTML = `<tbody><tr><td class="empty">No links match this filter.</td></tr></tbody>`; return; }
  const seen = (n, crawl) => !n ? `<span class="pill off">No</span>` : crawl && crawl !== "yes" && crawl !== "jump" ? `<span class="pill warn">Yes, no href</span>` : `<span class="pill yes">Yes${n > 1 ? " ×" + n : ""}</span>`;
  const crawlPill = r => r.crawlable === "yes" ? (r.status === "js" ? `<span class="pill warn">After JS</span>` : `<span class="pill yes">Yes</span>`)
    : r.crawlable === "jump" ? `<span class="pill off">Same page</span>` : `<span class="pill no">No</span>`;
  $("table").innerHTML = `<thead><tr><th>Link</th><th>Anchor text</th><th>Raw HTML</th><th>Rendered</th><th>Crawlable</th><th>Where</th><th>Notes</th></tr></thead>
    <tbody>${shown.slice(0, 1000).map(r => `<tr>
      <td class="url" title="${esc(r.url || r.href)}">${esc(shortUrl(r))}${!r.internal ? ` <span class="kind">external</span>` : ""}</td>
      <td class="anchor">${esc(r.anchor || "(no text)")}</td>
      <td>${seen(r.inRaw, r.rawCrawlable)}</td>
      <td>${seen(r.inRendered, r.inRendered ? (r.crawlable === "no" ? "no" : "yes") : "")}</td>
      <td>${crawlPill(r)}</td>
      <td><span class="kind">${esc(r.where)}</span></td>
      <td class="notes">${esc([r.issue, r.note].filter(Boolean).join(". "))}</td>
    </tr>`).join("")}</tbody>`;
}

/* ---- export ---- */
async function offerFile(filename, text, mime){
  const api = (typeof claude !== "undefined" && claude.use) ? await claude.use("downloads").catch(() => null) : null;
  if (api){ try { await api.save({filename, data: text}); return "saved"; }
    catch (e){ return e && e.code === "declined" ? "declined" : "failed"; } }
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([text], {type: mime}));
  a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000); return "saved";
}
const q = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
$("exportCsv").onclick = async () => {
  if (!RESULT) return;
  const cols = ["url", "href", "anchor", "where", "in_raw_html", "in_rendered_page", "status", "crawlable", "issue", "notes", "rel", "internal", "url_linked_in_raw_html"];
  const lines = [cols.map(q).join(",")].concat(visible().map(r => [r.url, r.href, r.anchor, r.where, r.inRaw, r.inRendered,
    {both: "in both", js: "only after javascript", raw: "gone after javascript"}[r.status], r.crawlable, r.issue, r.note, r.rel,
    r.internal ? "yes" : "no", r.urlInRaw ? "yes" : "no"].map(q).join(",")));
  let host = "page"; try { host = new URL(RESULT.url).hostname.replace(/^www\./, ""); } catch (e){}
  await offerFile(`internal-links-raw-vs-rendered-${host}.csv`, lines.join("\n"), "text/csv");
};
