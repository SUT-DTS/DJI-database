"""从问答快照生成单条 Markdown、分类索引和可核对的布局清单。"""
from collections import defaultdict
import hashlib
import html
import json
from pathlib import Path, PurePosixPath
import re

LAYOUT_VERSION = 2
MANIFEST = '阅读布局清单.json'
READING_HINT = '> 内置 Markdown 预览中单击编号查看问答；Office Viewer 编辑器中使用双击或 `Ctrl+单击`（macOS `Cmd+单击`）。'


def cell(text):
    return html.escape(str(text), quote=False).replace('|', '\\|').replace('\n', ' ')


def quoted(text):
    return '\n'.join(('> ' + html.escape(line, quote=False)).rstrip() for line in text.split('\n'))


def safe_name(text, limit=120):
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'[<>:"/\\|?*#%\[\]()\x00-\x1f\x7f]', '-', text)
    text = re.sub(r'-+', '-', text).strip(' .-')
    text = text.encode('utf-8')[:limit].decode('utf-8', errors='ignore').rstrip(' .-')
    return text or '未填写'


def record_path(record):
    return f"问答/{record['number']:04d}-{safe_name(record['question'])}.md"


def link(label, target):
    # 尖括号包住链接目的地，兼容中文、空格与文件名中的标点。
    label = cell(label).replace('[', '\\[').replace(']', '\\]')
    return f'[{label}](<{target}>)'


def text_file(lines):
    return '\n'.join(line.rstrip() for line in lines).rstrip() + '\n'


def group_paths(records, field, folder):
    labels = sorted({r[field] or '未分类' for r in records})
    names = {}
    for label in labels:
        chinese = re.match(r'^[\u3400-\u9fff]+', label)
        names[label] = safe_name(chinese[0] if chinese else label, limit=96)
    counts = defaultdict(int)
    for name in names.values():
        counts[name] += 1
    return {label: f"分类索引/{folder}/{name}{'-' + hashlib.sha256(label.encode()).hexdigest()[:8] if counts[name] > 1 else ''}.md"
            for label, name in names.items()}


def reading_files(data):
    records = sorted(data['records'], key=lambda r: r['number'])
    if len({r['number'] for r in records}) != len(records):
        raise ValueError('问答编号重复，不能生成阅读文件')
    files = {}
    paths = {r['number']: record_path(r) for r in records}
    competition = group_paths(records, 'competition', '赛事')
    categories = group_paths(records, 'category', '问题分类')
    groups = [('competition', '赛事', competition), ('category', '问题分类', categories)]
    def table(items, prefix=''):
        lines = ['| 编号 | 赛事 | 问题分类 | 问题摘要 |', '| --- | --- | --- | --- |']
        for r in items:
            marker = '' if r['published'] else '（不再公示）'
            # Office Viewer 会把 #1 识别为 Obsidian 标签并忽略点击，链接文字使用纯数字。
            lines.append(f"| {link(str(r['number']), prefix + paths[r['number']])}{marker} | {cell(r['competition'])} | {cell(r['category'])} | {cell(r['question'][:100])} |")
        return lines
    index = ['# RMU 2027 规则答疑索引', '', READING_HINT, '',
             f"来源快照 {data['archivedAt']}。当前公开 {data['publishedCount']} 条，历史保留 {len(records)} 条。", '',
             '[分类索引](分类索引/README.md) · [VSCode 检索指南](../VSCode检索指南.md) · [归档说明](../README.md)', '',
             f"[原始分享页]({data['source']}) · [结构化数据](问答数据.json)", '',
             '每条问答单独成文。文件名中的摘要截取自问题原文，完整内容以正文为准。', '']
    group_index = ['# 2027 答疑分类索引', '', READING_HINT, '', '[全部问答](../README.md) · [VSCode 检索指南](../../VSCode检索指南.md)', '']
    for field, title, mapping in groups:
        summary = [f'## 按{title}浏览', '', '| 类别 | 当前公开 | 历史保留 |', '| --- | --- | --- |']
        for label, path in mapping.items():
            items = [r for r in records if (r[field] or '未分类') == label]
            published = sum(r['published'] for r in items)
            summary.append(f"| {link(label, path)} | {published} | {len(items)} |")
            files[path] = text_file([f'# {title} · {cell(label)}', '', READING_HINT, '',
                '[返回分类索引](../README.md) · [全部问答](../../README.md)', '',
                f'当前公开 {published} 条，历史保留 {len(items)} 条。类别沿用源站字段。', '', *table(items, '../../')])
        index += summary + ['']
        group_index += [line.replace('](<分类索引/', '](<') for line in summary] + ['']
    index += ['## 全部问答', '', *table(records)]
    files['README.md'] = text_file(index)
    files['分类索引/README.md'] = text_file(group_index)
    for r in records:
        number = r['number']
        lines = [f'# #{number} · {cell(r["question"][:80] or "未填写问题")}', '',
                 '[全部问答](../README.md) · [分类索引](../分类索引/README.md)', '',
                 '| 字段 | 内容 |', '| --- | --- |',
                 f"| 编号 | {number} |", f"| 学校 | {cell(r['university'])} |", f"| 战队 | {cell(r['team'])} |",
                 f"| 赛事 | {link(r['competition'] or '未分类', '../' + competition[r['competition'] or '未分类'])} |",
                 f"| 问题分类 | {link(r['category'] or '未分类', '../' + categories[r['category'] or '未分类'])} |",
                 f"| 置顶 | {cell(r['pinned'])} |",
                 f"| 公示状态 | {'公开' if r['published'] else '已不在当前公开视图显示'} |", '',
                 f"[查看原始记录]({r['source']})", '',
                 '以下为官方公开面板的问答原文，适用性以最新官方发布为准。', '']
        for field, label in [('question', '问题'), ('answer', '官方答复')]:
            lines += [f'## {label}', '', quoted(r[field]) if r[field] else '> 源站此字段为空。', '']
            for a in r[field + 'Attachments']:
                name = a['name']
                if a.get('status') == 'unavailable':
                    lines += [link(f"{name}（源附件暂不可下载，HTTP {a['httpStatus']}）", r['source']), '']
                    continue
                prefix = '!' if Path(a['file']).suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp', '.gif'} else ''
                lines += [prefix + link(name, '../' + a['file']), '']
        files[paths[number]] = text_file(lines)
    return files


def allowed_path(path):
    parts = PurePosixPath(path)
    return (not parts.is_absolute() and '..' not in parts.parts and '\\' not in path
            and (path == 'README.md' or (parts.parts[0] in ('问答', '分类索引') and parts.suffix == '.md')))


def managed_files(directory):
    manifest = directory / MANIFEST
    files = set()
    if manifest.exists():
        files = set(json.loads(manifest.read_text(encoding='utf-8'))['files'])
        if not all(allowed_path(path) for path in files):
            raise ValueError('阅读布局清单包含生成区域以外的路径')
    # 仅迁移上一版脚本的分卷，不清理其他 Markdown 或手工笔记。
    for path in directory.glob('问答-*.md'):
        if (re.fullmatch(r'问答-\d{4,}-\d{4,}\.md', path.name)
                and path.read_text(encoding='utf-8').startswith('# RMU 2027 规则答疑 ')
                and '[返回索引](README.md)' in path.read_text(encoding='utf-8')):
            files.add(path.name)
    return files


def remove_obsolete(directory, old, current):
    removed = 0
    for name in sorted(old - current):
        path = directory / name
        if not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError('生成文件超出目标目录')
        if path.is_file():
            path.unlink()
            removed += 1
    return removed


def render(data, directory):
    files = reading_files(data)
    previous = managed_files(directory)
    manifest = {'layoutVersion': LAYOUT_VERSION, 'files': {
        path: hashlib.sha256(content.encode()).hexdigest() for path, content in sorted(files.items())}}
    outputs = dict(files)
    outputs[MANIFEST] = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
    changed = 0
    for name, content in outputs.items():
        path = directory / name
        if not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError('生成文件超出目标目录')
        body = content.encode('utf-8')
        if not path.exists() or path.read_bytes() != body:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body)
            changed += 1
    removed = remove_obsolete(directory, previous, set(files))
    return changed, removed


def verify_layout(data, directory):
    files = reading_files(data)
    manifest = json.loads((directory / MANIFEST).read_text(encoding='utf-8'))
    expected = {'layoutVersion': LAYOUT_VERSION, 'files': {
        path: hashlib.sha256(content.encode()).hexdigest() for path, content in sorted(files.items())}}
    if manifest != expected:
        raise RuntimeError('阅读布局清单与问答数据不一致，请运行 --rebuild')
    for name, content in files.items():
        if (directory / name).read_bytes() != content.encode('utf-8'):
            raise RuntimeError('阅读文件与问答数据不一致 ' + name)
    if managed_files(directory) != set(files):
        raise RuntimeError('存在旧版阅读文件，请运行 --rebuild')
