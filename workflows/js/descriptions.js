// Descriptions (hashtags included) of every public Short, for data/descriptions.txt.
// Page: https://studio.youtube.com/channel/<CH>/videos/short  (no filter). Exec, then read __Xd(0), __Xd(1), ... until 'END'.
// Each line is  <youtube id>|<description, first 230 chars>. Write them under a "#pulled_at <UTC>" line.
(async () => {
  const w = ms => new Promise(r => setTimeout(r, ms)), seen = new Map();
  for (let p = 0; p < 12; p++) {
    [...document.querySelectorAll('ytcp-video-row')].map(r => r.video).filter(Boolean).forEach(v => seen.set(v.videoId, v));
    const nb = document.querySelector('#navigate-after');
    if (!nb || nb.hasAttribute('disabled') || nb.getAttribute('aria-disabled') === 'true') break;
    const first = document.querySelector('ytcp-video-row').video.videoId;
    nb.click();
    for (let i = 0; i < 30 && document.querySelector('ytcp-video-row').video.videoId === first; i++) await w(300);
    await w(800);
  }
  const pub = [...seen.values()].filter(v => (v.privacy || '').includes('PUBLIC'));
  window.__X = pub.map(v => v.videoId + '|' + (v.description || '').replace(/\s+/g, ' ').replace(/\|/g, '/').slice(0, 230)).join('\n');
  window.__Xd = i => window.__X.slice(i * 950, (i + 1) * 950) || 'END';
  return seen.size + ' rows, ' + pub.length + ' public, ' + window.__X.length + ' chars';
})();
