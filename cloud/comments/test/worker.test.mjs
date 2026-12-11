import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {test} from 'node:test';

const require = createRequire(new URL('../../submissions/package.json', import.meta.url));
const {Miniflare} = require('miniflare');
const {MockAgent} = require('undici');
const origin = 'https://maotong.me';
const service = 'https://comments.maotong.me';
const adminToken = 'test-administrator-credential-at-least-32';
const authorToken = 'a'.repeat(64);
const revision = 'b'.repeat(64);
const first = 'fd3da659-7819-5c63-9a27-be738c21a9c0';
const second = 'fd7e5324-69f3-446c-b1cd-6711e1fbe9b1';
const scorePath = id => `/scores/${id}/comments`;

async function fixture(t) {
  const mock = new MockAgent();
  mock.disableNetConnect();
  let scores = [first, second];
  let challenge = {success: true, hostname: 'maotong.me', action: 'score_comment'};
  mock.get('https://scores.maotong.me').intercept({path: '/website/current.json'}).reply(200, () => ({
    schema_version: 1, revision, key: `website/releases/${revision}.json`, comment_score_ids: scores
  })).persist();
  mock.get('https://challenges.cloudflare.com').intercept({path: '/turnstile/v0/siteverify', method: 'POST'})
    .reply(200, () => challenge).persist();
  const mf = new Miniflare({
    compatibilityDate: '2026-08-01', modules: true,
    scriptPath: fileURLToPath(new URL('../src/worker.mjs', import.meta.url)), fetchMock: mock,
    bindings: {PUBLIC_ORIGIN: origin, SERVICE_ORIGIN: service, CATALOG_POINTER: 'https://scores.maotong.me/website/current.json',
      ADMIN_TOKEN: adminToken, TURNSTILE_SECRET: 'fake-secret', TURNSTILE_SITE_KEY: 'fake-site-key', RATE_SECRET: 'r'.repeat(40)},
    d1Databases: ['DB'], ratelimits: {WRITE_BURST: {namespace_id: '1', simple: {limit: 100, period: 60}}}
  });
  t.after(async () => { await mf.dispose(); await mock.close(); });
  const db = await mf.getD1Database('DB');
  const schema = await readFile(new URL('../migrations/0001_comments.sql', import.meta.url), 'utf8');
  await db.batch(schema.split(';').filter(sql => sql.trim()).map(sql => db.prepare(sql)));
  function request(path, {method = 'GET', data, headers = {}} = {}) {
    const options = {method, headers: {...headers}};
    if (data !== undefined) {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(data);
    }
    return mf.dispatchFetch(`${service}/score-comments/api${path}`, options);
  }
  function submit(id = first, changes = {}, headers = {}) {
    return request(scorePath(id), {method: 'POST',
      data: {nickname: '合唱读者', body: '<b>第 2 页</b>', kind: 'correction', token: authorToken, challenge: 'fake-token', ...changes},
      headers: {Origin: origin, 'CF-Connecting-IP': '192.0.2.9', ...headers}});
  }
  function admin(id, status, action) {
    return request(id ? `/admin/comments/${id}` : '/admin/comments', {
      method: id ? 'POST' : 'GET', data: id ? {status, action} : undefined,
      headers: {Authorization: `Bearer ${adminToken}`}
    });
  }
  return {db, request, submit, admin, delist: () => { scores = [second]; },
    setChallenge: value => { challenge = value; }};
}

test('cloud moderation, per-edition visibility, hiding and permanent withdrawal', async t => {
  const {db, request, submit, admin, delist} = await fixture(t);
  const preflight = await request(scorePath(first), {method: 'OPTIONS', headers: {Origin: origin}});
  assert.equal(preflight.status, 204);
  assert.equal(preflight.headers.get('Access-Control-Allow-Origin'), origin);
  assert.equal((await request(scorePath(first), {method: 'OPTIONS', headers: {Origin: 'https://other.example'}})).status, 403);
  assert.equal((await request('/admin/comments')).status, 401);
  const submitted = await submit();
  assert.equal(submitted.status, 201, await submitted.clone().text());
  assert.equal(submitted.headers.get('Access-Control-Allow-Origin'), origin);
  const {id} = await submitted.json();
  const replay = await submit(first, {challenge: '', body: '新草稿'});
  assert.deepEqual(await replay.json(), {id, status: '待审核', previous: true});
  assert.equal((await submit(second)).status, 409);
  assert.deepEqual((await (await request(scorePath(first))).json()).comments, []);
  assert.equal((await (await admin()).json()).comments[0].id, id);
  assert.equal((await admin(id, 'pending', 'approved')).status, 200);
  const listed = await request(scorePath(first));
  assert.equal(listed.headers.get('Cache-Control'), 'no-store');
  const {comments} = await listed.json();
  assert.equal(comments[0].body, '<b>第 2 页</b>');
  assert.deepEqual(Object.keys(comments[0]).sort(), ['body', 'created_at', 'kind', 'nickname']);
  assert.deepEqual((await (await request(scorePath(second))).json()).comments, []);
  assert.equal((await admin(id, 'approved', 'hidden')).status, 200);
  assert.deepEqual((await (await request(scorePath(first))).json()).comments, []);
  assert.equal((await admin(id, 'hidden', 'pending')).status, 200);
  delist();
  assert.equal((await request(scorePath(first))).status, 404);
  assert.equal((await submit()).status, 404);
  assert.equal((await admin(id, 'pending', 'approved')).status, 409);

  const path = `/receipts/${id}`;
  const author = {Authorization: `Bearer ${authorToken}`};
  assert.equal((await request(path, {method: 'DELETE', headers: author})).status, 403);
  assert.equal((await request(path, {method: 'DELETE', headers: {Origin: origin, Authorization: `Bearer ${'c'.repeat(64)}`}})).status, 404);
  for (let retry = 0; retry < 2; retry++) {
    const withdrawn = await request(path, {method: 'DELETE', headers: {Origin: origin, ...author}});
    assert.deepEqual(await withdrawn.json(), {status: '已删除', deleted: true});
  }
  assert.equal((await admin(id, 'pending', 'rejected')).status, 409);
  assert.deepEqual(await db.prepare('SELECT nickname, body, kind FROM comments WHERE id = ?').bind(id).first(),
    {nickname: null, body: null, kind: null});
  const next = await submit(second, {token: 'd'.repeat(64)});
  const nextId = (await next.json()).id;
  assert.equal((await admin(nextId, 'pending', 'deleted')).status, 200);
  assert.deepEqual(await db.prepare('SELECT nickname, body, kind FROM comments WHERE id = ?').bind(nextId).first(),
    {nickname: null, body: null, kind: null});
});

test('challenge must match hostname and action, and per-IP daily quota is enforced', async t => {
  const {db, submit, setChallenge} = await fixture(t);
  assert.equal((await submit(first, {}, {Origin: 'https://other.example'})).status, 403);
  setChallenge({success: true, hostname: 'other.example', action: 'score_comment'});
  assert.equal((await submit()).status, 400);
  setChallenge({success: true, hostname: 'maotong.me', action: 'score_submit'});
  assert.equal((await submit()).status, 400);
  setChallenge({success: true, hostname: 'maotong.me', action: 'score_comment'});
  assert.equal((await submit(first, {body: 'https://example.com'})).status, 400);
  assert.equal((await submit(first, {body: 'x'.repeat(9000)})).status, 413);
  for (let index = 0; index < 8; index++) {
    assert.equal((await submit(first, {token: index.toString(16).repeat(64)})).status, 201);
  }
  assert.equal((await submit()).status, 429);
  const {results} = await db.prepare('SELECT scope, count FROM comment_quotas').all();
  assert.equal(results.length, 2);
  assert.ok(results.every(row => row.count === 8 && /^(all|[0-9a-f]{64})$/.test(row.scope)));
});
