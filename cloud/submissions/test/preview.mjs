// Local visual QA only. Never referenced by wrangler.json or deployed.
import {Miniflare} from 'miniflare';
import {readFile} from 'node:fs/promises';
import path from 'node:path';
const mf=new Miniflare({
  host:'127.0.0.1',port:8788,compatibilityDate:'2026-08-01',
  modules:[
    {type:'ESModule',path:path.resolve('preview-entry.js'),contents:"import {createHandler} from './src/worker.js'; export default createHandler({checkToken:async(_r,_e,t)=>!!t});"},
    {type:'ESModule',path:path.resolve('src/worker.js'),contents:await readFile('src/worker.js','utf8')},
    {type:'ESModule',path:path.resolve('src/notify.js'),contents:await readFile('src/notify.js','utf8')}
  ],
  bindings:{PUBLIC_ORIGIN:'http://127.0.0.1:8788',ADMIN_TOKEN:'local-preview-token-not-used-in-production',TURNSTILE_SECRET:'local-preview-only',TURNSTILE_SITE_KEY:'1x00000000000000000000AA'},
  assets:{directory:path.resolve('public'),binding:'ASSETS',routerConfig:{has_user_worker:true,static_routing:{user_worker:['/api/*']}}},
  d1Databases:['DB'],r2Buckets:['PENDING']
});
const db=await mf.getD1Database('DB');
await db.batch((await readFile('migrations/0001_submissions.sql','utf8')).split(';').filter(s=>s.trim()).map(s=>db.prepare(s)));
console.log('LOCAL QA ONLY:',String(await mf.ready));
process.on('SIGINT',async()=>{await mf.dispose();process.exit();});
