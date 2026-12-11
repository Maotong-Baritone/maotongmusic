(() => {
  const upload = document.getElementById('literature-upload-form');
  const files = document.getElementById('literature-files');
  if (files) files.addEventListener('change', () => {
    const selected = Array.from(files.files);
    const bytes = selected.reduce((sum, file) => sum + file.size, 0);
    let error = '';
    if (selected.length > Number(files.dataset.maxFiles)) error = `每批最多${files.dataset.maxFiles}份PDF，请分批上传。`;
    else if (selected.some(file => !file.name.toLowerCase().endsWith('.pdf'))) error = '请选择PDF文件。';
    else if (bytes > Number(files.dataset.maxBytes)) error = `本批总大小超过${Number(files.dataset.maxBytes)/1024/1024} MB，请分批上传。`;
    files.setCustomValidity(error);
    const notice = document.getElementById('literature-upload-error');
    notice.textContent = error; notice.hidden = !error;
    document.getElementById('literature-upload-summary').textContent = selected.length ? `已选${selected.length}份，共${(bytes/1024/1024).toFixed(1)} MB` : '';
  });
  if (upload) upload.addEventListener('submit', () => {
    const button = upload.querySelector('button[type=submit]');
    button.disabled = true; button.textContent = '正在读取PDF与生成封面…';
  });
  document.querySelectorAll('[data-metadata-card]').forEach(card => {
    const include = card.querySelector('[data-include-document]');
    const subjects = Array.from(card.querySelectorAll('[data-subject-group] input'));
    function validateCard() {
      const active = !include || include.checked;
      card.querySelectorAll('.lit-required').forEach(input => { input.required = active; });
      if (subjects[0]) subjects[0].setCustomValidity(active && !subjects.some(input => input.checked) ? '请至少选择一个学科方向。' : '');
    }
    include?.addEventListener('change', validateCard);
    subjects.forEach(input => input.addEventListener('change', validateCard));
    validateCard();
    const page = card.querySelector('[data-cover-page]');
    const image = card.querySelector('[data-cover-image]');
    if (page && image) {
      let coverTimer;
      const refreshCover = () => {
        clearTimeout(coverTimer);
        coverTimer = setTimeout(() => {
          if (page.value && page.validity.valid) image.src = image.dataset.coverUrl + '?page=' + encodeURIComponent(page.value);
        }, 200);
      };
      page.addEventListener('input', refreshCover);
      page.addEventListener('change', refreshCover);
    }
    card.querySelector('[data-document-title]')?.addEventListener('input', event => {
      document.querySelectorAll('[data-draft-reference]').forEach(option => {
        if (option.dataset.draftReference === card.dataset.documentId) option.textContent = '本批：' + event.target.value;
      });
    });
  });
  document.addEventListener('click', event => {
    const addPerson = event.target.closest('[data-add-person]');
    if (addPerson) {
      const list = addPerson.closest('[data-people-group]').querySelector('[data-people-rows]');
      if (list.children.length >= 30) return;
      const row = list.firstElementChild.cloneNode(true);
      row.querySelectorAll('input').forEach(input => { input.value = input.dataset.defaultRole || ''; });
      list.appendChild(row); row.querySelector('input').focus(); return;
    }
    const removePerson = event.target.closest('[data-remove-person]');
    if (removePerson) {
      const row = removePerson.closest('[data-person-row]');
      if (row.parentElement.children.length > 1) row.remove();
      else row.querySelectorAll('input').forEach(input => { input.value = input.dataset.defaultRole || ''; });
      return;
    }
    const addContent = event.target.closest('[data-add-content]');
    if (addContent) {
      const list = addContent.closest('[data-contents-group]').querySelector('[data-contents-rows]');
      if (list.children.length >= 100) return;
      const row = list.firstElementChild.cloneNode(true);
      row.querySelectorAll('input').forEach(input => { input.value = ''; });
      list.appendChild(row); row.querySelector('input').focus(); return;
    }
    const removeContent = event.target.closest('[data-remove-content]');
    if (removeContent) {
      const row = removeContent.closest('[data-content-row]');
      if (row.parentElement.children.length > 1) row.remove();
      else row.querySelectorAll('input').forEach(input => { input.value = ''; });
    }
  });
  document.querySelectorAll('[data-literature-save]').forEach(form => form.addEventListener('submit', () => {
    const button = form.querySelector('button[type=submit]');
    button.disabled = true; button.textContent = '正在保存，请稍候…';
    const status = form.querySelector('[data-save-status]');
    if (status) status.textContent = '正在处理文件与书目，完成前请保持页面打开。';
  }));
})();
