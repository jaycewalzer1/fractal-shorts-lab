// Audience-retention curve for one video, as 100 integers (percent of viewers at each hundredth of the video).
// Page: https://studio.youtube.com/video/<ID>/analytics/tab-overview/period-default   (wait 7 s after navigating)
// Exec this file's contents; the result is "n 100 top 225 pcts 131 209 ...". Append to data/retention.csv as
//   <ID>,<UTC stamp>,since_published,<the numbers after "pcts">
// It reads the chart's SVG path and converts pixels to percent using the axis labels, so it needs no clicks.
// Output is digits and spaces only on purpose: the browser tool blocks results that look like cookies or query strings.
(() => {
  const cards = [...document.querySelectorAll('div')].filter(e => e.querySelector('svg path.line-series') && /^\s*Audience retention/.test(e.innerText || ''));
  const c = cards[cards.length - 1];
  if (!c) return 'no retention card (page not loaded, or the video has too few views)';
  const p = c.querySelector('svg path.line-series'), m = p.getScreenCTM();
  const pts = [...p.getAttribute('d').matchAll(/(-?[\d.]+),(-?[\d.]+)/g)].map(a => +a[2] * m.d + m.f);
  const labs = [...c.querySelectorAll('*')].filter(e => e.children.length === 0 && /^\d+%$/.test((e.textContent || '').trim()))
    .map(e => { const r = e.getBoundingClientRect(); return [parseInt(e.textContent), r.top + r.height / 2]; }).sort((a, b) => a[0] - b[0]);
  const lo = labs[0], hi = labs[labs.length - 1];
  const pct = y => Math.round(lo[0] + (y - lo[1]) * (hi[0] - lo[0]) / (hi[1] - lo[1]));
  return 'n ' + pts.length + ' top ' + hi[0] + ' pcts ' + pts.map(pct).join(' ');
})();
