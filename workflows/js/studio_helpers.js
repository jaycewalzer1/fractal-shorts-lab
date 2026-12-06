// YouTube Studio upload helpers. Paste/exec in the Studio tab after every full navigation.
// Flow: file_upload each out/chunks/<id>.partNN into the "claude chunk input", then
// __openUpload(); __inject(id,size); __sel('#title-textarea') + type; __sel('#description-textarea') + type;
// __toDate() + type "Dec 5, 2026" + Return; __toTime() + type "9:30 AM" + Return; __done(); __close().
(() => {
  const w = ms => new Promise(r => setTimeout(r, ms));
  const vis = el => el && el.offsetParent !== null;
  const q = (s, root = document) => [...root.querySelectorAll(s)].find(vis);
  const dlg = () => q('ytcp-uploads-dialog tp-yt-paper-dialog') || q('ytcp-uploads-dialog');
  window.__parts = window.__parts || [];
  if (!document.getElementById('claude-chunk-input')) {
    const i = document.createElement('input');
    i.type = 'file'; i.multiple = true; i.id = 'claude-chunk-input';
    i.setAttribute('aria-label', 'claude chunk input');
    i.style.cssText = 'position:fixed;top:0;left:0;width:40px;height:20px;opacity:0.01;z-index:99999';
    i.addEventListener('change', () => { window.__parts.push(...i.files); });
    document.body.appendChild(i);
  }
  const make = (id, size, keep) => {
    const ps = window.__parts.filter(f => f.name.startsWith(id + '.part')).sort((a, b) => a.name < b.name ? -1 : 1);
    const uniq = []; const seen = new Set();
    for (const f of ps) if (!seen.has(f.name)) { seen.add(f.name); uniq.push(f); }
    const file = new File(uniq, id + '.mp4', { type: 'video/mp4' });
    if (file.size !== size) return [null, 'bad ' + file.size + ' parts ' + uniq.length];
    if (!keep) window.__parts = window.__parts.filter(f => !f.name.startsWith(id + '.part'));
    return [file, null];
  };
  const inject = (id, size, keep) => {
    const inp = document.querySelector('ytcp-uploads-file-picker input[type=file]') || document.querySelector('input[type=file][name=Filedata]');
    if (!inp || !dlg()) return 'bad ' + size + ' ' + !!inp;
    const [file, err] = make(id, size, keep);
    if (err) return err;
    const dt = new DataTransfer(); dt.items.add(file); inp.files = dt.files;
    inp.dispatchEvent(new Event('change', { bubbles: true }));
    return 'injected ' + id + ' ' + file.size;
  };
  window.__inject = (id, size) => inject(id, size, false);
  window.__injectKeep = (id, size) => inject(id, size, true);
  window.__openUpload = async () => {
    const c = q('button[aria-label="Create"]') || q('.ytcpAppHeaderCreateIcon button') || q('#create-icon'); if (!c) return 'no create';
    c.click(); await w(800);
    const it = [...document.querySelectorAll('tp-yt-paper-item, [role=menuitem], [role=option]')].find(x => vis(x) && /Upload videos/.test(x.innerText));
    if (!it) return 'no menu'; it.click(); await w(2000);
    return 'opened ' + !!dlg();
  };
  window.__sel = sel => {
    const d = dlg(); const b = d && (d.querySelector(sel + ' #textbox') || d.querySelector(sel));
    if (!b) return 'no ' + sel;
    b.focus(); const r = document.createRange(); r.selectNodeContents(b);
    const s = getSelection(); s.removeAllRanges(); s.addRange(r);
    return 'cur ' + b.innerText.trim();
  };
  window.__toDate = async () => {
    const d = dlg(); if (!d) return 'no dialog';
    const title = (d.querySelector('#title-textarea #textbox') || {}).innerText;
    for (let i = 0; i < 20 && !q('tp-yt-paper-radio-button[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]', d); i++) await w(500);
    const nk = q('tp-yt-paper-radio-button[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]', d); nk && nk.click(); await w(500);
    for (let i = 0; i < 3; i++) { const n = q('#next-button', d); n && n.click(); await w(1500); }
    const ex = q('#second-container-expand-button', d); ex && ex.click(); await w(1200);
    const t = q('#datepicker-trigger', d); t && t.click(); await w(1000);
    const di = q('ytcp-date-picker tp-yt-paper-input input') || q('ytcp-date-picker input');
    if (!di) return title + ' | no date input';
    di.focus(); di.select();
    return title + ' | notkids ' + (nk && nk.getAttribute('aria-checked'));
  };
  window.__toTime = async () => {
    const d = dlg();
    const date = (q('#datepicker-trigger', d) || {}).innerText;
    const ti = q('#time-of-day-container input', d) || q('#time-of-day-trigger input', d);
    if (!ti) return 'no time input'; ti.focus(); ti.select();
    return (date || '').trim() + ' ' + ti.value;
  };
  window.__done = async () => {
    const d = dlg();
    const date = ((q('#datepicker-trigger', d) || {}).innerText || '').trim();
    const ti = (q('#time-of-day-container input', d) || {}).value;
    const b = q('#done-button', d); if (!b) return 'no done';
    b.click(); await w(4000);
    const got = [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Got it');
    if (got) { got.click(); await w(2500); }
    const conf = [...document.querySelectorAll('ytcp-video-share-dialog, ytcp-uploads-still-processing-dialog, ytcp-dialog, tp-yt-paper-dialog')].find(x => vis(x) && /Video (scheduled|uploading|processing)/.test(x.innerText));
    const m = conf && conf.innerText.match(/shorts\/([\w-]{11})/);
    return (conf ? 'scheduled ' : 'done? ') + date + ' ' + ti + (m ? ' id ' + m[1].split('').join('.') : '');
  };
  window.__close = async () => {
    // after Done, Studio shows "Video scheduled", "Video uploading" or "Video processing"; all have a Close button
    const c = [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Close') || q('ytcp-uploads-dialog #close-button');
    if (!c) return 'no dialog open'; c.click(); await w(1200);
    return 'closed';
  };
  return 'helpers ok';
})();
