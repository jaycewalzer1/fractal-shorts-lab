// Re-date a scheduled video from its Studio edit page (studio.youtube.com/video/<id>/edit).
// Exec once in a Studio tab to store the helpers; after each navigation run  eval(localStorage.__claude_resched).
// Flow per video: __info() -> await __openVis() -> await __focusDate(), type "Dec 4, 2026", Return
//   -> __focusTime(), type "3:30 PM", Return -> await __saveVis("Dec 4, 2026", "3:30 PM", "title start").
// Times in this dialog are Eastern: type PT + 3 h (21:00 PT is 12:00 AM the next day).
// __saveVis refuses to save unless the dialog shows the expected date and time and the title starts as expected.
localStorage.__claude_resched = `(() => {
  const vis = el => el && el.offsetParent !== null;
  const w = ms => new Promise(r => setTimeout(r, ms));
  const timeInput = () => [...document.querySelectorAll('ytcp-datetime-picker input')].find(vis);
  const dateTrig = () => [...document.querySelectorAll('#datepicker-trigger')].find(vis);
  const title = () => ((document.querySelector('#title-textarea #textbox') || {}).innerText || '').trim();
  window.__readVis = () => (dateTrig() ? dateTrig().innerText.trim() : 'nodate') + ' ' + (timeInput() ? timeInput().value : 'notime');
  window.__info = () => [location.pathname.split('/')[2], title(), ((document.querySelector('#original-filename') || {}).innerText || '').trim(),
    [...document.querySelectorAll('#visibility-text, .visibility-text')].map(x => x.innerText.trim()).join('/')].join(' | ');
  window.__openVis = async () => {
    for (let i = 0; i < 20 && !title(); i++) await w(500);
    const b = [...document.querySelectorAll('button, ytcp-icon-button')].find(x => vis(x) && /Edit video visibility status/.test(x.getAttribute('aria-label') || ''));
    if (!b) return 'no vis button';
    b.scrollIntoView({ block: 'center' }); b.click(); await w(1200);
    return 'open ' + __readVis() + ' | ' + __info();
  };
  window.__focusDate = async () => {
    const d = dateTrig(); if (!d) return 'no date trigger';
    d.click(); await w(1000);
    const di = [...document.querySelectorAll('ytcp-date-picker input')].find(vis);
    if (!di) return 'no date input';
    di.focus(); di.select(); return 'date ' + di.value;
  };
  window.__focusTime = () => { const ti = timeInput(); if (!ti) return 'no time'; ti.focus(); ti.select(); return 'time ' + ti.value; };
  window.__saveVis = async (date, time, titleStart) => {
    await w(600);
    const now = __readVis();
    const nz = s => s.replace(/[^A-Za-z0-9:,]/g, '');   // the time text carries a non-breaking space
    if (nz(now) !== nz(date + ' ' + time)) return 'MISMATCH not saved: dialog shows ' + now;
    if (titleStart && !title().startsWith(titleStart)) return 'MISMATCH not saved: title is ' + title();
    const done = [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Done');
    if (!done) return 'no done ' + now;
    done.click(); await w(1000);
    const s = [...document.querySelectorAll('ytcp-button#save, #save')].find(vis) || [...document.querySelectorAll('ytcp-button, button')].find(x => vis(x) && x.innerText.trim() === 'Save');
    if (!s) return 'no save ' + now;
    s.click();
    for (let i = 0; i < 24; i++) {
      await w(500);
      if ([...document.querySelectorAll('tp-yt-paper-toast, ytcp-toast-manager')].some(x => /Changes saved/.test(x.innerText))) return 'saved ' + now + ' | ' + title();
    }
    return 'no toast seen ' + now;
  };
  return 'resched helpers ok';
})()`;
'stored ' + localStorage.__claude_resched.length;
