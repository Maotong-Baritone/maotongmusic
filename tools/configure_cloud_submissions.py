"""Configure the specifically authorized upload service without printing secrets."""
from __future__ import annotations

import argparse
import json
import secrets
import tomllib
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT = 'c39a72e22fe5b715ecdd73b7eaf9c6ce'
WORKER = 'maotongmusic-submissions'
BUCKET = 'maotongmusic-submissions-private'
DOMAIN = 'upload.maotong.me'
AUTH = ROOT / 'tmp/wrangler-config/.wrangler/config/default.toml'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--set-worker-secrets', action='store_true')
    args = parser.parse_args()
    auth = tomllib.loads(AUTH.read_text(encoding='utf-8'))
    access = auth['oauth_token']

    def api(path, method='GET', payload=None):
        data = None if payload is None else json.dumps(payload).encode('utf-8')
        request = Request('https://api.cloudflare.com/client/v4/accounts/' + ACCOUNT + path,
                          data=data, method=method, headers={'Authorization': 'Bearer ' + access,
                          'Content-Type': 'application/json', 'User-Agent': 'MaotongMusic-UploadSetup/1'})
        try:
            with urlopen(request, timeout=45) as response:
                value = json.load(response)
        except HTTPError as error:
            raise RuntimeError(f'Cloudflare setup returned HTTP {error.code}; response body withheld to protect credentials.') from None
        if not value.get('success'):
            raise RuntimeError('Cloudflare setup unsuccessful; credential-bearing response withheld.')
        return value['result']

    private = api('/r2/buckets/' + BUCKET + '/domains/managed')
    domains = api('/r2/buckets/' + BUCKET + '/domains/custom')
    if private.get('enabled') or domains.get('domains'):
        raise RuntimeError('Pending bucket must remain private; deployment stopped.')
    widgets = api('/challenges/widgets')
    matches = [w for w in widgets if w.get('name') == WORKER]
    if len(matches) > 1:
        raise RuntimeError('Ambiguous upload Turnstile widgets; deployment stopped.')
    if matches:
        widget = api('/challenges/widgets/' + matches[0]['sitekey'])
    else:
        widget = api('/challenges/widgets', 'POST', {'domains': [DOMAIN], 'mode': 'managed', 'name': WORKER})
    if widget['domains'] != [DOMAIN] or widget['mode'] != 'managed':
        raise RuntimeError('Existing upload widget configuration differs; deployment stopped.')
    config_file = ROOT / 'cloud/submissions/wrangler.json'
    config = json.loads(config_file.read_text(encoding='utf-8'))
    config['vars']['TURNSTILE_SITE_KEY'] = widget['sitekey']
    config_file.write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    env_file = ROOT / '.env'
    values = dotenv_values(env_file)
    admin_token = values.get('SUBMISSION_CLOUD_ADMIN_TOKEN')
    if not admin_token:
        admin_token = secrets.token_hex(32)
        with env_file.open('a', encoding='utf-8') as handle:
            handle.write('\n# Private user-submission service connection\n')
            handle.write('SUBMISSION_CLOUD_URL=https://' + DOMAIN + '\n')
            handle.write('SUBMISSION_CLOUD_ADMIN_TOKEN=' + admin_token + '\n')
    if len(admin_token) < 32:
        raise RuntimeError('Existing local connection key is too short; deployment stopped.')
    if args.set_worker_secrets:
        for name, value in {'ADMIN_TOKEN': admin_token, 'TURNSTILE_SECRET': widget['secret']}.items():
            api('/workers/scripts/' + WORKER + '/secrets', 'PUT', {'name': name, 'text': value, 'type': 'secret_text'})
    print(json.dumps({'bucket_public_access': False, 'custom_bucket_domains': 0,
                      'turnstile_hostname': DOMAIN, 'turnstile_mode': widget['mode'],
                      'local_connection_configured': True, 'worker_secrets_set': args.set_worker_secrets}))


if __name__ == '__main__':
    main()
