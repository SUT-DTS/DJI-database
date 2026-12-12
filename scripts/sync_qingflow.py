#!/usr/bin/env python3
"""归档公开分享视图中的问答。仅请求公开视图，不需要账户或令牌。"""
import argparse
import concurrent.futures
import hashlib
import json
import math
from pathlib import Path
import shutil
import tempfile
import time
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from datetime import datetime, timezone, timedelta

from qa_reading import render, managed_files, remove_obsolete, verify_layout

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / '答疑汇总' / '2027'
SOURCE = 'https://qingflow.com/appView/g79clgn1kk02/shareView/g79clh9dkk02'
API = 'https://qingflow.com/api/view/g79clh9dkk02'
FIELDS = {0: 'number', 479990966: 'pinned', 479990947: 'university',
          479990948: 'team', 479990952: 'competition', 479990953: 'category',
          479990955: 'question', 479990956: 'questionAttachments',
          479990959: 'answer', 479990960: 'answerAttachments'}
FILE_FIELDS = ('questionAttachments', 'answerAttachments')



def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stable_url(url):
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.hostname != 'qingflow.com':
        raise ValueError('附件地址不是预期的轻流 HTTPS 地址')
    return urlunsplit((parts.scheme, parts.netloc, parts.path, '', ''))


def fetch(url, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    headers = {'Cookie': 'qfVersion=mysql', 'User-Agent': 'DJI-database-QA-Archive/1.0'}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    for attempt in range(4):
        try:
            with urlopen(Request(url, data=data, headers=headers), timeout=45) as r:
                body = r.read()
                content_type = r.headers.get('Content-Type', '')
            if not body:
                raise ValueError('响应为空')
            return body, content_type
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))


def api(path, payload=None):
    result = json.loads(fetch(API + path, payload)[0])
    if result.get('code') != 0:
        raise RuntimeError('公开视图不可读取，停止同步。' + str(result.get('message')))
    return result['data']


def page(num):
    return api('/apply/filter', {'filter': {'pageNum': num, 'pageSize': 50,
               'type': 8, 'queryKey': None, 'sorts': [{'queId': 0, 'isAscend': False,
               'queType': 8, 'sortType': 'customFieldSort'}]}, 'dashQueryList': []})


def collect():
    first = page(1)
    total = first['total']
    rows = list(first['list'])
    for num in range(2, math.ceil(total / 50) + 1):
        result = page(num)
        if result['total'] != total or result['pageNum'] != num:
            raise RuntimeError('读取期间总数或页码变化，请重新同步')
        rows.extend(result['list'])
        print(f'分页 {num}，累计 {len(rows)}/{total}', flush=True)
        time.sleep(.3)
    if len(rows) != total or len({r['applyId'] for r in rows}) != total:
        raise RuntimeError('记录数不足或分页重复，停止写入')
    last_check = page(1)
    if last_check['total'] != total or [r['applyId'] for r in last_check['list']] != [r['applyId'] for r in first['list']]:
        raise RuntimeError('读取期间首页记录发生变化，请重新同步')
    return rows


def normalize(rows):
    result, downloads = [], {}
    for row in rows:
        record = {'id': str(row['applyId']), 'number': int(row['applyNum']),
                  'source': SOURCE + '?applyId=' + str(row['applyId']),
                  'sourceUpdatedAt': row.get('lastUpdateTime'), 'published': True}
        for field in FIELDS.values():
            if field != 'number':
                record[field] = [] if field in FILE_FIELDS else ''
        for answer in row['answers']:
            field = FIELDS.get(answer['queId'])
            if field is None or field == 'number':
                continue
            values = answer.get('values') or []
            if field in FILE_FIELDS:
                for value in values:
                    url = value['value']
                    source = stable_url(url)
                    filename = digest(urlsplit(source).path.encode())[:20] + Path(urlsplit(source).path).suffix.lower()
                    item = {'name': value.get('otherInfo') or value.get('dataValue') or filename,
                            'source': source, 'file': '附件/' + filename}
                    record[field].append(item)
                    downloads[item['file']] = url
            else:
                record[field] = '\n'.join(str(v['value']) for v in values if v.get('value') is not None)
        result.append(record)
    if len({r['number'] for r in result}) != len(result):
        raise RuntimeError('问答编号重复')
    return sorted(result, key=lambda r: r['number']), downloads


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def verify():
    data = json.loads((DEST / '问答数据.json').read_text(encoding='utf-8'))
    count = 0
    for r in data['records']:
        for field in FILE_FIELDS:
            for a in r[field]:
                if a.get('status') == 'unavailable':
                    continue
                body = (DEST / a['file']).read_bytes()
                if len(body) != a['bytes'] or digest(body) != a['sha256']:
                    raise RuntimeError('附件校验失败 ' + a['file'])
                count += 1
    verify_layout(data, DEST)
    numbers = [r['number'] for r in data['records']]
    assert len(numbers) == len(set(numbers))
    assert sum(r['published'] for r in data['records']) == data['publishedCount']
    missing = sum(a.get('status') == 'unavailable' for r in data['records'] for f in FILE_FIELDS for a in r[f])
    print(f"离线校验通过，{len(numbers)} 条问答，{count} 个本地附件，{missing} 个源站失效附件")


def sync(rows, check=False, attachment_cache=None):
    records, downloads = normalize(rows)
    previous = json.loads((DEST / '问答数据.json').read_text(encoding='utf-8')) if (DEST / '问答数据.json').exists() else {'records': []}
    old = {r['id']: r for r in previous['records']}
    timestamp = now()
    current_ids = {r['id'] for r in records}
    for r in previous['records']:
        if r['id'] not in current_ids:
            records.append(dict(r, published=False, missingSince=r.get('missingSince', timestamp)))
    records.sort(key=lambda r: r['number'])
    added = [r['number'] for r in records if r['id'] not in old]
    # 附件校验字段不参与源内容比较，带时效签名的 URL 不写进归档。
    def content(r):
        return {k: ([{a: b for a, b in f.items() if a not in ('bytes', 'sha256', 'status', 'httpStatus')} for f in v]
                     if k in FILE_FIELDS else v) for k, v in r.items()}
    changed = [r['number'] for r in records if r['id'] in old and content(r) != content(old[r['id']])]
    print(f'当前公开 {len(rows)} 条，新增 {len(added)}，修改或撤下 {len(changed)}', flush=True)
    if check:
        return
    with tempfile.TemporaryDirectory(prefix='qingflow-archive-') as temp:
        stage = Path(temp)
        (stage / '附件').mkdir()
        known = {a['file']: a for r in previous['records'] for f in FILE_FIELDS for a in r[f]}
        def download_file(item):
            filename, url = item
            target = stage / filename
            cached = (attachment_cache / Path(filename).name) if attachment_cache else DEST / filename
            if cached.is_file():
                body = cached.read_bytes()
                if known.get(filename, {}).get('sha256') and digest(body) != known[filename]['sha256']:
                    body, mime = fetch(url)
            else:
                body, mime = fetch(url)
                if mime.startswith(('text/html', 'application/json')):
                    raise RuntimeError('附件返回了错误页面 ' + filename)
            if len(body) >= 100 * 1024 * 1024:
                raise RuntimeError('附件超过 GitHub 单文件限制，请先安排 Release 托管 ' + filename)
            target.write_bytes(body)
            return filename, {'status': 'available', 'bytes': len(body), 'sha256': digest(body)}
        def download(item):
            try:
                return download_file(item)
            except HTTPError as error:
                if error.code not in (404, 410):
                    raise
                return item[0], {'status': 'unavailable', 'httpStatus': error.code}
        meta = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for i, (name, result) in enumerate(pool.map(download, downloads.items()), 1):
                meta[name] = result
                if i % 25 == 0 or i == len(downloads):
                    print(f'附件 {i}/{len(downloads)}', flush=True)
        for r in records:
            for field in FILE_FIELDS:
                for a in r[field]:
                    if r['published']:
                        a.update(meta[a['file']])
        if previous.get('schemaVersion') and not added and not changed and all(a == known.get(a['file']) for r in records for f in FILE_FIELDS for a in r[f]):
            rebuilt, removed = render(previous, DEST)
            print(f'内容与附件均未变化，阅读布局更新 {rebuilt} 个，清理旧生成文件 {removed} 个')
            return
        data = {'schemaVersion': 1, 'source': SOURCE, 'title': 'RMU 2027 规则答疑公示面板',
                'archivedAt': timestamp, 'publishedCount': len(rows), 'records': records}
        render(data, stage)
        (stage / '问答数据.json').write_bytes(json_bytes(data))
        report = {'archivedAt': timestamp, 'publishedCount': len(rows), 'retainedCount': len(records),
                  'attachmentReferenceCount': len(meta),
                  'downloadedAttachmentCount': sum(a['status'] == 'available' for a in meta.values()), 'attachmentBytes': sum(a.get('bytes', 0) for a in meta.values()),
                  'unavailableAttachments': [name for name, a in meta.items() if a['status'] == 'unavailable'],
                  'added': added, 'changedOrWithdrawn': changed}
        (stage / '同步报告.json').write_bytes(json_bytes(report))
        DEST.mkdir(parents=True, exist_ok=True)
        old_layout = managed_files(DEST)
        for src in stage.rglob('*'):
            if src.is_file() and src.name != '问答数据.json':
                dst = DEST / src.relative_to(stage)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        remove_obsolete(DEST, old_layout, managed_files(stage))
        # 数据文件最后替换，网络或解析失败不会覆盖上一次归档。
        temp_data = DEST / '问答数据.json.tmp'
        shutil.copyfile(stage / '问答数据.json', temp_data)
        temp_data.replace(DEST / '问答数据.json')
    verify()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='只比对公开问答，不写文件、不下载附件')
    parser.add_argument('--verify', action='store_true', help='仅在本地验证问答与附件 SHA-256')
    parser.add_argument('--rebuild', action='store_true', help='从本地快照重建单条正文和分类索引，不访问源站')
    args = parser.parse_args()
    if sum((args.verify, args.check, args.rebuild)) > 1:
        parser.error('--verify、--check 和 --rebuild 不能同时使用')
    if args.rebuild:
        data = json.loads((DEST / '问答数据.json').read_text(encoding='utf-8'))
        rebuilt, removed = render(data, DEST)
        print(f'阅读布局更新 {rebuilt} 个，清理旧生成文件 {removed} 个')
        verify()
    elif args.verify:
        verify()
    else:
        sync(collect(), check=args.check)


if __name__ == '__main__':
    main()
