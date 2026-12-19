import {test, beforeEach, afterEach} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {Miniflare} from 'miniflare';

const ORIGIN='https://upload.example';
const ADMIN='test-admin-token-with-more-than-32-characters';
const RECIPIENT='admin-inbox@example.org';
const PDF=Buffer.from('%PDF-1.4\nprivate test score\n%%EOF\n');
const digest=b=>createHash('sha256').update(b).digest('hex');
const HOUR=3600000;
// 2026-12-20 09:00 Beijing = 01:00 UTC.
const NINE_AM=Date.parse('2026-12-20T01:00:00.000Z');

// The test entry wraps the real worker: a fake EMAIL binding records messages (or throws a
// configured error), and waitUntil work is awaited so assertions see the final state.
const ENTRY=`
import {createHandler,cleanup} from './src/worker.js';
const app=createHandler({checkToken:async(_r,_e,t)=>t==='valid-test-token'});
const outbox=[]; let failure=null, sendDelay=0;
function wrap(env){return {...env,EMAIL:{async send(message){
  if(sendDelay) await new Promise(r=>setTimeout(r,sendDelay));
  if(failure){const e=new Error('simulated failure for '+${JSON.stringify(RECIPIENT)});e.code=failure;throw e;}
  outbox.push(JSON.parse(JSON.stringify(message)));return {messageId:'msg-'+outbox.length};}}};}
function context(){const work=[];return {ctx:{waitUntil:p=>work.push(p),passThroughOnException(){}},done:()=>Promise.allSettled(work)};}
export default {async fetch(r,e){
  const url=new URL(r.url), env=wrap(e);
  if(url.pathname==='/__test/outbox') return Response.json(outbox);
  if(url.pathname==='/__test/fail'){failure=url.searchParams.get('code')||null;return new Response('ok');}
  if(url.pathname==='/__test/delay'){sendDelay=Number(url.searchParams.get('ms'))||0;return new Response('ok');}
  if(url.pathname==='/__test/scheduled'){
    const {ctx,done}=context();
    await app.scheduled({cron:url.searchParams.get('cron'),scheduledTime:Number(url.searchParams.get('time'))},env,ctx);
    await done(); return new Response('ok');
  }
  const {ctx,done}=context(); const response=await app.fetch(r,env,ctx); await done(); return response;
}};`;

let mf,db,bucket,options;
async function migrate(files) {
  for(const file of files) {
    const statements=(await readFile(`migrations/${file}`,'utf8')).replace(/^--.*$/gm,'').split(';').filter(s=>s.trim());
    await db.batch(statements.map(s=>db.prepare(s)));
  }
}
async function start(bindings={}, migrations=['0001_submissions.sql','0002_notifications.sql']) {
  options={
    compatibilityDate:'2026-08-01',
    modules:[
      {type:'ESModule',path:path.resolve('test-entry.js'),contents:ENTRY},
      {type:'ESModule',path:path.resolve('src/worker.js'),contents:await readFile('src/worker.js','utf8')},
      {type:'ESModule',path:path.resolve('src/notify.js'),contents:await readFile('src/notify.js','utf8')}
    ],
    bindings:{PUBLIC_ORIGIN:ORIGIN,ADMIN_TOKEN:ADMIN,TURNSTILE_SECRET:'test-secret',TURNSTILE_SITE_KEY:'test-site-key',
      IP_DAILY_LIMIT:'20',DAILY_UPLOAD_LIMIT:'100',NOTIFY_ENABLED:'true',NOTIFY_TO:RECIPIENT,NOTIFY_FROM:'notify@example.org',
      NOTIFY_FROM_NAME:'测试通知',NOTIFY_SITE_NAME:'猫桐音乐',...bindings},
    d1Databases:['DB'],r2Buckets:['PENDING']
  };
  mf=new Miniflare(options);
  db=await mf.getD1Database('DB'); bucket=await mf.getR2Bucket('PENDING');
  await migrate(migrations);
}
beforeEach(async()=>{await start();});
afterEach(async()=>{await mf?.dispose();});

function request(url,init={}) {return mf.dispatchFetch(ORIGIN+url,init);}
function meta(overrides={}) {return {submitter_name:'小桐',submitter_email:'secret-submitter@example.com',title:'Gretchen am Spinnrade',composer:'舒伯特',
  source:'Peters 版，公版扫描',category:'艺术歌曲',language:'德语',copyright_confirmed:true,original_filename:'gretchen.pdf',
  file_size:PDF.length,sha256:digest(PDF),turnstile_token:'valid-test-token',...overrides};}
async function reserve(overrides={},ip='192.0.2.1') {
  return request('/api/submissions',{method:'POST',headers:{Origin:ORIGIN,'Content-Type':'application/json','CF-Connecting-IP':ip},body:JSON.stringify(meta(overrides))});
}
async function upload(ticket,bytes=PDF) {
  return request(ticket.upload_url,{method:'PUT',headers:{Origin:ORIGIN,Authorization:`Bearer ${ticket.token}`,'Content-Type':'application/pdf','Content-Length':String(bytes.length)},body:bytes});
}
async function submit(overrides={}, bytes=PDF) {
  const ticket=await (await reserve({sha256:digest(bytes),file_size:bytes.length,...overrides})).json();
  const response=await upload(ticket,bytes);
  assert.equal(response.status,201,await response.clone().text());
  return ticket;
}
const unique=i=>Buffer.from(`%PDF-1.4\nscore ${i}\n%%EOF\n`);
const outbox=async()=>(await request('/__test/outbox')).json();
const fail=code=>request(`/__test/fail?code=${code||''}`);
const tick=(time,cron='*/15 * * * *')=>request(`/__test/scheduled?cron=${encodeURIComponent(cron)}&time=${time}`);
const notice=id=>db.prepare('SELECT * FROM notifications WHERE key=?').bind(`new:${id}`).first();
const adminHeaders={Authorization:`Bearer ${ADMIN}`,'Content-Type':'application/json'};
async function age(id,uploadedAt) {
  await db.prepare('UPDATE submissions SET uploaded_at=?,created_at=? WHERE id=?').bind(uploadedAt,uploadedAt,id).run();
}

test('a completed upload sends exactly one instant notice with the expected fields',async()=>{
  const ticket=await submit();
  const mail=await outbox();
  assert.equal(mail.length,1);
  const [m]=mail;
  assert.equal(m.to,RECIPIENT);
  assert.deepEqual(m.from,{email:'notify@example.org',name:'测试通知'});
  assert.equal(m.subject,'【猫桐音乐】收到新的乐谱投稿｜舒伯特《Gretchen am Spinnrade》');
  for(const part of ['Gretchen am Spinnrade','舒伯特','小桐','艺术歌曲','德语','Peters 版，公版扫描','（北京时间）','待审核总数：1 份','启动管理工具.bat'])
    assert.ok(m.text.includes(part),part);
  assert.ok(m.html.includes('小桐') && m.html.includes('<!DOCTYPE html>'));
  // No contact email, token, private object key, file name or attachment.
  const all=JSON.stringify(m);
  for(const secret of ['secret-submitter@example.com',ticket.token,`pending/${ticket.id}`,'gretchen.pdf',ADMIN]) assert.ok(!all.includes(secret),secret);
  assert.equal(m.attachments,undefined);
  const row=await notice(ticket.id);
  assert.equal(row.status,'sent'); assert.equal(row.attempts,1); assert.equal(row.message_id,'msg-1'); assert.ok(row.sent_at);
  // Retried upload of the same ticket and later cron ticks do not notify again.
  assert.equal((await upload(ticket)).status,200);
  await tick(Date.now()+HOUR);
  assert.equal((await outbox()).length,1);
});

test('failed or rejected uploads do not notify',async()=>{
  const ticket=await (await reserve()).json();
  const changed=Buffer.from(PDF); changed[12]=88;
  assert.equal((await upload(ticket,changed)).status,400);
  const bytes=Buffer.from('%PDF-1.4\nno end marker');
  const truncated=await (await reserve({sha256:digest(bytes),file_size:bytes.length})).json();
  assert.equal((await upload(truncated,bytes)).status,400);
  await tick(Date.now());
  assert.equal((await outbox()).length,0);
  assert.equal((await db.prepare('SELECT COUNT(*) AS n FROM notifications').first()).n,0);
});

test('concurrent processing of the same notice sends it once',async()=>{
  await request('/__test/delay?ms=300');
  const ticket=await submit();
  await db.prepare("UPDATE notifications SET status='queued',sent_at=NULL,attempts=0 WHERE key=?").bind(`new:${ticket.id}`).run();
  const before=(await outbox()).length;
  await Promise.all([tick(Date.now()),tick(Date.now()),tick(Date.now())]);
  assert.equal((await outbox()).length,before+1);
});

test('email failure keeps the upload, the PDF and the pending status, then retries with backoff',async()=>{
  await fail('E_INTERNAL_SERVER_ERROR');
  const ticket=await submit();
  assert.ok(await bucket.head(`pending/${ticket.id}.pdf`));
  const sub=await db.prepare('SELECT status FROM submissions WHERE id=?').bind(ticket.id).first();
  assert.equal(sub.status,'pending');
  let row=await notice(ticket.id);
  assert.equal(row.status,'queued'); assert.equal(row.attempts,1);
  assert.match(row.last_error,/E_INTERNAL_SERVER_ERROR/);
  assert.ok(!row.last_error.includes(RECIPIENT),'error text must not store the address');
  // Not retried before the backoff elapses.
  await fail('');
  await tick(Date.now()+60000);
  assert.equal((await outbox()).length,0);
  await tick(Date.now()+11*60000);
  assert.equal((await outbox()).length,1);
  row=await notice(ticket.id);
  assert.equal(row.status,'sent'); assert.equal(row.attempts,2);
  // The status endpoint is unaffected.
  const status=await (await request(`/api/submissions/${ticket.id}/status`,{headers:{Authorization:`Bearer ${ticket.token}`}})).json();
  assert.equal(status.status,'pending');
});

test('a permanent sending error is not retried and retries stop at the limit',async()=>{
  await fail('E_SENDER_DOMAIN_NOT_CONFIGURED');
  const a=await submit({},unique(1));
  assert.equal((await notice(a.id)).status,'failed');
  await fail('E_RATE_LIMIT_EXCEEDED');
  const b=await submit({},unique(2));
  let t=Date.now();
  for(let i=0;i<8;i++) { t+=7*HOUR; await tick(t); }
  const row=await notice(b.id);
  assert.equal(row.status,'failed'); assert.equal(row.attempts,5);
  assert.equal((await outbox()).length,0);
  assert.equal((await db.prepare("SELECT COUNT(*) AS n FROM submissions WHERE status='pending'").first()).n,2);
});

test('a missing notifications table or disabled config never breaks uploads',async()=>{
  await mf.dispose();
  await start({}, ['0001_submissions.sql']);
  const ticket=await submit();
  assert.ok(await bucket.head(`pending/${ticket.id}.pdf`));
  assert.equal((await db.prepare('SELECT status FROM submissions WHERE id=?').bind(ticket.id).first()).status,'pending');
  await mf.dispose();
  await start({NOTIFY_ENABLED:'false'});
  const off=await submit();
  assert.equal((await outbox()).length,0);
  assert.equal(await notice(off.id),null);
  await mf.dispose();
  await start({NOTIFY_TO:''});
  await submit();
  assert.equal((await outbox()).length,0);
});

test('rows from before the feature or older than 48 hours are not sent as instant notices',async()=>{
  await mf.dispose();
  await start({NOTIFY_ENABLED:'false'});
  const old=await submit();
  // Enabling later does not back-fill: no notice row exists for the old submission.
  await mf.setOptions({...options,bindings:{...options.bindings,NOTIFY_ENABLED:'true'}});
  db=await mf.getD1Database('DB'); bucket=await mf.getR2Bucket('PENDING');
  assert.ok(await db.prepare('SELECT id FROM submissions WHERE id=?').bind(old.id).first(),'data survives the config change');
  await tick(Date.now());
  assert.equal(await notice(old.id),null);
  assert.equal((await outbox()).length,0);
  // A queued notice that could not go out for 48 hours is dropped.
  await fail('E_INTERNAL_SERVER_ERROR');
  const late=await submit({},unique(3));
  await fail('');
  await tick(Date.now()+49*HOUR);
  assert.equal((await notice(late.id)).status,'skipped');
  assert.equal((await outbox()).length,0);
});

test('instant notices respect the hourly limit and fall back to the digest beyond the daily limit',async()=>{
  await mf.dispose();
  await start({NOTIFY_HOURLY_LIMIT:'2',NOTIFY_DAILY_LIMIT:'3'});
  for(let i=0;i<5;i++) await submit({},unique(10+i));
  assert.equal((await outbox()).length,2);
  const queued=(await db.prepare("SELECT COUNT(*) AS n FROM notifications WHERE status='queued'").first()).n;
  assert.equal(queued,3);
  await tick(Date.now()+2*HOUR);
  assert.equal((await outbox()).length,3);
  assert.equal((await db.prepare("SELECT COUNT(*) AS n FROM notifications WHERE status='skipped'").first()).n,2);
});

test('the 09:00 Beijing digest lists only pending submissions older than 24 hours',async()=>{
  const overdue=await submit({title:'Erlkönig'},unique(20));
  const imported=await submit({title:'Der Lindenbaum',composer:'Schubert'},unique(21));
  const fresh=await submit({title:'Fresh one'},unique(22));
  const approved=await submit({title:'Already approved'},unique(23));
  const rejected=await submit({title:'Already rejected'},unique(24));
  await age(overdue.id,new Date(NINE_AM-30*HOUR).toISOString());
  await age(imported.id,new Date(NINE_AM-80*HOUR).toISOString());
  await age(fresh.id,new Date(NINE_AM-2*HOUR).toISOString());
  for(const t of [approved,rejected]) await age(t.id,new Date(NINE_AM-50*HOUR).toISOString());
  // Imported locally but still unreviewed: still reminded.
  assert.equal((await request(`/api/admin/submissions/${imported.id}/ack`,{method:'POST',headers:adminHeaders,body:'{}'})).status,200);
  for(const [t,s,n] of [[approved,'approved',''],[rejected,'rejected','不收录']])
    assert.equal((await request(`/api/admin/submissions/${t.id}/review`,{method:'POST',headers:adminHeaders,body:JSON.stringify({status:s,review_note:n})})).status,200);
  const before=(await outbox()).length;
  await tick(NINE_AM-HOUR); // 08:00 Beijing: nothing.
  assert.equal((await outbox()).length,before);
  await tick(NINE_AM);
  const mail=await outbox();
  assert.equal(mail.length,before+1);
  const m=mail.at(-1);
  assert.equal(m.subject,'【猫桐音乐】2 份投稿超过 24 小时未审核');
  assert.ok(m.text.includes('Erlkönig') && m.text.includes('Der Lindenbaum'));
  assert.ok(m.text.includes('已等待 1 天 6 小时') && m.text.includes('已等待 3 天 8 小时'));
  assert.ok(m.text.includes('已接收到本地'));
  assert.ok(m.text.includes('当前待审核共 3 份'));
  for(const absent of ['Fresh one','Already approved','Already rejected','secret-submitter@example.com']) assert.ok(!m.text.includes(absent),absent);
  assert.ok(m.text.indexOf('Der Lindenbaum')<m.text.indexOf('Erlkönig'),'oldest first');
  // Later ticks the same day stay silent; the next morning reminds again.
  await tick(NINE_AM+15*60000); await tick(NINE_AM+2*HOUR);
  assert.equal((await outbox()).length,before+1);
  await tick(NINE_AM+24*HOUR);
  assert.equal((await outbox()).length,before+2);
});

test('reviewed submissions stop being reminded and an empty morning stays silent',async()=>{
  const t=await submit();
  await age(t.id,new Date(NINE_AM-30*HOUR).toISOString());
  await tick(NINE_AM);
  const count=(await outbox()).length;
  assert.equal((await request(`/api/admin/submissions/${t.id}/review`,{method:'POST',headers:adminHeaders,body:JSON.stringify({status:'approved',review_note:''})})).status,200);
  await tick(NINE_AM+24*HOUR);
  await tick(NINE_AM+24*HOUR+15*60000);
  assert.equal((await outbox()).length,count);
  const row=await db.prepare('SELECT status FROM notifications WHERE key=?').bind('digest:2026-12-21').first();
  assert.equal(row.status,'skipped');
});

test('a failed digest is retried later the same day without duplicating',async()=>{
  const t=await submit();
  await age(t.id,new Date(NINE_AM-30*HOUR).toISOString());
  const before=(await outbox()).length;
  await fail('E_INTERNAL_SERVER_ERROR');
  await tick(NINE_AM);
  await fail('');
  await tick(NINE_AM+5*60000);
  assert.equal((await outbox()).length,before);
  await tick(NINE_AM+15*60000);
  await tick(NINE_AM+30*60000);
  assert.equal((await outbox()).length,before+1);
});

test('user content is escaped in HTML and cannot inject headers or extra lines in the subject',async()=>{
  await submit({title:'<script>alert(1)</script>\r\nBcc: evil@example.com',composer:'<img src=x onerror=alert(1)>',
    submitter_name:'"><a href="https://phish.example">点我</a>',source:'line1\nline2 <b>bold</b>'});
  const [m]=await outbox();
  assert.ok(!/[\r\n]/.test(m.subject));
  assert.ok(!m.html.includes('<script>') && !m.html.includes('<img') && !m.html.includes('<a href'));
  assert.ok(m.html.includes('&#60;script&#62;'));
  assert.ok(!m.html.includes('<b>bold'));
  assert.ok(m.text.includes('line1\nline2'));
});

test('original daily cleanup still runs on its cron and clears old notification rows',async()=>{
  const t=await submit();
  await db.prepare('UPDATE submissions SET expires_at=? WHERE id=?').bind('2000-01-01T00:00:00.000Z',t.id).run();
  await db.prepare("UPDATE notifications SET created_at='2000-01-01T00:00:00.000Z'").run();
  await tick(Date.now(),'*/15 * * * *');
  assert.equal((await db.prepare('SELECT status FROM submissions WHERE id=?').bind(t.id).first()).status,'pending');
  await tick(Date.now(),'17 5 * * *');
  const row=await db.prepare('SELECT * FROM submissions WHERE id=?').bind(t.id).first();
  assert.equal(row.status,'expired'); assert.equal(row.metadata,'{}');
  assert.equal(await bucket.head(`pending/${t.id}.pdf`),null);
  assert.equal((await db.prepare('SELECT COUNT(*) AS n FROM notifications').first()).n,0);
});

test('cleanup keeps working before the notifications migration is applied',async()=>{
  await mf.dispose();
  await start({}, ['0001_submissions.sql']);
  const t=await submit();
  await db.prepare('UPDATE submissions SET expires_at=? WHERE id=?').bind('2000-01-01T00:00:00.000Z',t.id).run();
  assert.equal((await tick(Date.now(),'17 5 * * *')).status,200);
  assert.equal((await db.prepare('SELECT status FROM submissions WHERE id=?').bind(t.id).first()).status,'expired');
});
