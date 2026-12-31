'use strict';
(() => {
  const library = document.getElementById('library');
  const pages = [...library.querySelectorAll('article')];
  const body = library.querySelector('.readingBody');
  const jump = document.getElementById('jumpToSection');
  const menu = library.querySelector('.readingNav');
  const filters = document.getElementById('shaderFilters');
  const query = document.getElementById('shaderQuery');
  const grade = document.getElementById('shaderGrade');
  const results = document.getElementById('shaderCount');
  const blank = document.getElementById('shaderEmpty');
  const list = document.getElementById('shaderRows');
  const entries = [...list.tBodies[0].rows];
  const normalize = text => text.toLowerCase().replace(/[\s._-]+/g, '');
  const tabs = [...document.querySelectorAll('.sections a')];

  function filter() {
    const term = normalize(query.value);
    let count = 0;
    for (const row of entries) {
      const matches = !grade.value || row.cells[3].textContent.trim() === grade.value;
      row.hidden = !(matches && normalize(row.cells[1].textContent).includes(term));
      if (!row.hidden) count++;
    }
    results.textContent = count+' / '+entries.length+' 款';
    blank.hidden = count !== 0;
    list.parentElement.hidden = count === 0;
    body.scrollTop = 0;
    list.parentElement.scrollLeft = 0;
  }
  query.addEventListener('input',filter);
  grade.addEventListener('change',filter);
  document.getElementById('clearShader').onclick = () => {
    query.value = grade.value = '';
    filter();
    query.focus();
  };
  for (const row of entries) row.cells[3].dataset.grade = row.cells[3].textContent.trim();

  function read(key) {
    const active = pages.find(p => p.id === 'read-'+key);
    if (!active) return;
    document.getElementById('movie').pause();
    const other = document.querySelector('dialog[open]:not(#library)');
    if (other) other.close();
    for (const page of pages) page.hidden = page !== active;
    const topic = ['daily','english'].includes(key) ? 'early' : key;
    for (const button of menu.querySelectorAll('button')) {
      button.setAttribute('aria-pressed',String(button.dataset.read === topic));
    }
    filters.hidden = key !== 'shaders';
    const headings = [...active.querySelectorAll('h2,h3')];
    jump.replaceChildren(new Option('跳转章节',''));
    headings.forEach((h,i) => jump.add(new Option((h.tagName === 'H3' ? '　' : '')+h.textContent,String(i))));
    jump.hidden = !headings.length || key === 'shaders';
    jump.onchange = () => {
      if (!jump.value) body.scrollTop = 0;
      else headings[Number(jump.value)].scrollIntoView({block:'start'});
    };
    if (!library.open) library.showModal();
    body.scrollTop = 0;
    active.querySelectorAll('.paperTable').forEach(t => { t.scrollLeft = 0; });
    active.tabIndex = -1;
    active.focus({preventScroll:true});
  }
  document.addEventListener('click',e => {
    const button = e.target.closest('[data-read]');
    if (button) {
      e.preventDefault();
      read(button.dataset.read);
    } else if (library.open && e.target.closest('a[href^="#"]')) {
      library.close();
    }
  });
  function updatePage() {
    const current = tabs.find(a => a.getAttribute('aria-current') === 'page');
    document.title = (current.hash === '#home' ? 'MC 性能实测 · Apple Silicon' :
      'BMC4 '+current.textContent.trim()+' · MC 性能实测');
    if (location.hash.startsWith('#read-')) read(location.hash.slice(6));
    else if (library.open) library.close();
  }
  window.addEventListener('hashchange',updatePage);
  library.addEventListener('close',() => {
    if (location.hash.startsWith('#read-')) location.replace('#home');
  });
  updatePage();
  filter();
})();
