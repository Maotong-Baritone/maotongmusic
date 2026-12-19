import {queueNewSubmission, processNotifications, cleanupNotifications} from './notify.js';
const CATEGORIES = ['歌剧咏叹调','歌剧重唱','宗教声乐作品','艺术歌曲','音乐剧选段','合唱作品','音乐会咏叹调/世俗康塔塔','声乐套曲','乐谱书/曲集','器乐独奏','器乐分谱','室内乐','歌剧总谱','管弦乐/交响曲','协奏曲总谱','宗教声乐作品总谱','其他'];
const encoder = new TextEncoder();
const DAY = 86400000;
export const CLEANUP_CRON = '17 5 * * *';
// Stay below the Free zone's 100 MB request-body limit, including decimal MB.
const MAX_UPLOAD_MIB = 95;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
function json(data, status = 200) {
  return new Response(JSON.stringify(data), {status, headers: {
    'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store',
    'X-Content-Type-Options':'nosniff', 'Referrer-Policy':'no-referrer'
  }});
}
function number(value, fallback, maximum) {
  const n = Number(value);
  return Number.isInteger(n) && n > 0 ? Math.min(n, maximum) : fallback;
}
function text(value, label, maximum, required = false) {
  if (value != null && typeof value !== 'string') throw new HttpError(400, `${label}格式无效`);
  const s = (value || '').trim();
  if (s.length > maximum || (required && !s)) throw new HttpError(400, `请检查${label}（最多${maximum}字）`);
  if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(s)) throw new HttpError(400, `${label}含无效字符`);
  return s;
}
export async function sha256(value) {
  const data = typeof value === 'string' ? encoder.encode(value) : value;
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256', data))].map(b => b.toString(16).padStart(2,'0')).join('');
}
function token() {
  return [...crypto.getRandomValues(new Uint8Array(32))].map(b => b.toString(16).padStart(2,'0')).join('');
}
function bearer(request) { return request.headers.get('Authorization')?.match(/^Bearer ([A-Za-z0-9_-]{32,256})$/)?.[1] || ''; }
function configured(env) { return env.ADMIN_TOKEN?.length >= 32 && env.TURNSTILE_SECRET?.length > 0 && env.TURNSTILE_SITE_KEY?.length > 0; }
async function equal(a, b) {
  const [x,y] = await Promise.all([sha256(a),sha256(b)]);
  let different = 0;
  for(let i=0;i<x.length;i++) different |= x.charCodeAt(i)^y.charCodeAt(i);
  return different === 0;
}
async function admin(request, env) {
  if (!env.ADMIN_TOKEN || env.ADMIN_TOKEN.length < 32 || !await equal(bearer(request),env.ADMIN_TOKEN)) throw new HttpError(401,'需要管理员授权');
}
function origin(request, env) {
  if (request.headers.get('Origin') !== env.PUBLIC_ORIGIN) throw new HttpError(403,'请从本站投稿页面提交');
}
async function body(request) {
  if (!request.headers.get('Content-Type')?.startsWith('application/json')) throw new HttpError(415,'请使用 JSON 提交资料');
  if (!request.body) throw new HttpError(400,'缺少资料');
  const reader = request.body.getReader();
  const chunks = []; let size = 0;
  while(true) {
    const {done,value} = await reader.read(); if(done) break;
    size += value.length;
    if(size > 16384) { await reader.cancel(); throw new HttpError(413,'填写的资料过长'); }
    chunks.push(value);
  }
  const bytes = new Uint8Array(size); let offset = 0;
  for(const chunk of chunks) {bytes.set(chunk,offset); offset += chunk.length;}
  try {
    const result = JSON.parse(new TextDecoder().decode(bytes));
    if(!result || Array.isArray(result) || typeof result !== 'object') throw new Error();
    return result;
  } catch { throw new HttpError(400,'资料格式无效'); }
}
async function takeQuota(env, key, limit) {
  const row = await env.DB.prepare(`INSERT INTO rate_limits(key,count,expires_at) VALUES(?,1,?)
    ON CONFLICT(key) DO UPDATE SET count=count+1 WHERE count < ? RETURNING count`)
    .bind(key,new Date(Date.now()+2*DAY).toISOString(),limit).first();
  if(!row) throw new HttpError(429,'今天的投稿名额已用完，请明天再试或联系管理员');
}
export async function verifyTurnstile(request, env, value) {
  const response = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', {
    method:'POST', body: new URLSearchParams({secret:env.TURNSTILE_SECRET,response:value,
      remoteip:request.headers.get('CF-Connecting-IP') || ''}), signal:AbortSignal.timeout(10000)
  });
  if(!response.ok) throw new HttpError(503,'验证服务暂时不可用，请稍后重试');
  const result = await response.json();
  return result.success === true && result.hostname === new URL(env.PUBLIC_ORIGIN).hostname && result.action === 'score_submit';
}
function metadata(payload) {
  if(payload.website) throw new HttpError(400,'提交失败，请刷新后重试');
  if(payload.copyright_confirmed !== true) throw new HttpError(400,'请先确认文件的分享授权');
  const m = {};
  for(const [key,label,max,required] of [
    ['submitter_name','称呼',100,true],['submitter_email','联系邮箱',254,true],
    ['title','曲名',200,true],['composer','作曲家',200,true],['source','来源及版本说明',1000,true],
    ['work','所属作品',200],['language','原文演唱语言',100],['sub_category','体裁',120],
    ['voice_types','声部或乐器',150],['voice_count','编制补充',100],['tonality','调性',80],['description','补充说明',2000]
  ]) m[key] = text(payload[key],label,max,required);
  m.submitter_email = m.submitter_email.toLowerCase();
  if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(m.submitter_email)) throw new HttpError(400,'请填写有效的联系邮箱');
  m.category = text(payload.category,'分类',100) || '其他';
  if(!CATEGORIES.includes(m.category)) throw new HttpError(400,'请选择有效分类');
  m.copyright_confirmed = 1;
  return m;
}
async function authorizeSubmission(request, env, id) {
  if(!UUID.test(id)) throw new HttpError(404,'查询链接无效或已失效');
  const row = await env.DB.prepare('SELECT * FROM submissions WHERE id=?').bind(id).first();
  if(!row || !bearer(request) || !await equal(await sha256(bearer(request)),row.token_hash)) throw new HttpError(404,'查询链接无效或已失效');
  return row;
}
async function reserve(request, env, checkToken) {
  if(!configured(env)) throw new HttpError(503,'投稿入口正在准备，请稍后再来');
  origin(request,env);
  const payload = await body(request);
  const m = metadata(payload);
  const size = Number(payload.file_size);
  const max = number(env.UPLOAD_MAX_MB,MAX_UPLOAD_MIB,MAX_UPLOAD_MIB)*1024*1024;
  if(!Number.isSafeInteger(size) || size < 16 || size > max) throw new HttpError(413,`PDF 大小须在16字节至${max/1024/1024} MiB之间`);
  if(typeof payload.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(payload.sha256)) throw new HttpError(400,'文件校验值无效，请重新选择文件');
  const filename = text(payload.original_filename,'文件名',255,true).split(/[\\/]/).pop();
  if(!/\.pdf$/i.test(filename)) throw new HttpError(400,'仅支持 PDF 文件');
  const today = new Date().toISOString().slice(0,10);
  const ip = await sha256(`${env.ADMIN_TOKEN}:${today}:${request.headers.get('CF-Connecting-IP') || 'unknown'}`);
  await takeQuota(env,`attempt:${today}:${ip}`,30);
  const challenge = text(payload.turnstile_token,'验证码',2048,true);
  if(!await checkToken(request,env,challenge)) throw new HttpError(400,'验证已过期或未通过，请重新验证');
  await takeQuota(env,`ip:${today}:${ip}`,number(env.IP_DAILY_LIMIT,5,20));
  const email = await sha256(`${env.ADMIN_TOKEN}:${today}:${m.submitter_email}`);
  await takeQuota(env,`email:${today}:${email}`,number(env.IP_DAILY_LIMIT,5,20));
  await takeQuota(env,`total:${today}`,number(env.DAILY_UPLOAD_LIMIT,100,1000));
  const duplicate = await env.DB.prepare("SELECT id FROM submissions WHERE sha256=? AND status IN ('pending','approved') LIMIT 1").bind(payload.sha256).first();
  if(duplicate) throw new HttpError(409,'这份文件已经收到，请使用原来的查询链接；如需补充资料，请联系管理员');
  const id = crypto.randomUUID(), secret = token(), now = new Date().toISOString();
  await env.DB.prepare(`INSERT INTO submissions(id,status,metadata,original_filename,expected_size,sha256,token_hash,object_key,created_at,expires_at)
    VALUES(?,'awaiting_upload',?,?,?,?,?,?,?,?)`).bind(id,JSON.stringify(m),filename,size,payload.sha256,
      await sha256(secret),`pending/${id}.pdf`,now,new Date(Date.now()+3600000).toISOString()).run();
  return json({id,token:secret,upload_url:`/api/submissions/${id}/file`,expires_at:new Date(Date.now()+3600000).toISOString()},201);
}
async function upload(request, env, id, ctx) {
  origin(request,env);
  const row = await authorizeSubmission(request,env,id);
  if(row.status === 'pending') return json({id,status:'pending'});
  if(row.status !== 'awaiting_upload' || row.expires_at < new Date().toISOString()) throw new HttpError(409,'上传链接已失效，请重新投稿');
  if(request.headers.get('Content-Type') !== 'application/pdf' || !request.body) throw new HttpError(415,'仅支持 PDF 文件');
  if(Number(request.headers.get('Content-Length')) !== row.expected_size) throw new HttpError(413,'文件大小不符，请重新选择 PDF');
  const locked = await env.DB.prepare("UPDATE submissions SET status='uploading' WHERE id=? AND status='awaiting_upload'").bind(id).run();
  if(locked.meta.changes !== 1) throw new HttpError(409,'文件正在上传，请稍后查询');
  try {
    // R2 consumes the request stream and validates its checksum. Never buffer the PDF in the Worker.
    await env.PENDING.put(row.object_key,request.body,{sha256:row.sha256,
      httpMetadata:{contentType:'application/pdf',contentDisposition:'attachment'},customMetadata:{sha256:row.sha256}});
    const [head,tail] = await Promise.all([
      env.PENDING.get(row.object_key,{range:{offset:0,length:5}}),
      env.PENDING.get(row.object_key,{range:{suffix:Math.min(2048,row.expected_size)}})
    ]);
    if(!head || !tail || await head.text() !== '%PDF-' || !(await tail.text()).includes('%%EOF')) throw new HttpError(400,'文件不是完整 PDF，请检查后重新上传');
    const result = await env.DB.prepare("UPDATE submissions SET status='pending',uploaded_at=?,expires_at=? WHERE id=? AND status='uploading'")
      .bind(new Date().toISOString(),new Date(Date.now()+90*DAY).toISOString(),id).run();
    if(result.meta.changes !== 1) throw new HttpError(409,'上传已过期，请重新投稿');
  } catch(error) {
    await env.PENDING.delete(row.object_key);
    await env.DB.prepare("UPDATE submissions SET status='awaiting_upload' WHERE id=? AND status='uploading'").bind(id).run();
    if(error instanceof HttpError) throw error;
    throw new HttpError(400,'文件传输或校验失败，请重新上传');
  }
  // The submission is committed. Notification work stays outside the try block above, so an
  // email or queue failure can never delete the PDF or roll the status back.
  await notifyAfterUpload(env,id,ctx);
  return json({id,status:'pending'},201);
}
async function notifyAfterUpload(env,id,ctx) {
  try {
    if(!await queueNewSubmission(env,id)) return;
    const work = processNotifications(env,{only:`new:${id}`});
    if(ctx?.waitUntil) ctx.waitUntil(work); else await work;
  } catch(error) { console.error('notify scheduling failed',error?.name || 'Error'); }
}
async function status(request,env,id) {
  const row = await authorizeSubmission(request,env,id);
  return json({id,status:row.status,created_at:row.created_at,uploaded_at:row.uploaded_at,
    reviewed_at:row.reviewed_at,review_note:row.review_note});
}
async function adminRoute(request,env,path) {
  await admin(request,env);
  if(path === '/api/admin/inbox' && request.method === 'GET') {
    const rows = await env.DB.prepare("SELECT id,metadata,original_filename,expected_size,sha256,uploaded_at FROM submissions WHERE status='pending' AND imported_at IS NULL ORDER BY uploaded_at,id LIMIT 20").all();
    return json({submissions:rows.results.map(row=>({...row,metadata:JSON.parse(row.metadata)}))});
  }
  const match = path.match(/^\/api\/admin\/submissions\/([a-f0-9-]+)\/(file|ack|review)$/);
  if(!match || !UUID.test(match[1])) throw new HttpError(404,'未找到请求');
  const [,id,action] = match;
  const row = await env.DB.prepare('SELECT * FROM submissions WHERE id=?').bind(id).first();
  if(!row) throw new HttpError(404,'未找到投稿');
  if(action === 'file' && request.method === 'GET') {
    const object = await env.PENDING.get(row.object_key);
    if(!object) throw new HttpError(404,'待审文件已到期清理');
    return new Response(object.body,{headers:{'Content-Type':'application/pdf','Content-Length':String(object.size),
      'Content-Disposition':`attachment; filename="score.pdf"; filename*=UTF-8''${encodeURIComponent(row.original_filename)}`,
      'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
  }
  if(action === 'ack' && request.method === 'POST') {
    if(!row.uploaded_at || row.status === 'expired') throw new HttpError(409,'投稿尚未完成或已过期');
    await env.DB.prepare('UPDATE submissions SET imported_at=COALESCE(imported_at,?) WHERE id=?').bind(new Date().toISOString(),id).run();
    return json({ok:true});
  }
  if(action === 'review' && request.method === 'POST') {
    const value = await body(request);
    if(!['pending','approved','rejected'].includes(value.status)) throw new HttpError(400,'审核状态无效');
    if(!row.uploaded_at || row.status === 'expired') throw new HttpError(409,'投稿尚未完成或已过期');
    const note = text(value.review_note,'审核意见',1000,value.status === 'rejected');
    if(value.status === 'pending' && !await env.PENDING.head(row.object_key)) throw new HttpError(409,'私有文件已到期，请联系投稿人重新投稿');
    await env.DB.prepare('UPDATE submissions SET status=?,review_note=?,reviewed_at=? WHERE id=?')
      .bind(value.status,note,value.status === 'pending'?null:new Date().toISOString(),id).run();
    return json({ok:true});
  }
  throw new HttpError(405,'不支持此操作');
}
export async function cleanup(env) {
  const now = new Date().toISOString();
  const rows = await env.DB.prepare("SELECT id,object_key FROM submissions WHERE expires_at < ? AND status <> 'expired' LIMIT 200").bind(now).all();
  for(const row of rows.results) {
    await env.PENDING.delete(row.object_key);
    await env.DB.prepare("UPDATE submissions SET status='expired',metadata='{}',original_filename='',sha256='',review_note='文件及联系资料已到期清理',expires_at=? WHERE id=?")
      .bind(new Date(Date.now()+30*DAY).toISOString(),row.id).run();
  }
  await env.DB.batch([
    env.DB.prepare('DELETE FROM rate_limits WHERE expires_at < ?').bind(now),
    env.DB.prepare("DELETE FROM submissions WHERE status='expired' AND expires_at < ?").bind(now)
  ]);
}
export function createHandler({checkToken = verifyTurnstile} = {}) {
  return {
    async fetch(request,env,ctx) {
      const path = new URL(request.url).pathname;
      try {
        if(!path.startsWith('/api/')) return env.ASSETS ? env.ASSETS.fetch(request) : new Response('Not found',{status:404});
        if(path === '/api/config' && request.method === 'GET') return json({enabled:configured(env),site_key:env.TURNSTILE_SITE_KEY || '',max_mb:number(env.UPLOAD_MAX_MB,MAX_UPLOAD_MIB,MAX_UPLOAD_MIB),categories:CATEGORIES});
        if(path.startsWith('/api/admin/')) return await adminRoute(request,env,path);
        if(path === '/api/submissions' && request.method === 'POST') return await reserve(request,env,checkToken);
        const match = path.match(/^\/api\/submissions\/([a-f0-9-]+)\/(file|status)$/);
        if(match && match[2] === 'file' && request.method === 'PUT') return await upload(request,env,match[1],ctx);
        if(match && match[2] === 'status' && request.method === 'GET') return await status(request,env,match[1]);
        throw new HttpError(404,'未找到请求');
      } catch(error) {
        return json({error:error instanceof HttpError ? error.message : '服务暂时不可用，请稍后重试'},error instanceof HttpError ? error.status : 503);
      }
    },
    async scheduled(event,env,ctx) {
      // CLEANUP_CRON keeps the original daily cleanup; every tick also retries notifications
      // and, at 09:00 Beijing, queues the overdue-review reminder.
      if(event.cron === CLEANUP_CRON) ctx.waitUntil(cleanup(env).finally(()=>cleanupNotifications(env)));
      ctx.waitUntil(processNotifications(env,{now:event.scheduledTime || Date.now()}));
    }
  };
}
export default createHandler();
