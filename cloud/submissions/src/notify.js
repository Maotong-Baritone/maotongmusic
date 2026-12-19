// Admin email notifications for new submissions, sent through the Cloudflare Email Service
// `send_email` binding. Nothing here may throw into the upload path: callers use
// queueNewSubmission() and processNotifications(), which swallow and record every error.
//
// Configuration (never commit the recipient address):
//   secret NOTIFY_TO          admin recipient, a verified destination address in the account
//   var    NOTIFY_ENABLED     "true" to send; anything else turns notifications off
//   var    NOTIFY_FROM        sender on a domain onboarded to Email Sending
//   var    NOTIFY_FROM_NAME   sender display name
//   var    NOTIFY_SITE_NAME   name shown in the subject, e.g. 【猫桐音乐】
//   binding EMAIL             send_email binding

const HOUR = 3600000, DAY = 24 * HOUR;
export const MAX_ATTEMPTS = 5;
const BACKOFF = [0, 10 * 60000, 30 * 60000, 2 * HOUR, 6 * HOUR];
const LEASE = 10 * 60000;
const STALE_NEW = 48 * HOUR;          // An instant notice this old is dropped; the digest covers it.
const DIGEST_AGE = 24 * HOUR;
const DIGEST_LIST = 30;
const BATCH = 10;
// Errors that a retry cannot fix. The daily digest still lists the submission.
const PERMANENT = new Set(['E_VALIDATION_ERROR','E_FIELD_MISSING','E_TOO_MANY_RECIPIENTS','E_SENDER_NOT_VERIFIED',
  'E_SENDER_DOMAIN_NOT_AVAILABLE','E_SENDER_DOMAIN_NOT_CONFIGURED','E_RECIPIENT_NOT_ALLOWED','E_RECIPIENT_PLAN_RESTRICTED',
  'E_RECIPIENT_SUPPRESSED','E_ACCOUNT_SUSPENDED','E_CONTENT_TOO_LARGE','E_HEADER_NOT_ALLOWED','E_HEADER_USE_API_FIELD',
  'E_HEADER_VALUE_INVALID','E_HEADER_VALUE_TOO_LONG','E_HEADER_NAME_INVALID','E_HEADERS_TOO_LARGE','E_HEADERS_TOO_MANY']);
const EMAIL_RE = /^[^@\s<>"',;]+@[^@\s<>"',;]+\.[^@\s<>"',;]+$/;

function limit(value, fallback, maximum) {
  const n = Number(value);
  return Number.isInteger(n) && n > 0 ? Math.min(n, maximum) : fallback;
}
export function notifyConfig(env) {
  const to = (env.NOTIFY_TO || '').trim(), from = (env.NOTIFY_FROM || '').trim();
  return {
    enabled: env.NOTIFY_ENABLED === 'true' && !!env.EMAIL && EMAIL_RE.test(to) && EMAIL_RE.test(from),
    to, from,
    fromName: oneLine(env.NOTIFY_FROM_NAME || '投稿通知', 60),
    site: oneLine(env.NOTIFY_SITE_NAME || '猫桐音乐', 30),
    hourly: limit(env.NOTIFY_HOURLY_LIMIT, 20, 100),
    daily: limit(env.NOTIFY_DAILY_LIMIT, 60, 300)
  };
}

// ---------- text safety ----------
// User text goes into subjects as one plain line and into HTML only after escaping.
export function oneLine(value, maximum = 120) {
  const s = String(value ?? '').replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g, ' ')
    .replace(/\s+/g, ' ').trim();
  return s.length > maximum ? s.slice(0, maximum - 1) + '…' : s;
}
function plain(value, maximum = 1000) {
  const s = String(value ?? '').replace(/\r\n?/g, '\n')
    .replace(/[\u0000-\u0009\u000b-\u001f\u007f-\u009f\u2028\u2029\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g, ' ')
    .replace(/\n{3,}/g, '\n\n').trim();
  return s.length > maximum ? s.slice(0, maximum - 1) + '…' : s;
}
export function escapeHtml(value) {
  return String(value).replace(/[&<>"'`=\/]/g, c => `&#${c.charCodeAt(0)};`);
}
function scrubError(error) {
  const code = typeof error?.code === 'string' ? error.code : (error?.name || 'Error');
  const message = oneLine(error?.message || '', 200).replace(/[^\s@<>"']+@[^\s@<>"']+/g, '[address]');
  return `${code}: ${message}`.slice(0, 300);
}

// ---------- formatting ----------
export function beijing(iso) {
  if (!iso) return '—';
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit',
    day:'2-digit', hour:'2-digit', minute:'2-digit', hourCycle:'h23'}).formatToParts(new Date(iso)).map(p => [p.type, p.value]));
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}`;
}
export function beijingDate(ms) { return beijing(new Date(ms).toISOString()).slice(0, 10); }
function beijingHour(ms) { return (new Date(ms).getUTCHours() + 8) % 24; }
function size(bytes) {
  const n = Number(bytes) || 0;
  if (n >= 1024 * 1024) return `${(n / 1024 / 1024).toFixed(1)} MB`;
  if (n >= 1024) return `${Math.round(n / 1024)} KB`;
  return `${n} B`;
}
export function waited(fromIso, now) {
  const hours = Math.max(0, Math.floor((now - Date.parse(fromIso)) / HOUR));
  return hours >= 24 ? `${Math.floor(hours / 24)} 天 ${hours % 24} 小时` : `${hours} 小时`;
}
function meta(row) {
  try { const m = JSON.parse(row.metadata || '{}'); return m && typeof m === 'object' ? m : {}; } catch { return {}; }
}
function workLabel(m) {
  const composer = oneLine(m.composer, 60), title = oneLine(m.title, 80) || '（未填曲名）';
  return `${composer}《${title}》`;
}
const REVIEW_HINT = '在电脑上双击项目中的“启动管理工具.bat”，登录后台 → 投稿审核 → 接收云端投稿／同步审核状态，然后打开投稿详情预审和审核。';

function layout(site, heading, intro, inner, footer) {
  return `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escapeHtml(heading)}</title></head>
<body style="margin:0;padding:0;background:#f4f1ec;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f1ec;"><tr><td align="center" style="padding:20px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:12px;font-family:-apple-system,'PingFang SC','Microsoft YaHei','Helvetica Neue',Arial,sans-serif;color:#2b2622;">
<tr><td style="padding:22px 22px 6px;font-size:13px;color:#8a7a6a;letter-spacing:1px;">${escapeHtml(site)}</td></tr>
<tr><td style="padding:0 22px 6px;font-size:20px;line-height:1.4;font-weight:600;">${escapeHtml(heading)}</td></tr>
<tr><td style="padding:0 22px 14px;font-size:14px;line-height:1.6;color:#5b5048;">${intro}</td></tr>
<tr><td style="padding:0 22px;">${inner}</td></tr>
<tr><td style="padding:16px 22px 22px;font-size:13px;line-height:1.7;color:#6b5f55;">${footer}</td></tr>
</table>
<div style="max-width:560px;padding:12px 8px;font-size:12px;line-height:1.6;color:#9a8e84;font-family:Arial,sans-serif;">此邮件由投稿服务自动发送给网站管理员，不含附件、投稿人联系方式或文件链接。</div>
</td></tr></table></body></html>`;
}
function rows(pairs) {
  return `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid #eee5dc;font-size:15px;line-height:1.5;">${pairs.map(([k, v]) =>
    `<tr><td style="padding:9px 0;border-bottom:1px solid #eee5dc;color:#8a7a6a;width:6.5em;vertical-align:top;white-space:nowrap;">${escapeHtml(k)}</td><td style="padding:9px 0 9px 10px;border-bottom:1px solid #eee5dc;word-break:break-word;white-space:pre-wrap;">${escapeHtml(v)}</td></tr>`).join('')}</table>`;
}

export function newSubmissionEmail(row, pendingTotal, cfg) {
  const m = meta(row);
  const pairs = [
    ['曲名', oneLine(m.title, 200) || '—'],
    ['作曲家', oneLine(m.composer, 200) || '—'],
    ['投稿人昵称', oneLine(m.submitter_name, 100) || '—'],
    ['乐谱分类', oneLine(m.category, 100) || '—'],
    ['演唱语言', oneLine(m.language, 100) || '未填写'],
    ['来源及版本', plain(m.source, 1000) || '—'],
    ['文件大小', size(row.expected_size)],
    ['投稿时间', `${beijing(row.uploaded_at)}（北京时间）`],
    ['待审核总数', `${pendingTotal} 份`]
  ];
  const subject = oneLine(`【${cfg.site}】收到新的乐谱投稿｜${workLabel(m)}`, 200);
  const text = [`${cfg.site}：收到新的乐谱投稿`, '', ...pairs.map(([k, v]) => `${k}：${v}`), '', '如何审核：', REVIEW_HINT, '',
    '此邮件由投稿服务自动发送，不含附件、投稿人联系方式或文件链接。'].join('\n');
  const html = layout(cfg.site, '收到新的乐谱投稿', '文件已上传并通过云端校验，正在等待审核。', rows(pairs),
    `<strong style="color:#2b2622;">如何审核</strong><br>${escapeHtml(REVIEW_HINT)}`);
  return {subject, text, html};
}

export function digestEmail(list, overdueTotal, pendingTotal, now, cfg) {
  const items = list.map(row => {
    const m = meta(row);
    return {title: oneLine(m.title, 120) || '（未填曲名）', composer: oneLine(m.composer, 120) || '—',
      at: beijing(row.uploaded_at), wait: waited(row.uploaded_at, now), local: !!row.imported_at};
  });
  const more = overdueTotal - items.length;
  const subject = oneLine(`【${cfg.site}】${overdueTotal} 份投稿超过 24 小时未审核`, 200);
  const text = [`${cfg.site}：有 ${overdueTotal} 份投稿等待审核超过 24 小时（当前待审核共 ${pendingTotal} 份）。`, '',
    ...items.map((it, i) => `${i + 1}. ${it.composer}《${it.title}》\n   投稿：${it.at}（北京时间）｜已等待 ${it.wait}${it.local ? '｜已接收到本地' : ''}`),
    ...(more > 0 ? ['', `另有 ${more} 份未列出，请在管理工具中查看。`] : []),
    '', '如何审核：', REVIEW_HINT, '', '审核完成并同步后，这些投稿不再出现在提醒中。'].join('\n');
  const cards = items.map(it => `<tr><td style="padding:11px 0;border-bottom:1px solid #eee5dc;">
<div style="font-size:15px;line-height:1.5;font-weight:600;word-break:break-word;">${escapeHtml(it.composer)}《${escapeHtml(it.title)}》</div>
<div style="font-size:13px;line-height:1.6;color:#8a7a6a;">投稿 ${escapeHtml(it.at)} ｜ 已等待 <span style="color:#b4572e;">${escapeHtml(it.wait)}</span>${it.local ? ' ｜ 已接收到本地' : ''}</div></td></tr>`).join('');
  const inner = `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-top:1px solid #eee5dc;">${cards}</table>` +
    (more > 0 ? `<p style="font-size:13px;color:#8a7a6a;">另有 ${more} 份未列出，请在管理工具中查看。</p>` : '');
  const html = layout(cfg.site, `${overdueTotal} 份投稿超过 24 小时未审核`,
    `当前待审核共 ${pendingTotal} 份。时间均为北京时间。`, inner,
    `<strong style="color:#2b2622;">如何审核</strong><br>${escapeHtml(REVIEW_HINT)}<br>审核完成并同步后，这些投稿不再出现在提醒中。`);
  return {subject, text, html};
}

// ---------- queue ----------
// Called once, right after an upload is committed as pending. Never throws.
export async function queueNewSubmission(env, id, now = Date.now()) {
  try {
    if (!notifyConfig(env).enabled) return false;
    const iso = new Date(now).toISOString();
    const result = await env.DB.prepare(`INSERT OR IGNORE INTO notifications(key,kind,submission_id,status,attempts,next_attempt_at,created_at,updated_at)
      VALUES(?,'new',?,'queued',0,?,?,?)`).bind(`new:${id}`, id, iso, iso, iso).run();
    return result.meta.changes === 1;
  } catch (error) {
    console.error('notify queue failed', scrubError(error));
    return false;
  }
}

async function claim(env, key, now) {
  const iso = new Date(now).toISOString();
  return env.DB.prepare(`UPDATE notifications SET status='sending',attempts=attempts+1,lease_until=?,updated_at=?
    WHERE key=? AND attempts<? AND ((status='queued' AND next_attempt_at<=?) OR (status='sending' AND lease_until<?)) RETURNING *`)
    .bind(new Date(now + LEASE).toISOString(), iso, key, MAX_ATTEMPTS, iso, iso).first();
}
async function finish(env, key, status, now, {error = '', messageId = null} = {}) {
  const iso = new Date(now).toISOString();
  await env.DB.prepare(`UPDATE notifications SET status=?,lease_until=NULL,updated_at=?,last_error=?,
    sent_at=CASE WHEN ?='sent' THEN ? ELSE sent_at END,message_id=COALESCE(?,message_id) WHERE key=?`)
    .bind(status, iso, error, status, iso, messageId, key).run();
}
async function defer(env, key, until, now, error, refund = false) {
  await env.DB.prepare(`UPDATE notifications SET status='queued',lease_until=NULL,next_attempt_at=?,updated_at=?,last_error=?,
    attempts=attempts-? WHERE key=?`).bind(new Date(until).toISOString(), new Date(now).toISOString(), error, refund ? 1 : 0, key).run();
}

async function send(env, cfg, message) {
  const result = await env.EMAIL.send({
    to: cfg.to, from: {email: cfg.from, name: cfg.fromName},
    subject: message.subject, text: message.text, html: message.html
  });
  return typeof result?.messageId === 'string' ? result.messageId.slice(0, 200) : null;
}

async function pendingTotal(env) {
  return (await env.DB.prepare("SELECT COUNT(*) AS n FROM submissions WHERE status='pending'").first())?.n ?? 0;
}
async function overdue(env, now) {
  const cutoff = new Date(now - DIGEST_AGE).toISOString();
  const [count, list] = await Promise.all([
    env.DB.prepare("SELECT COUNT(*) AS n FROM submissions WHERE status='pending' AND uploaded_at IS NOT NULL AND uploaded_at<=?").bind(cutoff).first(),
    env.DB.prepare(`SELECT id,metadata,uploaded_at,imported_at FROM submissions WHERE status='pending' AND uploaded_at IS NOT NULL AND uploaded_at<=?
      ORDER BY uploaded_at,id LIMIT ?`).bind(cutoff, DIGEST_LIST).all()
  ]);
  return {total: count?.n ?? 0, list: list.results};
}

// Build the message for a claimed row, or return a reason to skip it.
async function compose(env, cfg, row, now) {
  if (row.kind === 'new') {
    if (now - Date.parse(row.created_at) > STALE_NEW) return {skip: '超过48小时未能发出，改由每日汇总提醒'};
    const submission = await env.DB.prepare('SELECT * FROM submissions WHERE id=?').bind(row.submission_id).first();
    if (!submission || submission.status !== 'pending') return {skip: '投稿已不在待审核状态'};
    const sentRecently = await env.DB.prepare(`SELECT
        SUM(CASE WHEN sent_at>? THEN 1 ELSE 0 END) AS hour, COUNT(*) AS day
      FROM notifications WHERE kind='new' AND key<>? AND sent_at>?`)
      .bind(new Date(now - HOUR).toISOString(), row.key, new Date(now - DAY).toISOString()).first();
    if ((sentRecently?.day ?? 0) >= cfg.daily) return {skip: '超过每日即时通知上限，改由每日汇总提醒'};
    if ((sentRecently?.hour ?? 0) >= cfg.hourly) return {defer: now + 15 * 60000, reason: '超过每小时通知上限，稍后发送'};
    return {message: newSubmissionEmail(submission, await pendingTotal(env), cfg)};
  }
  const {total, list} = await overdue(env, now);
  if (!total) return {skip: '没有超过24小时的待审核投稿'};
  return {message: digestEmail(list, total, await pendingTotal(env), now, cfg)};
}

async function deliver(env, cfg, key, now) {
  const row = await claim(env, key, now);
  if (!row) return 'busy';
  let plan;
  try { plan = await compose(env, cfg, row, now); }
  catch (error) {
    await defer(env, key, now + BACKOFF[Math.min(row.attempts, BACKOFF.length - 1)], now, scrubError(error));
    return 'retry';
  }
  if (plan.skip) { await finish(env, key, 'skipped', now, {error: plan.skip}); return 'skipped'; }
  if (plan.defer) { await defer(env, key, plan.defer, now, plan.reason, true); return 'deferred'; }
  try {
    const messageId = await send(env, cfg, plan.message);
    await finish(env, key, 'sent', now, {messageId});
    return 'sent';
  } catch (error) {
    const detail = scrubError(error);
    console.error('notify send failed', key, detail);
    const permanent = error instanceof TypeError || PERMANENT.has(error?.code);
    if (permanent || row.attempts >= MAX_ATTEMPTS) { await finish(env, key, 'failed', now, {error: detail}); return 'failed'; }
    await defer(env, key, now + BACKOFF[Math.min(row.attempts, BACKOFF.length - 1)], now, detail);
    return 'retry';
  }
}

// Daily reminder at 09:00 Beijing (first cron tick of 09:00–11:59, at most once per Beijing day).
async function scheduleDigest(env, now) {
  const hour = beijingHour(now);
  if (hour < 9 || hour >= 12) return null;
  const key = `digest:${beijingDate(now)}`, iso = new Date(now).toISOString();
  const {total} = await overdue(env, now);
  // An empty day is recorded as skipped so later ticks that morning stay silent.
  const result = await env.DB.prepare(`INSERT OR IGNORE INTO notifications(key,kind,status,attempts,next_attempt_at,last_error,created_at,updated_at)
    VALUES(?,'digest',?,0,?,?,?,?)`).bind(key, total ? 'queued' : 'skipped', iso, total ? '' : '没有超过24小时的待审核投稿', iso, iso).run();
  return result.meta.changes === 1 ? key : null;
}

// Runs from waitUntil after an upload and from every cron tick. Never throws.
export async function processNotifications(env, {now = Date.now(), only = null, digest = true} = {}) {
  const outcome = {};
  try {
    const cfg = notifyConfig(env);
    if (!cfg.enabled) return outcome;
    if (digest && !only) await scheduleDigest(env, now);
    const iso = new Date(now).toISOString();
    // Rows whose lease expired after the final attempt are closed instead of retried.
    await env.DB.prepare(`UPDATE notifications SET status='failed',lease_until=NULL,updated_at=?,
      last_error=CASE WHEN last_error='' THEN '发送中断且已达重试上限' ELSE last_error END
      WHERE status='sending' AND lease_until<? AND attempts>=?`).bind(iso, iso, MAX_ATTEMPTS).run();
    const keys = only ? [only] : (await env.DB.prepare(`SELECT key FROM notifications
      WHERE (status='queued' AND next_attempt_at<=?) OR (status='sending' AND lease_until<?) ORDER BY created_at LIMIT ?`)
      .bind(iso, iso, BATCH).all()).results.map(r => r.key);
    for (const key of keys) {
      try { outcome[key] = await deliver(env, cfg, key, now); }
      catch (error) { console.error('notify failed', key, scrubError(error)); outcome[key] = 'error'; }
    }
  } catch (error) {
    console.error('notify run failed', scrubError(error));
  }
  return outcome;
}

export async function cleanupNotifications(env, now = Date.now()) {
  try {
    await env.DB.prepare("DELETE FROM notifications WHERE created_at<? AND status IN ('sent','failed','skipped')")
      .bind(new Date(now - 120 * DAY).toISOString()).run();
  } catch (error) {
    console.error('notify cleanup failed', scrubError(error));
  }
}
