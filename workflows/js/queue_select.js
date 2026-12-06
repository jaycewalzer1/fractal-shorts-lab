// Tick the checkboxes of specific videos on Content > Shorts so a bulk edit applies to exactly those.
// Page: https://studio.youtube.com/channel/<CH>/videos/short?filter=[{"name":"VISIBILITY","value":["HAS_SCHEDULE"]}]  (URL-encode the filter)
// Set IDS, exec, read the result: it lists the ids it ticked on THIS page (30 rows a page; repeat on the next page).
// Then: click "Edit" in the black bar > "Visibility" > leave "Private" > "Update videos" > tick "I understand" > "Update videos".
(() => {
  const IDS = [/* 'QpOGQHPLv0U', ... */];
  const want = new Set(IDS), here = [];
  for (const r of document.querySelectorAll('ytcp-video-row')) {
    if (r.video && want.has(r.video.videoId)) {
      const cb = r.querySelector('#row-checkbox, ytcp-checkbox-lit');
      if (cb) { cb.click(); here.push(r.video.videoId); }
    }
  }
  const foot = (document.querySelector('.page-description') || {}).innerText || '';
  return foot + ' | ticked ' + here.length + ': ' + here.join(',');
})();
