import json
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
