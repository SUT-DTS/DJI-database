import json
import copy
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sync_qingflow as sync


def fixture(attachment=False):
    row = {'applyId': 10, 'applyNum': 1, 'lastUpdateTime': 123,
           'applyBaseInfo': {'private': '不能进入归档'}, 'answers': [
               {'queId': 479990955, 'values': [{'value': '问题\n第二行'}]},
               {'queId': 479990959, 'values': [{'value': '答复'}]},
               {'queId': 999, 'values': [{'value': '隐藏字段'}]}]}
    if attachment:
        row['answers'].append({'queId': 479990956, 'values': [{
            'value': 'https://qingflow.com/api/storage/file/a.png?signature=temporary',
            'otherInfo': '原图.png'}]})
    return row


class ArchiveTests(unittest.TestCase):
    def test_preserve_text_and_exclude_unknown_metadata(self):
        records, _ = sync.normalize([fixture(True)])
        encoded = json.dumps(records, ensure_ascii=False)
        self.assertEqual(records[0]['question'], '问题\n第二行')
        self.assertNotIn('隐藏字段', encoded)
        self.assertNotIn('不能进入归档', encoded)
        self.assertNotIn('temporary', encoded)
        self.assertEqual(records[0]['questionAttachments'][0]['name'], '原图.png')

    def test_duplicate_numbers_rejected(self):
        other = fixture()
        other['applyId'] = 20
        with self.assertRaises(RuntimeError):
            sync.normalize([fixture(), other])

    def test_unchanged_snapshot_and_withdrawal_retention(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'DEST', Path(tmp)):
            sync.sync([fixture()])
            saved = (Path(tmp) / '问答数据.json').read_bytes()
            sync.sync([fixture()])
            self.assertEqual((Path(tmp) / '问答数据.json').read_bytes(), saved)
            sync.sync([])
            record = json.loads((Path(tmp) / '问答数据.json').read_text())['records'][0]
            self.assertFalse(record['published'])
            self.assertEqual(record['answer'], '答复')

    def test_source_404_is_explicitly_marked(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'DEST', Path(tmp)):
            error = sync.HTTPError('https://qingflow.com/file', 404, 'NoSuchKey', {}, None)
            with patch.object(sync, 'fetch', side_effect=error):
                sync.sync([fixture(True)])
            data = json.loads((Path(tmp) / '问答数据.json').read_text())
            item = data['records'][0]['questionAttachments'][0]
            self.assertEqual(item['status'], 'unavailable')
            self.assertEqual(item['httpStatus'], 404)
            sync.verify()

    def test_portable_filenames_and_category_navigation(self):
        raw = fixture()
        raw['answers'] += [
            {'queId': 479990952, 'values': [{'value': '超级对抗赛 University Championship'}]},
            {'queId': 479990953, 'values': [{'value': '制作规范手册 Robot Building Specification Manual'}]}]
        raw['answers'][0]['values'][0]['value'] = '  中文/路径:<>\\?*#%[]()\n' + '长问题' * 100
        records, _ = sync.normalize([raw])
        from qa_reading import record_path, reading_files
        path = record_path(records[0])
        self.assertLessEqual(len(Path(path).name.encode()), 128)
        self.assertIsNone(re.search(r'[<>:"/\\|?*#%\[\]()\x00-\x1f]', Path(path).name))
        data = {'records': records, 'archivedAt': '本地快照', 'publishedCount': 1, 'source': sync.SOURCE}
        files = reading_files(data)
        self.assertIn('分类索引/赛事/超级对抗赛.md', files)
        self.assertIn('分类索引/问题分类/制作规范手册.md', files)
        self.assertIn(path, files['分类索引/赛事/超级对抗赛.md'])
        self.assertIn('中文/路径:&lt;&gt;', files[path])

    def test_numeric_links_do_not_become_obsidian_tags(self):
        from qa_reading import reading_files, record_path
        records, _ = sync.normalize([fixture()])
        data = {'records': records, 'archivedAt': '本地快照', 'publishedCount': 1, 'source': sync.SOURCE}
        files = reading_files(data)
        for name, text in files.items():
            if name == 'README.md' or name.startswith('分类索引/'):
                links = re.findall(r'\[([^]\n]+)\]\(<([^>]+)>\)', text)
                numbers = [(label, target) for label, target in links if '/问答/' in target or target.startswith('问答/')]
                if numbers:
                    self.assertEqual(len(numbers), 1)
                    self.assertEqual(numbers[0][0], '1')
                    self.assertTrue(numbers[0][1].endswith(record_path(records[0])))
                    self.assertFalse(numbers[0][0].startswith('#'))

    def test_sync_renames_question_and_removes_old_category_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'DEST', Path(tmp)):
            raw = fixture()
            raw['answers'].append({'queId': 479990953, 'values': [{'value': '旧分类 Old'}]})
            sync.sync([raw])
            directory = Path(tmp)
            old = next((directory / '问答').glob('*.md'))
            note = directory / '问答' / '个人笔记.md'
            note.write_text('手工笔记', encoding='utf-8')
            updated = copy.deepcopy(raw)
            updated['answers'][0]['values'][0]['value'] = '修订后的新问题'
            updated['answers'][-1]['values'][0]['value'] = '新分类 New'
            sync.sync([updated])
            self.assertFalse(old.exists())
            self.assertFalse((directory / '分类索引/问题分类/旧分类.md').exists())
            self.assertTrue((directory / '分类索引/问题分类/新分类.md').exists())
            self.assertEqual(note.read_text(encoding='utf-8'), '手工笔记')
            sync.verify()

    def test_unchanged_sync_migrates_legacy_and_repairs_layout_without_rewriting_data(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'DEST', Path(tmp)):
            sync.sync([fixture()])
            directory = Path(tmp)
            legacy = directory / '问答-0001-0100.md'
            legacy.write_text('# RMU 2027 规则答疑 0001-0100\n[返回索引](README.md)\n', encoding='utf-8')
            missing = next((directory / '问答').glob('*.md'))
            missing.unlink()
            source = directory / '问答数据.json'
            content, mtime = source.read_bytes(), source.stat().st_mtime_ns
            sync.sync([fixture()])
            self.assertTrue(missing.is_file())
            self.assertFalse(legacy.exists())
            self.assertEqual((source.read_bytes(), source.stat().st_mtime_ns), (content, mtime))
            before = {p: p.stat().st_mtime_ns for p in directory.rglob('*') if p.is_file()}
            sync.sync([fixture()])
            self.assertEqual(before, {p: p.stat().st_mtime_ns for p in directory.rglob('*') if p.is_file()})

    def test_empty_initial_snapshot_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'DEST', Path(tmp)):
            sync.sync([])
            sync.verify()

    def test_download_failure_preserves_existing_data(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(sync, 'DEST', Path(tmp)):
            sync.sync([fixture()])
            saved = (Path(tmp) / '问答数据.json').read_bytes()
            with patch.object(sync, 'fetch', side_effect=OSError('离线')):
                with self.assertRaises(OSError):
                    sync.sync([fixture(True)])
            self.assertEqual((Path(tmp) / '问答数据.json').read_bytes(), saved)


if __name__ == '__main__':
    unittest.main()
