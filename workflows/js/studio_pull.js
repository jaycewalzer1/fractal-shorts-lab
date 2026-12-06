// One-pass Studio data pull. Exec this file's contents in a studio.youtube.com tab, then:
//   1. on the analytics explore page (batch 1 URL in workflows/01_pull.md):   await __fslGrab('perf')
//   2. on the stayed-to-watch explore page (batch 2 URL):                      await __fslGrab('stayed')
//   3. on Content > Shorts (/videos/short):                              await __fslGrab('content')
//   4. __fslDump(0), __fslDump(1), ... until it returns 'END'; write the chunks, joined in order,
//      to data/pulls/<UTC stamp>.txt and run: python3 tools/ingest_studio.py data/pulls/<stamp>.txt
// Results live in localStorage, so they survive the page navigations between steps.
// Re-exec this file after each full navigation (the functions are lost, the data is not).
(() => {
  const w = ms => new Promise(r => setTimeout(r, ms));
  const KEY = 'fsl_pull';
  const load = () => JSON.parse(localStorage.getItem(KEY) || '{}');
  const save = o => localStorage.setItem(KEY, JSON.stringify(o));
  const num = s => {
    s = (s || '').replace(/,/g, '').replace('%', '').trim();
    if (s === '—' || s === '') return '';
    if (/^\d+:\d+$/.test(s)) { const [m, x] = s.split(':'); return String(+m * 60 + +x); }
    return s;
  };
  const tableRows = () => [...document.querySelectorAll('yta-explore-table-row')]
    .map(r => r.row).filter(x => x && x.dimensionCell && x.dimensionCell.id && x.dimensionCell.id !== 'ALL')
    .map(x => { const o = { id: x.dimensionCell.id }; for (const c of x.metricCells) o[c.metric] = num(c.absoluteValue); return o; });
  const contentRows = () => [...document.querySelectorAll('ytcp-video-row')].map(r => r.video).filter(Boolean).map(v => ({
    id: v.videoId,
    privacy: (v.privacy || '').replace('VIDEO_PRIVACY_', ''),
    published_s: v.timePublishedSeconds || '',
    scheduled_s: ((v.scheduledPublishingDetails || {}).scheduledPublishings || [{}])[0].scheduledTimeSeconds || '',
    dur_ms: v.videoDurationMs || '',
    views: (v.publicMetrics || {}).externalViewCount || '',
    likes: (v.publicMetrics || {}).likeCount || '',
    comments: (v.publicMetrics || {}).commentCount || '',
    title: (v.title || '').replace(/\s+/g, ' '),
  }));
  window.__fslGrab = async kind => {
    for (let i = 0; i < 20 && !(kind === 'content' ? document.querySelector('ytcp-video-row') : document.querySelector('yta-explore-table-row')); i++) await w(500);
    const o = load(); o.pulled_at = new Date().toISOString();
    if (kind !== 'content') { o[kind] = tableRows(); save(o); return kind + ' ' + o[kind].length; }
    // walk every page of the content list; wait for the first row id to change after each click
    const seen = new Map();
    for (let p = 0; p < 20; p++) {
      contentRows().forEach(r => seen.set(r.id, r));
      const nb = document.querySelector('#navigate-after');
      if (!nb || nb.hasAttribute('disabled') || nb.getAttribute('aria-disabled') === 'true') break;
      const first = (document.querySelector('ytcp-video-row') || {}).video?.videoId;
      nb.click();
      for (let i = 0; i < 30 && (document.querySelector('ytcp-video-row') || {}).video?.videoId === first; i++) await w(300);
      await w(800);
    }
    o.content = [...seen.values()]; save(o);
    const foot = (document.querySelector('ytcp-table-footer') || {}).innerText || '';
    return 'content ' + o.content.length + ' | ' + foot.replace(/\s+/g, ' ');
  };
  // compact pipe-separated text (the format tools/ingest_studio.py reads)
  window.__fslText = () => {
    const o = load(); const L = ['#pulled_at ' + o.pulled_at];
    for (const k of ['perf', 'stayed']) {
      if (!o[k] || !o[k].length) continue;
      const cols = Object.keys(o[k][0]).filter(c => c !== 'id');
      L.push('#' + k + ' id|' + cols.join('|'));
      o[k].forEach(r => L.push([r.id, ...cols.map(c => r[c])].join('|')));
    }
    L.push('#content id|privacy|published_s|scheduled_s|dur_ms|views|likes|comments|title');
    (o.content || []).forEach(r => L.push([r.id, r.privacy, r.published_s, r.scheduled_s, r.dur_ms, r.views, r.likes, r.comments,
      r.title.slice(0, 60).replace(/\|/g, '/')].join('|')));
    return L.join('\n');
  };
  // the browser tool truncates results near 1000 chars, so hand the text back in 900-char pieces
  window.__fslDump = i => __fslText().slice(i * 900, (i + 1) * 900) || 'END';
  window.__fslClear = () => { localStorage.removeItem(KEY); return 'cleared'; };
  return 'fsl pull helpers ready; stored: ' + Object.keys(load()).join(',');
})();
