"""Loopback-only preview of moderated comments on individual score editions."""

import hashlib
import json
import os
import re
import sqlite3
import uuid
from contextlib import closing, contextmanager
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener

from flask import (Blueprint, abort, flash, jsonify, redirect, render_template,
                   request, send_from_directory, url_for)

from tools.build_pages import PUBLIC_DIRECTORIES, PUBLIC_FILES
from website_sync import COMMENT_PILOT_IDS as PILOT_IDS
from cloud_submissions import NoRedirect


KINDS = {'edition': '版本补充', 'experience': '使用心得', 'correction': '谱面纠错'}
STATES = {'pending': '待审核', 'approved': '已公开', 'rejected': '未通过',
          'hidden': '已隐藏', 'deleted': '已删除'}
TOKEN = re.compile(r'[0-9a-f]{64}')
LINK = re.compile(r'https?://|www\.', re.IGNORECASE)
CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]')
PAGE_SIZE = 20
SCHEMA = '''
CREATE TABLE IF NOT EXISTS comments (
    id TEXT PRIMARY KEY,
    score_id TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    nickname TEXT,
    kind TEXT,
    body TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected', 'hidden', 'deleted')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX IF NOT EXISTS comments_public ON comments (score_id, status, created_at, id);
CREATE INDEX IF NOT EXISTS comments_queue ON comments (status, created_at, id);
'''
UPDATED = "updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')"
ERASE = f"status = 'deleted', nickname = NULL, kind = NULL, body = NULL, {UPDATED}"


class CommentServiceError(RuntimeError):
    pass


def cloud_request(path, *, payload=None):
    base = os.environ.get('COMMENTS_CLOUD_URL', 'https://comments.maotong.me').rstrip('/')
    secret = os.environ.get('COMMENTS_CLOUD_ADMIN_TOKEN', '')
    try:
        url = urlsplit(base)
        _ = url.port
    except ValueError:
        raise CommentServiceError('请检查本机 .env 中的云端留言地址。') from None
    if (not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', secret) or not url.hostname or
            (url.scheme != 'https' and not (url.scheme == 'http' and url.hostname in {'localhost', '127.0.0.1'})) or
            url.username or url.password or url.query or url.fragment or url.path):
        raise CommentServiceError('请检查本机 .env 中的云端留言地址与审核密钥。')
    headers = {'Authorization': 'Bearer ' + secret, 'Accept': 'application/json',
               'User-Agent': 'MaotongMusic-LocalReview/1'}
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode('utf-8')
    request = Request(base + '/score-comments/api/admin/comments' + path, headers=headers, data=data)
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            content = response.read(128 * 1024 + 1)
        if len(content) > 128 * 1024:
            raise ValueError
        result = json.loads(content)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except HTTPError as error:
        if error.code == 401:
            message = '云端留言授权失败，请检查审核密钥。'
        elif error.code == 409:
            message = '留言状态或乐谱公开状态已变化，请重新核对。'
        else:
            message = f'云端留言服务返回 HTTP {error.code}，请核对后重试。'
        raise CommentServiceError(message) from None
    except (OSError, ValueError):
        raise CommentServiceError('暂时无法连接云端留言服务，请检查网络及后台启动方式。') from None


@contextmanager
def database(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA secure_delete = ON')
        db.executescript(SCHEMA)
        with db:
            yield db


def token_hash(token):
    return hashlib.sha256(token.encode('ascii')).hexdigest()


def clean_text(value, limit):
    if not isinstance(value, str):
        return ''
    value = value.strip()
    if len(value) > limit or CONTROL.search(value) or LINK.search(value):
        return ''
    return value


def register_score_comments(app, *, root_provider, db_provider, catalog_provider, login_required):
    pages = Blueprint('score_comments', __name__, url_prefix='/comment-preview')

    def pilot_scores():
        catalog = {row.get('public_id'): row for row in catalog_provider()}
        return {score_id: catalog[score_id] for score_id in PILOT_IDS if score_id in catalog}

    def source_mode():
        default = 'cloud' if os.environ.get('COMMENTS_CLOUD_ADMIN_TOKEN') else 'local'
        return 'local' if request.args.get('source', default) == 'local' else 'cloud'

    @pages.before_request
    def loopback_only():
        if (request.remote_addr not in {'127.0.0.1', '::1'} or
                request.host.split(':')[0].lower() not in {'localhost', '127.0.0.1'}):
            abort(404)
        if request.endpoint in {'score_comments.submit', 'score_comments.receipt_api'}:
            if request.method in {'POST', 'DELETE'} and request.headers.get('Origin') != request.host_url.rstrip('/'):
                return jsonify(error='请从本站页面提交。'), 403

    @pages.after_request
    def privacy(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    @pages.get('/')
    def preview():
        return send_from_directory(root_provider(), 'index.html')

    @pages.get('/site-config.json')
    def config():
        settings = json.loads((root_provider() / 'site-config.json').read_text(encoding='utf-8'))
        settings.pop('catalogSource', None)
        settings['scoreComments'] = {'pilotIds': list(pilot_scores())}
        return jsonify(settings)

    @pages.get('/<path:asset>')
    def assets(asset):
        if asset not in PUBLIC_FILES and asset.partition('/')[0] not in PUBLIC_DIRECTORIES:
            abort(404)
        root = root_provider()
        if not (root / asset).resolve().is_relative_to(root):
            abort(404)
        return send_from_directory(root, asset)

    @pages.get('/receipt/')
    def receipt_page():
        return render_template('score_comment_receipt.html')

    @pages.get('/api/scores/<uuid:score_id>/comments')
    def public_list(score_id):
        if str(score_id) not in pilot_scores():
            return jsonify(error='这份谱暂未开放留言。'), 404
        page = max(1, min(10000, request.args.get('page', 1, type=int)))
        with database(db_provider()) as db:
            rows = db.execute('''SELECT nickname, kind, body, created_at FROM comments
                WHERE score_id = ? AND status = 'approved' ORDER BY created_at DESC, id DESC
                LIMIT ? OFFSET ?''', (str(score_id), PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)).fetchall()
        return jsonify(comments=[dict(row, kind=KINDS[row['kind']]) for row in rows[:PAGE_SIZE]],
                       more=len(rows) > PAGE_SIZE)

    @pages.post('/api/scores/<uuid:score_id>/comments')
    def submit(score_id):
        request.max_content_length = 8192
        if str(score_id) not in pilot_scores():
            return jsonify(error='这份谱暂未开放留言。'), 404
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error='请检查留言格式。'), 400
        nickname = clean_text(payload.get('nickname'), 30)
        body = clean_text(payload.get('body'), 600)
        kind = payload.get('kind')
        token = payload.get('token')
        if (not nickname or not body or not isinstance(kind, str) or kind not in KINDS or
                not isinstance(token, str) or not TOKEN.fullmatch(token)):
            return jsonify(error='请填写昵称、类型和正文。昵称最多 30 字，正文最多 600 字，请使用无链接的纯文字。'), 400
        score_id = str(score_id)
        comment_id = str(uuid.uuid4())
        digest = token_hash(token)
        with database(db_provider()) as db:
            inserted = db.execute('''INSERT INTO comments (id, score_id, token_hash, nickname, kind, body)
                VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(token_hash) DO NOTHING''',
                                  (comment_id, score_id, digest, nickname, kind, body)).rowcount
            row = db.execute('SELECT id, score_id, status FROM comments WHERE token_hash = ?', (digest,)).fetchone()
        if row['score_id'] != score_id:
            return jsonify(error='这次提交对应另一份乐谱，请关闭详情后重试。'), 409
        return jsonify(id=row['id'], status=STATES[row['status']]), 201 if inserted else 200

    @pages.route('/api/receipts/<uuid:comment_id>', methods=['GET', 'DELETE'])
    def receipt_api(comment_id):
        token = request.headers.get('Authorization', '').removeprefix('Bearer ')
        if not TOKEN.fullmatch(token):
            return jsonify(error='留言管理链接无效。'), 404
        identity = (str(comment_id), token_hash(token))
        with database(db_provider()) as db:
            if request.method == 'DELETE':
                db.execute(f"UPDATE comments SET {ERASE} WHERE id = ? AND token_hash = ? AND status != 'deleted'", identity)
            row = db.execute('SELECT status FROM comments WHERE id = ? AND token_hash = ?', identity).fetchone()
        if not row:
            return jsonify(error='留言管理链接无效。'), 404
        return jsonify(status=STATES[row['status']], deleted=row['status'] == 'deleted')

    @pages.get('/moderate')
    @login_required
    def moderate():
        status = request.args.get('status', 'pending')
        if status not in STATES:
            status = 'pending'
        page = max(1, min(10000, request.args.get('page', 1, type=int)))
        source = source_mode()
        error = None
        if source == 'cloud':
            try:
                result = cloud_request('?' + urlencode({'status': status, 'page': page}))
                rows, more = result['comments'], result['more']
            except (CommentServiceError, KeyError) as failure:
                rows, more = [], False
                error = str(failure) if isinstance(failure, CommentServiceError) else '云端留言返回格式无效。'
        else:
            with database(db_provider()) as db:
                rows = db.execute('''SELECT id, score_id, nickname, kind, body, status, created_at FROM comments
                    WHERE status = ? ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?''',
                                  (status, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)).fetchall()
            more = len(rows) > PAGE_SIZE
        return render_template('score_comments_admin.html', comments=rows[:PAGE_SIZE], pilot=pilot_scores(),
                               status=status, states=STATES, kinds=KINDS, page=page, more=more, source=source,
                               cloud_configured=bool(os.environ.get('COMMENTS_CLOUD_ADMIN_TOKEN')), service_error=error)

    @pages.post('/moderate/<uuid:comment_id>')
    @login_required
    def change_status(comment_id):
        old = request.form.get('status')
        new = request.form.get('action')
        allowed = {'pending': {'approved', 'rejected', 'deleted'}, 'approved': {'hidden', 'deleted'},
                   'hidden': {'pending', 'deleted'}, 'rejected': {'pending', 'deleted'}}
        if new not in allowed.get(old, ()):
            abort(400)
        if source_mode() == 'cloud':
            try:
                cloud_request('/' + str(comment_id), payload={'status': old, 'action': new})
                flash(f'留言{STATES[new]}。', 'success')
            except CommentServiceError as error:
                flash(str(error), 'error')
            return redirect(url_for('.moderate', status=old, source='cloud'), code=303)
        with database(db_provider()) as db:
            row = db.execute('SELECT score_id FROM comments WHERE id = ?', (str(comment_id),)).fetchone()
            if not row:
                abort(404)
            if new == 'approved' and row['score_id'] not in pilot_scores():
                flash('这份谱已下架或退出试点，无法公开留言。', 'error')
            else:
                changes = (db.execute(f'UPDATE comments SET {ERASE} WHERE id = ? AND status = ?', (str(comment_id), old))
                           if new == 'deleted' else db.execute(
                               f'UPDATE comments SET status = ?, {UPDATED} WHERE id = ? AND status = ?',
                               (new, str(comment_id), old)))
                flash(f'留言{STATES[new]}。' if changes.rowcount else '留言状态已变化，请重新核对。',
                      'success' if changes.rowcount else 'error')
        return redirect(url_for('.moderate', status=old, source='local'), code=303)

    app.register_blueprint(pages)
