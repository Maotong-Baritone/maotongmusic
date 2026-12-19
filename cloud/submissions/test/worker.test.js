import {test, beforeEach, afterEach} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {Miniflare} from 'miniflare';

const ORIGIN='https://upload.example';
const ADMIN='test-admin-token-with-more-than-32-characters';
const PDF=Buffer.from('%PDF-1.4\nprivate test score\n%%EOF\n');
const digest=b=>createHash('sha256').update(b).digest('hex');
let mf,db,bucket,options;
beforeEach(async()=>{
  options={
    compatibilityDate:'2026-08-01',
    modules:[
      {type:'ESModule',path:path.resolve('test-entry.js'),contents:"import {createHandler,cleanup} from './src/worker.js'; const app=createHandler({checkToken:async(_r,_e,t)=>t==='valid-test-token'}); export default {async fetch(r,e,c){if(new URL(r.url).pathname==='/__test/cleanup'){await cleanup(e);return new Response('ok');}return app.fetch(r,e,c);}};"},
      {type:'ESModule',path:path.resolve('src/worker.js'),contents:await readFile('src/worker.js','utf8')},
    {type:'ESModule',path:path.resolve('src/notify.js'),contents:await readFile('src/notify.js','utf8')}
    ],
    bindings:{PUBLIC_ORIGIN:ORIGIN,ADMIN_TOKEN:ADMIN,TURNSTILE_SECRET:'test-secret',TURNSTILE_SITE_KEY:'test-site-key',IP_DAILY_LIMIT:'5',DAILY_UPLOAD_LIMIT:'100'},
    d1Databases:['DB'],r2Buckets:['PENDING']
  };
  mf=new Miniflare(options);
  db=await mf.getD1Database('DB'); bucket=await mf.getR2Bucket('PENDING');
  const statements=(await readFile('migrations/0001_submissions.sql','utf8')).split(';').filter(s=>s.trim());
  await db.batch(statements.map(s=>db.prepare(s)));
});
afterEach(async()=>{await mf?.dispose();});
function request(url,options={}) {return mf.dispatchFetch(ORIGIN+url,options);}
function meta(overrides={}) {return {submitter_name:'测试投稿人',submitter_email:'test@example.com',title:'测试乐谱',composer:'测试作曲家',source:'本人创作并授权分享',category:'艺术歌曲',language:'意大利语',copyright_confirmed:true,original_filename:'test.pdf',file_size:PDF.length,sha256:digest(PDF),turnstile_token:'valid-test-token',...overrides};}
async function reserve(overrides={},ip='192.0.2.1') {return request('/api/submissions',{method:'POST',headers:{Origin:ORIGIN,'Content-Type':'application/json','CF-Connecting-IP':ip},body:JSON.stringify(meta(overrides))});}
async function upload(ticket,bytes=PDF,headers={}) {return request(ticket.upload_url,{method:'PUT',headers:{Origin:ORIGIN,Authorization:`Bearer ${ticket.token}`,'Content-Type':'application/pdf','Content-Length':String(bytes.length),...headers},body:bytes});}
const adminHeaders={Authorization:`Bearer ${ADMIN}`};

test('private upload, receipt, authenticated import and review form a complete flow',async()=>{
  const created=await reserve(); assert.equal(created.status,201); const ticket=await created.json();
  const uploaded=await upload(ticket); assert.equal(uploaded.status,201,await uploaded.text());
  assert.ok(await bucket.head(`pending/${ticket.id}.pdf`));
  const notPublic=await request(`/api/submissions/${ticket.id}/file`); assert.equal(notPublic.status,404);
  const wrong=await request(`/api/submissions/${ticket.id}/status`,{headers:{Authorization:'Bearer '+'f'.repeat(64)}}); assert.equal(wrong.status,404);
  const status=await request(`/api/submissions/${ticket.id}/status`,{headers:{Authorization:`Bearer ${ticket.token}`}});
  const value=await status.json(); assert.equal(value.status,'pending'); assert.ok(!JSON.stringify(value).includes('test@example.com'));
  const inbox=await (await request('/api/admin/inbox',{headers:adminHeaders})).json(); assert.equal(inbox.submissions.length,1);
  const pdf=await request(`/api/admin/submissions/${ticket.id}/file`,{headers:adminHeaders}); assert.equal(await pdf.text(),PDF.toString());
  assert.match(pdf.headers.get('Content-Disposition'),/^attachment/);
  assert.equal((await request(`/api/admin/submissions/${ticket.id}/ack`,{method:'POST',headers:adminHeaders,body:'{}'})).status,200);
  assert.equal((await (await request('/api/admin/inbox',{headers:adminHeaders})).json()).submissions.length,0);
  assert.equal((await request(`/api/admin/submissions/${ticket.id}/review`,{method:'POST',headers:{...adminHeaders,'Content-Type':'application/json'},body:JSON.stringify({status:'rejected',review_note:'版本信息待补充'})})).status,200);
  const reviewed=await (await request(`/api/submissions/${ticket.id}/status`,{headers:{Authorization:`Bearer ${ticket.token}`}})).json(); assert.equal(reviewed.status,'rejected'); assert.equal(reviewed.review_note,'版本信息待补充');
});
test('authorization, cross-site submission, invalid captcha and missing consent fail closed',async()=>{
  assert.equal((await request('/api/admin/inbox')).status,401);
  assert.equal((await reserve({turnstile_token:'bad'})).status,400);
  assert.equal((await reserve({copyright_confirmed:false})).status,400);
  assert.equal((await request('/api/submissions',{method:'POST',headers:{Origin:'https://evil.example','Content-Type':'application/json'},body:JSON.stringify(meta())})).status,403);
  await mf.setOptions({...options,bindings:{...options.bindings,TURNSTILE_SECRET:''}});
  assert.equal((await reserve()).status,503);
});
test('size and checksum are enforced and failed files remain private and retryable',async()=>{
  assert.equal((await reserve({file_size:95*1024*1024+1})).status,413);
  const ticket=await (await reserve()).json();
  assert.equal((await upload(ticket,Buffer.from('short'))).status,413);
  const changed=Buffer.from(PDF); changed[12]=88;
  assert.equal((await upload(ticket,changed)).status,400);
  assert.equal(await bucket.head(`pending/${ticket.id}.pdf`),null);
  assert.equal((await db.prepare('SELECT status FROM submissions WHERE id=?').bind(ticket.id).first()).status,'awaiting_upload');
  assert.equal((await upload(ticket)).status,201);
  assert.equal((await upload(ticket)).status,200); // Lost response can be safely retried.
});
test('non-PDF content and truncation are rejected even with matching client checksums',async()=>{
  for(const bytes of [Buffer.from('not-a-pdf-but-has-%%EOF'),Buffer.from('%PDF-1.4\ntruncated-without-end-marker')]) {
    const ticket=await (await reserve({sha256:digest(bytes),file_size:bytes.length})).json();
    assert.equal((await upload(ticket,bytes)).status,400);
    assert.equal(await bucket.head(`pending/${ticket.id}.pdf`),null);
  }
});
test('the same uploaded content cannot create another pending submission',async()=>{
  const ticket=await (await reserve()).json(); await upload(ticket);
  const duplicate=await reserve(); assert.equal(duplicate.status,409);
  const value=await duplicate.json(); assert.ok(!JSON.stringify(value).includes(ticket.id));
});
test('95 MiB streams into private storage and larger reservations fail before captcha',async()=>{
  const config=await (await request('/api/config')).json(); assert.equal(config.max_mb,95);
  const large=Buffer.alloc(95*1024*1024,32);
  PDF.copy(large); large.write('\n%%EOF\n',large.length-7);
  const created=await reserve({file_size:large.length,sha256:digest(large)});
  assert.equal(created.status,201,await created.clone().text());
  const ticket=await created.json();
  const uploaded=await upload(ticket,large); assert.equal(uploaded.status,201,await uploaded.text());
  assert.equal((await bucket.head(`pending/${ticket.id}.pdf`)).size,large.length);
  assert.equal((await reserve({file_size:large.length+1,turnstile_token:'bad'})).status,413);
  await mf.setOptions({...options,bindings:{...options.bindings,UPLOAD_MAX_MB:'500'}});
  assert.equal((await (await request('/api/config')).json()).max_mb,95);
});
test('daily limits are atomic across concurrent requests',async()=>{
  const results=await Promise.all(Array.from({length:8},(_,i)=>reserve({sha256:digest(Buffer.from('unique-'+i))})));
  assert.equal(results.filter(r=>r.status===201).length,5);
  assert.equal(results.filter(r=>r.status===429).length,3);
});
test('expired upload links cannot upload and oversized JSON is rejected',async()=>{
  const ticket=await (await reserve()).json();
  await db.prepare('UPDATE submissions SET expires_at=? WHERE id=?').bind('2000-01-01T00:00:00.000Z',ticket.id).run();
  assert.equal((await upload(ticket)).status,409);
  assert.equal((await reserve({description:'x'.repeat(20000)})).status,413);
});
test('scheduled cleanup removes private objects and contact information',async()=>{
  const ticket=await (await reserve()).json(); await upload(ticket);
  await db.prepare('UPDATE submissions SET expires_at=? WHERE id=?').bind('2000-01-01T00:00:00.000Z',ticket.id).run();
  assert.equal((await request('/__test/cleanup')).status,200);
  const row=await db.prepare('SELECT * FROM submissions WHERE id=?').bind(ticket.id).first();
  assert.equal(row.status,'expired'); assert.equal(row.metadata,'{}'); assert.equal(row.original_filename,'');
  assert.equal(await bucket.head(`pending/${ticket.id}.pdf`),null);
});
