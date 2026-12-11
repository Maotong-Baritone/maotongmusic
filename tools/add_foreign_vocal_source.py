"""Append new source files without renumbering an in-progress audit."""
import json
import prepare_foreign_vocal_books as audit

def main():
    a=audit.read(audit.OUT/'audit.json')
    inventory=audit.read(audit.OUT/'source_inventory.json')
    known={r['relative_path'] for r in a['source_files']}
    hashes={r['sha256']:r for r in a['selected']}
    existing={r['sha256']:r['public_id'] for r in audit.read(audit.ROOT/'storage-manifest.json')['entries']}
    existing.update({r['sha256']:r['id'] for r in audit.read(audit.ROOT/'literature.json')['documents']})
    added=[]
    for path in sorted(audit.SOURCE.rglob('*.pdf')):
        rel=path.relative_to(audit.SOURCE).as_posix()
        if rel in known:continue
        n=max(r['n'] for r in a['source_files'])+1
        row=dict(n=n,relative_path=rel,file_size=path.stat().st_size,sha256=audit.digest(path),source_path=str(path))
        a['source_files'].append(row)
        if row['sha256'] in hashes:
            a['skipped'].append(dict(row,reason='exact_duplicate_in_folder',kept=hashes[row['sha256']]['relative_path']))
        elif row['sha256'] in existing:
            a['skipped'].append(dict(row,reason='existing_library_exact_hash',existing=existing[row['sha256']]))
        else:
            a['selected'].append(row)
            hashes[row['sha256']]=row
            inspected=audit.prepare.inspect(row)
            inventory.append(inspected)
            audit.prepare.selected_previews(inspected)
            print(json.dumps(audit.prepare.render_all(inspected)),flush=True)
            added.append(dict(n=n,path=rel,pages=inspected['page_count']))
    for name,value in [('audit.json',a),('source_inventory.json',inventory)]:
        (audit.OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(added=added,source_files=len(a['source_files']),candidates=len(a['selected'])),ensure_ascii=False),flush=True)

if __name__=='__main__':main()
