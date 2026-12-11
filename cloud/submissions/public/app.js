(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const form = $('submission-form');
  let settings, challenge = '', widget, sending = false, receipt;
  const labels = {awaiting_upload:'文件尚未上传完成',uploading:'文件正在接收中',pending:'待审核',approved:'审核通过，等待网站同步收录',rejected:'未通过审核',expired:'文件及联系资料已到期清理'};
  function showError(message) { $('error').textContent = message; $('error').hidden = false; }
  function resetChallenge() { challenge = ''; if(window.turnstile && widget != null) window.turnstile.reset(widget); }
  function updateButton() { $('submit-button').disabled = sending || !challenge; }
  async function api(path, options = {}) {
    const response = await fetch(path,{cache:'no-store',referrerPolicy:'no-referrer',...options});
    let data;
    try { data = await response.json(); } catch { throw new Error('服务暂时不可用，请稍后重试。'); }
    if(!response.ok) throw new Error(data.error || '请求失败，请稍后重试。');
    return data;
  }
  function saveTicket(ticket) { try { sessionStorage.setItem('score-upload-ticket',JSON.stringify(ticket)); } catch {} }
  function previousTicket() { try { return JSON.parse(sessionStorage.getItem('score-upload-ticket')); } catch { return null; } }
  function receiptUrl(ticket) { return `${location.origin}/#${ticket.id}.${ticket.token}`; }
  async function refreshStatus() {
    if(!receipt) return;
    $('refresh-status').disabled = true;
    try {
      const result = await api(`/api/submissions/${receipt.id}/status`,{headers:{Authorization:`Bearer ${receipt.token}`}});
      $('receipt-status').textContent = labels[result.status] || '正在处理中';
      $('review-note').textContent = result.review_note || '';
      $('review-note').hidden = !result.review_note;
      const received = ['pending','approved','rejected'].includes(result.status);
      $('receipt-heading').textContent = received ? '乐谱已收到' : '投稿状态';
    } catch(error) { $('receipt-status').textContent = '暂时无法查询'; showError(error.message); }
    finally { $('refresh-status').disabled = false; }
  }
  async function showReceipt(ticket) {
    receipt = ticket;
    form.hidden = true; $('startup').hidden = true; $('receipt').hidden = false;
    $('receipt-id').textContent = ticket.id; $('receipt-link').value = receiptUrl(ticket);
    history.replaceState(null,'',`/#${ticket.id}.${ticket.token}`);
    await refreshStatus();
  }
  async function hashFile(file) {
    const bytes = await file.arrayBuffer();
    const hash = await crypto.subtle.digest('SHA-256',bytes);
    return [...new Uint8Array(hash)].map(b=>b.toString(16).padStart(2,'0')).join('');
  }
  function upload(ticket,file) {
    return new Promise((resolve,reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('PUT',ticket.upload_url);
      xhr.setRequestHeader('Authorization',`Bearer ${ticket.token}`);
      xhr.setRequestHeader('Content-Type','application/pdf');
      xhr.timeout = 15*60*1000;
      xhr.upload.onprogress = e => {
        if(e.lengthComputable) {
          const percent = Math.floor(e.loaded/e.total*100);
          $('progress').value = percent;
          $('progress-label').textContent = percent === 100 ? '传输完成，正在核对文件…' : `已上传 ${percent}%`;
        }
      };
      xhr.onload = () => {
        let result = {}; try { result = JSON.parse(xhr.responseText); } catch {}
        if(xhr.status >= 200 && xhr.status < 300) resolve(result);
        else reject(new Error(result.error || '上传未完成，请保持文件不变后重试。'));
      };
      xhr.onerror = xhr.ontimeout = () => reject(new Error('网络中断或上传超时，请重新提交。同一文件会尝试继续使用原投稿编号。'));
      xhr.send(file);
    });
  }
  $('file').addEventListener('change',() => {
    const file = $('file').files[0];
    $('file-summary').textContent = file ? `${file.name} · ${(file.size/1024/1024).toFixed(2)} MiB` : '建议上传页面完整、方向正确、清晰可读的版本。';
    if(file && !$('title').value) $('title').value = file.name.replace(/\.pdf$/i,'').slice(0,200);
  });
  form.addEventListener('submit',async event => {
    event.preventDefault(); if(sending || !form.reportValidity()) return;
    $('error').hidden = true;
    const file = $('file').files[0];
    if(!file || !/\.pdf$/i.test(file.name) || file.size < 16 || file.size > settings.max_mb*1024*1024) { showError(`请选择完整 PDF，单份最大 ${settings.max_mb} MiB（约 ${Math.round(settings.max_mb*1024*1024/1000000)} MB）。`); return; }
    sending = true; updateButton(); $('submit-button').textContent = '正在检查文件…';
    let ticket;
    try {
      if(await file.slice(0,5).text() !== '%PDF-' || !(await file.slice(-2048).text()).includes('%%EOF')) throw new Error('文件不是完整 PDF，请检查后重新选择。');
      const hash = await hashFile(file);
      const previous = previousTicket();
      if(previous?.sha256 === hash && previous?.expires_at > new Date().toISOString()) ticket = previous;
      else {
        if(!challenge) throw new Error('请先完成验证。');
        const values = Object.fromEntries(new FormData(form));
        values.copyright_confirmed = $('copyright_confirmed').checked;
        Object.assign(values,{original_filename:file.name,file_size:file.size,sha256:hash,turnstile_token:challenge});
        ticket = await api('/api/submissions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(values)});
        ticket.sha256 = hash; saveTicket(ticket);
      }
      $('upload-progress').hidden = false; $('progress').value = 0;
      $('progress-label').textContent = '正在连接…'; $('submit-button').textContent = '正在上传…';
      try { await upload(ticket,file); }
      catch(error) {
        const result = await api(`/api/submissions/${ticket.id}/status`,{headers:{Authorization:`Bearer ${ticket.token}`}}).catch(()=>null);
        if(!result || !['pending','approved','rejected'].includes(result.status)) throw error;
      }
      await showReceipt(ticket);
    } catch(error) { showError(error.message); }
    finally {
      sending = false; $('upload-progress').hidden = true;
      $('submit-button').textContent = '提交审核 ↗'; resetChallenge(); updateButton();
    }
  });
  $('copy-link').addEventListener('click',async () => {
    try { await navigator.clipboard.writeText($('receipt-link').value); $('copy-status').textContent = '已复制，请保存查询链接。'; }
    catch { $('receipt-link').focus(); $('receipt-link').select(); $('copy-status').textContent = '请手动复制上方链接。'; }
  });
  $('refresh-status').addEventListener('click',refreshStatus);
  $('another').addEventListener('click',() => {
    history.replaceState(null,'','/'); receipt = null; $('receipt').hidden = true; $('error').hidden = true;
    form.hidden = false; form.reset(); $('file-summary').textContent = '建议上传页面完整、方向正确、清晰可读的版本。';
    try { sessionStorage.removeItem('score-upload-ticket'); } catch {}
    if(!settings) initialize(); else { resetChallenge(); updateButton(); }
  });
  async function initialize() {
    try {
      settings = await api('/api/config');
      if(!settings.enabled) throw new Error('投稿入口正在准备，请稍后再来。你也可以通过“联系我”分享乐谱。');
      $('file-hint').textContent = `单份最大 ${settings.max_mb} MiB（约 ${Math.round(settings.max_mb*1024*1024/1000000)} MB）`;
      for(const category of settings.categories) { const option=document.createElement('option'); option.value=category; option.textContent=category; $('category').append(option); }
      form.hidden = !!receipt; $('startup').hidden = true;
      const script = document.createElement('script');
      script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
      script.onload = () => {
        widget = window.turnstile.render('#verification',{sitekey:settings.site_key,action:'score_submit',theme:'light',size:'flexible',
          callback:value=>{challenge=value;updateButton();},'expired-callback':()=>{challenge='';updateButton();},
          'error-callback':()=>{challenge='';updateButton();showError('验证未能完成，请检查网络后刷新页面。');}});
      };
      script.onerror = () => showError('验证组件加载失败，请检查网络后刷新页面。');
      document.head.append(script);
    } catch(error) { $('startup').hidden = true; showError(error.message); }
  }
  const match = location.hash.match(/^#([a-f0-9-]{36})\.([a-f0-9]{64})$/);
  if(match) showReceipt({id:match[1],token:match[2]});
  else initialize();
})();
