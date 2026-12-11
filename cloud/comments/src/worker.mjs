const PREFIX = '/score-comments/api';
const ID = '[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}';
const UUID = new RegExp(`^${ID}$`);
const TOKEN = /^[a-f0-9]{64}$/;
const SCORE = new RegExp(`^${PREFIX}/scores/(${ID})/comments$`);
const RECEIPT = new RegExp(`^${PREFIX}/receipts/(${ID})$`);
const ADMIN_COMMENT = new RegExp(`^${PREFIX}/admin/comments/(${ID})$`);
const KINDS = {edition: '版本补充', experience: '使用心得', correction: '谱面纠错'};
const STATES = {pending: '待审核', approved: '已公开', rejected: '未通过', hidden: '已隐藏', deleted: '已删除'};
const ACTIONS = {
  pending: ['approved', 'rejected', 'deleted'], approved: ['hidden', 'deleted'],
  hidden: ['pending', 'deleted'], rejected: ['pending', 'deleted']
};
const PAGE_SIZE = 20;
const UPDATED = "updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')";
const ERASE = `status = 'deleted', nickname = NULL, kind = NULL, body = NULL, ${UPDATED}`;
const encoder = new TextEncoder();

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}

function json(value, status = 200) {
  return Response.json(value, {status, headers: {
    'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff'
  }});
}

function text(value, max) {
  if (typeof value !== 'string') return '';
  const trimmed = value.trim();
  return trimmed.length <= max && !/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]|https?:\/\/|www\./iu.test(trimmed) ? trimmed : '';
}

async function payload(request) {
  if (!/^application\/json(?:;|$)/i.test(request.headers.get('Content-Type') || '') || !request.body) {
    throw new HttpError(415, '请使用 JSON 提交留言。');
  }
  const limit = 8192;
  const reader = request.body.getReader();
  const bytes = new Uint8Array(limit);
  let length = 0;
  for (;;) {
    const {done, value} = await reader.read();
    if (done) break;
    if (length + value.length > limit) {
      await reader.cancel();
      throw new HttpError(413, '留言资料过长。');
    }
    bytes.set(value, length);
    length += value.length;
  }
  try {
    const data = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(bytes.subarray(0, length)));
    if (!data || Array.isArray(data) || typeof data !== 'object') throw new Error();
    return data;
  } catch {
    throw new HttpError(400, '请检查留言格式。');
  }
}

const hex = bytes => Array.from(new Uint8Array(bytes), byte => byte.toString(16).padStart(2, '0')).join('');
const digest = async value => hex(await crypto.subtle.digest('SHA-256', encoder.encode(value)));
const bearer = request => /^Bearer ([A-Za-z0-9_-]{32,128})$/.exec(request.headers.get('Authorization') || '')?.[1] || '';

async function requireAdmin(request, env) {
  const key = bearer(request);
  if (!key || !env.ADMIN_TOKEN || env.ADMIN_TOKEN.length < 32) throw new HttpError(401, '需要管理员授权。');
  const [actual, expected] = await Promise.all([digest(key), digest(env.ADMIN_TOKEN)]);
  let difference = 0;
  for (let i = 0; i < expected.length; i++) difference |= actual.charCodeAt(i) ^ expected.charCodeAt(i);
  if (difference !== 0) throw new HttpError(401, '需要管理员授权。');
}

function requireOrigin(request, env) {
  if (request.headers.get('Origin') !== env.PUBLIC_ORIGIN) throw new HttpError(403, '请从本站页面提交。');
}

async function publishedIds(env) {
  const response = await fetch(env.CATALOG_POINTER, {cache: 'no-store', redirect: 'manual', signal: AbortSignal.timeout(5000)});
  if (!response.ok) throw new HttpError(503, '暂时无法核对乐谱的发布状态。');
  const pointer = await response.json();
  if (pointer.schema_version !== 1 || !/^[a-f0-9]{64}$/.test(pointer.revision) ||
      pointer.key !== `website/releases/${pointer.revision}.json`) {
    throw new HttpError(503, '暂时无法核对乐谱的发布状态。');
  }
  return Array.isArray(pointer.comment_score_ids) ? pointer.comment_score_ids.filter(id => typeof id === 'string' && UUID.test(id)) : [];
}

async function verifyChallenge(request, env, value) {
  const result = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', {
    method: 'POST', redirect: 'manual', signal: AbortSignal.timeout(6000),
    body: new URLSearchParams({secret: env.TURNSTILE_SECRET, response: value,
      remoteip: request.headers.get('CF-Connecting-IP')})
  });
  if (!result.ok) throw new HttpError(503, '验证服务暂时不可用。');
  const verification = await result.json();
  return verification.success === true && verification.action === 'score_comment' &&
    verification.hostname === new URL(env.PUBLIC_ORIGIN).hostname;
}

function postingEnabled(env) {
  return !!(env.TURNSTILE_SITE_KEY && env.TURNSTILE_SECRET && env.RATE_SECRET?.length >= 32 &&
    /^[A-Za-z0-9_-]{32,128}$/.test(env.ADMIN_TOKEN || '') && env.WRITE_BURST);
}

async function quota(env, day, scope, limit) {
  const row = await env.DB.prepare(`INSERT INTO comment_quotas (day, scope, count) VALUES (?, ?, 1)
    ON CONFLICT (day, scope) DO UPDATE SET count = count + 1 WHERE count < ? RETURNING count`)
    .bind(day, scope, limit).first();
  if (!row) throw new HttpError(429, '今天的留言提交次数已达上限，请明天再试。');
}

async function dailyQuota(env, ip) {
  const day = new Date().toISOString().slice(0, 10);
  const key = await crypto.subtle.importKey('raw', encoder.encode(env.RATE_SECRET), {name: 'HMAC', hash: 'SHA-256'}, false, ['sign']);
  const ipKey = hex(await crypto.subtle.sign('HMAC', key, encoder.encode(`${day}:${ip}`)));
  await quota(env, day, ipKey, 8);
  await quota(env, day, 'all', 120);
}

function pageOffset(url) {
  const page = Number(url.searchParams.get('page'));
  return Number.isSafeInteger(page) && page > 0 ? (Math.min(page, 10000) - 1) * PAGE_SIZE : 0;
}

async function publicList(env, scoreId, url) {
  const {results} = await env.DB.prepare(`SELECT nickname, kind, body, created_at FROM comments
    WHERE score_id = ? AND status = 'approved' ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?`)
    .bind(scoreId, PAGE_SIZE + 1, pageOffset(url)).all();
  return json({comments: results.slice(0, PAGE_SIZE).map(row => ({...row, kind: KINDS[row.kind]})),
    more: results.length > PAGE_SIZE, site_key: postingEnabled(env) ? env.TURNSTILE_SITE_KEY : null});
}

async function submit(request, env, scoreId) {
  if (!postingEnabled(env)) throw new HttpError(503, '留言暂时仅供阅读。');
  const ip = request.headers.get('CF-Connecting-IP');
  if (!ip) throw new HttpError(403, '暂时无法验证这次请求。');
  if (!(await env.WRITE_BURST.limit({key: ip})).success) throw new HttpError(429, '提交过于频繁，请稍后再试。');
  const data = await payload(request);
  const nickname = text(data.nickname, 30);
  const body = text(data.body, 600);
  if (!nickname || !body || typeof data.kind !== 'string' || !Object.hasOwn(KINDS, data.kind) ||
      typeof data.token !== 'string' || !TOKEN.test(data.token)) {
    throw new HttpError(400, '请填写昵称、类型和正文，并使用无链接的纯文字。');
  }
  const hash = await digest(data.token);
  const lookup = () => env.DB.prepare('SELECT id, score_id, status, nickname, kind, body FROM comments WHERE token_hash = ?').bind(hash).first();
  const receipt = (row, status) => {
    if (row.score_id !== scoreId) throw new HttpError(409, '这次提交对应另一份乐谱，请重新打开详情。');
    return json({id: row.id, status: STATES[row.status],
      previous: row.nickname !== nickname || row.kind !== data.kind || row.body !== body}, status);
  };
  const previous = await lookup();
  if (previous) return receipt(previous, 200);
  if (typeof data.challenge !== 'string' || !data.challenge || data.challenge.length > 2048 ||
      !await verifyChallenge(request, env, data.challenge)) {
    throw new HttpError(400, '验证码未通过，请重新验证。');
  }
  await dailyQuota(env, ip);
  const row = await env.DB.prepare(`INSERT INTO comments (id, score_id, token_hash, nickname, kind, body)
    VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(token_hash) DO NOTHING RETURNING id, score_id, status, nickname, kind, body`)
    .bind(crypto.randomUUID(), scoreId, hash, nickname, data.kind, body).first();
  return row ? receipt(row, 201) : receipt(await lookup(), 200);
}

async function manageReceipt(request, env, id) {
  const token = bearer(request);
  if (!TOKEN.test(token)) throw new HttpError(404, '留言管理链接无效。');
  const hash = await digest(token);
  const read = env.DB.prepare('SELECT status FROM comments WHERE id = ? AND token_hash = ?').bind(id, hash);
  let row;
  if (request.method === 'DELETE') {
    requireOrigin(request, env);
    const [, result] = await env.DB.batch([
      env.DB.prepare(`UPDATE comments SET ${ERASE} WHERE id = ? AND token_hash = ? AND status != 'deleted'`).bind(id, hash), read
    ]);
    row = result.results[0];
  } else {
    row = await read.first();
  }
  if (!row) throw new HttpError(404, '留言管理链接无效。');
  return json({status: STATES[row.status], deleted: row.status === 'deleted'});
}

async function adminList(env, url) {
  const status = url.searchParams.get('status') || 'pending';
  if (!Object.hasOwn(STATES, status)) throw new HttpError(400, '留言状态无效。');
  const {results} = await env.DB.prepare(`SELECT id, score_id, nickname, kind, body, status, created_at
    FROM comments WHERE status = ? ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?`)
    .bind(status, PAGE_SIZE + 1, pageOffset(url)).all();
  return json({comments: results.slice(0, PAGE_SIZE), more: results.length > PAGE_SIZE});
}

async function moderate(request, env, id) {
  const {status, action} = await payload(request);
  if (typeof status !== 'string' || !Object.hasOwn(ACTIONS, status) || !ACTIONS[status].includes(action)) {
    throw new HttpError(400, '留言审核操作无效。');
  }
  if (action === 'approved') {
    const row = await env.DB.prepare('SELECT score_id FROM comments WHERE id = ?').bind(id).first();
    if (!row) throw new HttpError(404, '找不到留言。');
    if (!(await publishedIds(env)).includes(row.score_id)) throw new HttpError(409, '这份谱已下架或退出试点。');
  }
  const result = action === 'deleted'
    ? await env.DB.prepare(`UPDATE comments SET ${ERASE} WHERE id = ? AND status = ?`).bind(id, status).run()
    : await env.DB.prepare(`UPDATE comments SET status = ?, ${UPDATED} WHERE id = ? AND status = ?`).bind(action, id, status).run();
  if (!result.meta.changes) throw new HttpError(409, '留言状态已变化，请重新核对。');
  return json({status: STATES[action]});
}

export default {
    async fetch(request, env) {
      const url = new URL(request.url);
      const score = SCORE.exec(url.pathname);
      const receipt = RECEIPT.exec(url.pathname);
      const crossOrigin = (score || receipt) && request.headers.get('Origin') === env.PUBLIC_ORIGIN;
      const cors = response => {
        if (score || receipt) response.headers.set('Vary', 'Origin');
        if (crossOrigin) response.headers.set('Access-Control-Allow-Origin', env.PUBLIC_ORIGIN);
        return response;
      };
      try {
        if (url.origin !== env.SERVICE_ORIGIN) throw new HttpError(404, '找不到留言接口。');
        const path = url.pathname;
        const method = request.method;
        if (method === 'OPTIONS' && (score || receipt)) {
          requireOrigin(request, env);
          return cors(new Response(null, {status: 204, headers: {
            'Access-Control-Allow-Methods': score ? 'GET, POST' : 'GET, DELETE',
            'Access-Control-Allow-Headers': score ? 'Content-Type' : 'Authorization',
            'Access-Control-Max-Age': '600', 'Cache-Control': 'no-store'
          }}));
        }
        if (score && (method === 'GET' || method === 'POST')) {
          if (method === 'POST') requireOrigin(request, env);
          if (!(await publishedIds(env)).includes(score[1])) throw new HttpError(404, '这份谱暂未开放留言。');
          return cors(await (method === 'GET' ? publicList(env, score[1], url) : submit(request, env, score[1])));
        }
        if (receipt && (method === 'GET' || method === 'DELETE')) return cors(await manageReceipt(request, env, receipt[1]));
        const comment = ADMIN_COMMENT.exec(path);
        if ((path === `${PREFIX}/admin/comments` && method === 'GET') || (comment && method === 'POST')) {
          await requireAdmin(request, env);
          return await (comment ? moderate(request, env, comment[1]) : adminList(env, url));
        }
        throw new HttpError(404, '找不到留言接口。');
      } catch (error) {
        if (error instanceof HttpError) return cors(json({error: error.message}, error.status));
        console.error('Score comments request failed', error.name);
        return cors(json({error: '留言服务暂时不可用，请稍后再试。'}, 503));
      }
    },
    async scheduled(_controller, env) {
      await env.DB.prepare("DELETE FROM comment_quotas WHERE day < date('now', '-1 day')").run();
    }
};
