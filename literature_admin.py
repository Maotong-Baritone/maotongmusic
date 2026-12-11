"""Authenticated literature screens, mounted in the existing admin shell."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import Blueprint, abort, current_app, flash, redirect, request, send_file, url_for

from literature_store import LiteratureError, LiteratureStore, atomic_bytes, cover_bytes, fingerprint, identifier


SCALARS = ('title', 'original_title', 'document_type', 'publisher', 'year', 'edition', 'isbn',
           'languages', 'tags', 'purpose', 'summary', 'notes', 'text_status', 'cover_page', 'work_id')


def form_fields(form, prefix):
    fields = {key:form.get(prefix + key, '') for key in SCALARS}
    fields.update(subjects=form.getlist(prefix+'subjects'), include=prefix+'include' in form,
                  is_translation=prefix+'is_translation' in form)
    for kind in ('authors', 'translators', 'related_composers'):
        names, roles = form.getlist(prefix+kind+'_name'), form.getlist(prefix+kind+'_role')
        fields[kind] = [dict(name=name, role=roles[n] if n < len(roles) else '') for n, name in enumerate(names)]
    titles, pages = form.getlist(prefix+'contents_title'), form.getlist(prefix+'contents_page')
    fields['contents'] = [dict(title=title, pdf_page=pages[n] if n < len(pages) else '') for n, title in enumerate(titles)]
    return fields


def document_fields(document):
    fields = dict(document)
    fields.update(languages='、'.join(document.get('languages', [])), tags='、'.join(document.get('tags', [])),
                  year=document.get('year') or '', publisher=document.get('publisher') or '',
                  include=True, cover_page=document.get('cover_page', 1))
    return fields


def register_literature_admin(app, *, root_provider, render_page, login_required, write_locked):
    bp = Blueprint('literature_admin', __name__, url_prefix='/literature')
    def store():
        return LiteratureStore(root_provider())

    def render(view, **context):
        library = store()
        catalog = library.read()
        people, _, score_ids = library.people()
        representatives, counts = {}, Counter()
        for doc in catalog['documents']:
            representatives.setdefault(doc['work_id'], doc)
            counts[doc['work_id']] += 1
        works = [dict(id=key, title=doc['title'], count=counts[key]) for key, doc in representatives.items()]
        return render_page(literature_view=view, literature_catalog=catalog,
                           literature_people=sorted(people.values(), key=lambda p:p['name'].casefold()),
                           literature_works=works, literature_version_counts=counts,
                           literature_trash_count=len(library.trash_entries()),
                           literature_max_files=app.config['LITERATURE_UPLOAD_MAX_FILES'],
                           literature_max_mb=app.config['LITERATURE_UPLOAD_MAX_MB'], **context)

    @bp.route('')
    @login_required
    def manage():
        library = store()
        catalog = library.read()
        q, subject, kind, work = (request.args.get(k, '').strip() for k in ('q', 'subject', 'type', 'work_id'))
        documents = []
        for doc in catalog['documents']:
            terms = ' '.join(str(doc.get(key, '')) for key in ('title', 'original_title', 'publisher', 'edition', 'summary', 'notes'))
            terms += ' ' + ' '.join(p['name'] for p in doc['authors']+doc['translators']+doc['related_composers'])
            terms += ' ' + ' '.join(doc['tags'])
            if (not q or q.casefold() in terms.casefold()) and (not subject or subject in doc['subjects']) and (not kind or kind == doc['document_type']) and (not work or work == doc['work_id']):
                documents.append(dict(doc, token=fingerprint(doc)))
        pending = []
        for path in sorted((library.private/'staging').glob('*/batch.json'), key=lambda p:p.stat().st_mtime, reverse=True):
            import json
            batch = json.loads(path.read_text(encoding='utf-8'))
            if batch['status'] == 'review' and batch['files']:
                pending.append(batch)
            if len(pending) == 5:
                break
        return render('manage', documents=documents, pending_batches=pending, q=q, subject=subject, kind=kind, work=work)

    @bp.route('/upload', methods=['GET', 'POST'])
    @login_required
    @write_locked
    def upload():
        work = request.values.get('work_id', '')
        if request.method == 'POST':
            try:
                uploads = [f for f in request.files.getlist('files') if f.filename]
                batch = store().stage(uploads, max_files=app.config['LITERATURE_UPLOAD_MAX_FILES'],
                                      max_bytes=app.config['LITERATURE_UPLOAD_MAX_MB']*1024*1024, work_id=work)
                return redirect(url_for('literature_admin.review', batch_id=batch['id']))
            except LiteratureError as error:
                flash(str(error), 'error')
        return render('upload', selected_work=work)

    @bp.route('/uploads/<batch_id>', methods=['GET', 'POST'])
    @login_required
    @write_locked
    def review(batch_id):
        library = store()
        batch = library.batch(batch_id)
        if batch['status'] == 'published':
            flash('这批文献已收录，无需重复保存。点击“同步网站”可更新公开文献页。', 'success')
            return redirect(url_for('literature_admin.manage'))
        if request.method == 'POST':
            forms = {row['id']:form_fields(request.form, row['id']+'_') for row in batch['files']}
            try:
                added = library.publish(batch_id, forms)
                flash(f'已收录{len(added)}份文献，PDF已上传并校验。点击“同步网站”后公开页面才会更新。', 'success')
                return redirect(url_for('literature_admin.manage'))
            except LiteratureError as error:
                flash(str(error), 'error')
                batch = library.batch(batch_id)
            except Exception:
                current_app.logger.exception('文献保存未完成')
                flash('保存未完成，文件与填写信息已保留，请重试。', 'error')
                batch = library.batch(batch_id)
        forms = {}
        for row in batch['files']:
            forms[row['id']] = batch.get('drafts', {}).get(row['id']) or dict(
                include=True, title=row['title'], original_title='', authors=[], translators=[],
                related_composers=[], document_type='book', subjects=[], tags='', languages='',
                publisher='', year='', edition='', isbn='', purpose='', summary='', notes='',
                text_status=row['text_status'], contents=row['contents'], cover_page=1,
                work_id=batch.get('work_id') or 'new', is_translation=False)
        return render('review', batch=batch, forms=forms)

    @bp.route('/uploads/<batch_id>/<document_id>/cover')
    @login_required
    def staged_cover(batch_id, document_id):
        try:
            path = store().preview_cover(batch_id, document_id, int(request.args.get('page', 1)))
            return private_file(path, 'image/jpeg')
        except (ValueError, LiteratureError):
            abort(404)

    @bp.route('/uploads/<batch_id>/<document_id>/pdf')
    @login_required
    def staged_pdf(batch_id, document_id):
        library = store(); batch = library.batch(batch_id)
        row = next((r for r in batch['files'] if r['id'] == identifier(document_id)), None)
        if not row:
            abort(404)
        return private_file(library.batch_path(batch_id)/(document_id+'.pdf'), 'application/pdf', row['filename'])

    @bp.route('/<document_id>/edit', methods=['GET', 'POST'])
    @login_required
    @write_locked
    def edit(document_id):
        library = store(); document = library.document(document_id)
        fields = document_fields(document)
        token = fingerprint(document)
        if request.method == 'POST':
            fields = form_fields(request.form, document_id+'_')
            token = request.form.get('version_token', '')
            try:
                library.edit(document_id, fields, token)
                flash('文献资料已保存。点击“同步网站”后公开页面才会更新。', 'success')
                return redirect(url_for('literature_admin.manage'))
            except LiteratureError as error:
                flash(str(error), 'error')
            except Exception:
                current_app.logger.exception('文献修改未完成')
                flash('保存未完成，原资料已保留，请重试。', 'error')
        return render('edit', document=document, fields=fields, version_token=token,
                      has_local_pdf=library.local_pdf(document_id).is_file())

    @bp.route('/<document_id>/cover')
    @login_required
    def cover(document_id):
        library = store(); document = library.document(document_id)
        if document['cover'] != f'img/literature/{identifier(document_id)}.jpg':
            abort(404)
        if 'page' in request.args:
            page = request.args.get('page', type=int)
            if not page or not 1 <= page <= document['page_count'] or not library.local_pdf(document_id).is_file():
                abort(404)
            preview = library.private/'cover-previews'/f'{document_id}-{page}.jpg'
            if not preview.exists():
                atomic_bytes(preview, cover_bytes(library.local_pdf(document_id), page))
            return private_file(preview, 'image/jpeg')
        return private_file(library.root/document['cover'], 'image/jpeg')

    @bp.route('/<document_id>/delete', methods=['POST'])
    @login_required
    @write_locked
    def delete(document_id):
        try:
            store().delete(document_id, request.form.get('version_token', ''))
            flash('此版本已移入文献回收站，可恢复。点击“同步网站”后会从当前公开书目下架。', 'success')
        except LiteratureError as error:
            flash(str(error), 'error')
        except Exception:
            current_app.logger.exception('文献移入回收站未完成')
            flash('移除未完成，请检查文献备份后重试。', 'error')
        return redirect(url_for('literature_admin.manage'))

    @bp.route('/trash')
    @login_required
    def trash():
        entries = store().trash_entries()
        for entry in entries:
            entry['deleted_display'] = datetime.fromisoformat(entry['deleted_at']).astimezone(ZoneInfo('America/Denver')).strftime('%Y-%m-%d %H:%M')
        return render('trash', entries=entries)

    @bp.route('/<document_id>/restore', methods=['POST'])
    @login_required
    @write_locked
    def restore(document_id):
        try:
            store().restore(document_id)
            flash('文献已恢复，点击“同步网站”后重新显示在公开页面。', 'success')
        except LiteratureError as error:
            flash(str(error), 'error')
        except Exception:
            current_app.logger.exception('文献恢复未完成')
            flash('恢复未完成，请稍后重试；回收站资料已保留。', 'error')
        return redirect(url_for('literature_admin.trash'))

    @bp.errorhandler(LiteratureError)
    def missing(error):
        return render_page(literature_view='error', error_message=str(error),
                           literature_catalog=dict(documents=[],subjects=[],document_types=[]),
                           literature_people=[], literature_works=[], literature_trash_count=0,
                           literature_max_mb=app.config['LITERATURE_UPLOAD_MAX_MB'],
                           literature_max_files=app.config['LITERATURE_UPLOAD_MAX_FILES']), 404

    def private_file(path, mimetype, name=None):
        roots = [store().root/'img/literature', store().private]
        if not any(path.resolve().is_relative_to(root) for root in roots):
            abort(404)
        if not path.is_file():
            abort(404)
        response = send_file(path, mimetype=mimetype, download_name=name, conditional=True)
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    app.register_blueprint(bp)
