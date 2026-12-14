import json
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path

from scripts import study_publish as p


class PublishCommandTests(unittest.TestCase):
    def test_exact_course_under_explicit_approval(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key = 'a' * 64
            (root / f'{key}.json').write_text(json.dumps({'course':'Redes I','key':key}), encoding='utf-8')
            config = root / 'courses.json'
            folder = 'https://drive.google.com/drive/folders/ExampleFolderID'
            config.write_text(json.dumps({'Redes I':folder}), encoding='utf-8')
            calls = []
            def publish(session, url, artifact):
                calls.append((session,url,artifact['key']))
                return {'status':'published'}
            for approve, course in ((False,'Redes I'), (True,'Redes II')):
                with self.assertRaises(ValueError):
                    p.run(root, config, key, course, approve, lambda: nullcontext('fake'), publish)
            self.assertEqual(calls, [])
            self.assertEqual(p.run(root, config, key, 'Redes I', True, lambda: nullcontext('fake'), publish), {'status':'published'})
            self.assertEqual(calls, [('fake',folder,key)])
