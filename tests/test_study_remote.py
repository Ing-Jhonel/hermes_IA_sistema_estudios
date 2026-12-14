from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import study_remote as remote
from scripts.study_package import COURSE_ID, DOC_ID, TAB_ID

DEPLOYMENT = 'deployment_test-1'
RUN = f'https://script.googleapis.com/v1/scripts/{DEPLOYMENT}:run'
USERINFO = 'https://openidconnect.googleapis.com/v1/userinfo'
SUBJECT = '123456789012345678901'
IDENTITY = {'sub': SUBJECT}
DEST = {'documentId': DOC_ID, 'tabId': TAB_ID}
BEFORE = {**DEST, 'children': 12, 'sha256': 'a' * 64}


def operation(result):
    return {'done': True, 'response': {'result': result}}


class FakeTransport:
    def __init__(self, *replies):
        self.replies = iter(replies)
        self.calls = []

    def __call__(self, method, url, body):
        self.calls.append((method, url, body))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


class RemoteTest(unittest.TestCase):
    def test_inspect_checks_caller_and_calls_only_versioned_inspection(self):
        transport = FakeTransport(IDENTITY, operation(BEFORE))
        client = remote.StudyRemote(DEPLOYMENT, SUBJECT, transport)
        self.assertEqual(client.inspect(), BEFORE)
        self.assertEqual(transport.calls, [
            ('GET', USERINFO, None),
            ('POST', RUN, {'function': 'inspectStudyRemote', 'parameters': [], 'devMode': False}),
        ])

    def test_wrong_identity_stops_before_script(self):
        for identity in ({'sub': '987654321098765432100'}, {}):
            with self.subTest(identity=identity):
                transport = FakeTransport(identity)
                with self.assertRaises(remote.RemoteError):
                    remote.StudyRemote(DEPLOYMENT, SUBJECT, transport).inspect()
                self.assertEqual(transport.calls, [('GET', USERINFO, None)])

    def test_invalid_inspection_fails_closed(self):
        for reply in ({'done': False}, {'done': True, 'error': {'message': 'private data'}},
                      operation({**BEFORE, 'tabId': 't.other'}),
                      operation({**BEFORE, 'children': True})):
            with self.subTest(reply=reply):
                with self.assertRaises(remote.RemoteError) as error:
                    remote.StudyRemote(DEPLOYMENT, SUBJECT, FakeTransport(IDENTITY, reply)).inspect()
                self.assertNotIn('private data', str(error.exception))

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.package = self.root / 'package.json'
        self.journal = self.root / 'intent.json'
        self.text = json.dumps({'version': 1, 'courseId': COURSE_ID, 'destination': DEST,
                                'entries': [{'entryId': 370843, 'title': 'Gestión'}, {'entryId': 370844}]},
                               ensure_ascii=False) + '\r\n'
        raw = self.text.encode('utf-8')
        self.package.write_bytes(raw)
        self.approval = {'entryIds': [370843, 370844], 'sha256': sha256(raw).hexdigest(), 'before': BEFORE}

    def test_publish_defaults_to_local_validation(self):
        transport = FakeTransport()
        client = remote.StudyRemote(DEPLOYMENT, SUBJECT, transport)
        self.assertEqual(client.publish(self.package, self.approval)['status'], 'dry_run')
        self.assertEqual(transport.calls, [])
        self.assertFalse(self.journal.exists())

    def test_publish_sends_exact_package_and_checks_separate_verification(self):
        for status in ('saved_pending_readback', 'already_present'):
            with self.subTest(status=status):
                ids = self.approval['entryIds']
                transport = FakeTransport(IDENTITY, operation(BEFORE),
                                          operation({'status': status, 'entryIds': ids}),
                                          operation({'status': 'verified', 'entryIds': ids}))
                client = remote.StudyRemote(DEPLOYMENT, SUBJECT, transport)
                result = client.publish(self.package, self.approval, apply=True, journal=self.journal)
                self.assertEqual(result, {'status': 'verified', 'entryIds': ids})
                self.assertEqual(transport.calls[2:], [
                    ('POST', RUN, {'function': name, 'parameters': [self.text, self.approval], 'devMode': False})
                    for name in ('appendStudyRemote', 'verifyStudyRemote')
                ])
                self.assertEqual(json.loads(self.journal.read_bytes())['approval'], self.approval)
                self.assertNotIn('Gestión', self.journal.read_text(encoding='utf-8'))
                self.journal.unlink()

    def test_hash_and_order_mismatch_fail_before_network(self):
        for approval in ({**self.approval, 'sha256': 'f' * 64},
                         {**self.approval, 'entryIds': list(reversed(self.approval['entryIds']))}):
            with self.subTest(approval=approval):
                transport = FakeTransport()
                client = remote.StudyRemote(DEPLOYMENT, SUBJECT, transport)
                with self.assertRaises(remote.RemoteError):
                    client.publish(self.package, approval, apply=True, journal=self.journal)
                self.assertEqual(transport.calls, [])

    def test_stale_snapshot_prevents_append(self):
        transport = FakeTransport(IDENTITY, operation({**BEFORE, 'sha256': 'b' * 64}))
        with self.assertRaises(remote.RemoteError):
            remote.StudyRemote(DEPLOYMENT, SUBJECT, transport).publish(
                self.package, self.approval, apply=True, journal=self.journal)
        self.assertEqual(len(transport.calls), 2)
        self.assertFalse(self.journal.exists())

    def test_uncertain_append_is_not_retried(self):
        transport = FakeTransport(IDENTITY, operation(BEFORE), TimeoutError('private data'))
        with self.assertRaises(remote.UncertainPublication) as error:
            remote.StudyRemote(DEPLOYMENT, SUBJECT, transport).publish(
                self.package, self.approval, apply=True, journal=self.journal)
        self.assertNotIn('private data', str(error.exception))
        self.assertEqual(len(transport.calls), 3)
        self.assertTrue(self.journal.exists())
        retry = FakeTransport()
        with self.assertRaises(remote.RemoteError):
            remote.StudyRemote(DEPLOYMENT, SUBJECT, retry).publish(
                self.package, self.approval, apply=True, journal=self.journal)
        self.assertEqual(retry.calls, [])

    def test_unverified_write_is_reported_as_uncertain(self):
        ids = self.approval['entryIds']
        transport = FakeTransport(IDENTITY, operation(BEFORE),
                                  operation({'status': 'saved_pending_readback', 'entryIds': ids}),
                                  operation({'status': 'verified', 'entryIds': ids[::-1]}))
        with self.assertRaises(remote.UncertainPublication):
            remote.StudyRemote(DEPLOYMENT, SUBJECT, transport).publish(
                self.package, self.approval, apply=True, journal=self.journal)
        self.assertEqual(len(transport.calls), 4)
        self.assertTrue(self.journal.exists())

    def test_default_command_builds_inspect_only(self):
        transport = FakeTransport(IDENTITY, operation(BEFORE))
        output = StringIO()
        with patch.object(remote, '_configured_client', return_value=remote.StudyRemote(DEPLOYMENT, SUBJECT, transport)), redirect_stdout(output):
            self.assertEqual(remote.main([]), 0)
        self.assertEqual(json.loads(output.getvalue()), BEFORE)
        self.assertEqual([body['function'] for _, _, body in transport.calls if body], ['inspectStudyRemote'])

    def test_cli_dry_run_requires_no_credential(self):
        approval_file = self.root / 'approval.json'
        approval_file.write_text(json.dumps(self.approval), encoding='utf-8')
        output = StringIO()
        with patch.dict('os.environ', {}, clear=True), redirect_stdout(output):
            self.assertEqual(remote.main(['publish', '--package', str(self.package), '--approval', str(approval_file)]), 0)
        self.assertEqual(json.loads(output.getvalue())['status'], 'dry_run')

    def test_credentials_reject_drive_file_only_before_http(self):
        token_file = self.root / 'token.json'
        token_file.write_text(json.dumps({'token': 'offline-test', 'scopes': ['https://www.googleapis.com/auth/drive.file'],
                                         'expiry': (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}),
                              encoding='utf-8')
        with self.assertRaises(remote.RemoteError) as error:
            remote.HttpTransport.from_file(token_file)
        self.assertNotIn('offline-test', str(error.exception))

    def test_http_transport_encodes_json_with_bearer_header(self):
        token_file = self.root / 'token.json'
        token_file.write_text(json.dumps({'token': 'offline-test', 'scopes': ['openid', 'https://www.googleapis.com/auth/documents'],
                                         'expiry': (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}),
                              encoding='utf-8')
        calls = []

        def fake_open(request, *, timeout):
            calls.append((request, timeout))
            return BytesIO(b'{"done":true}')

        transport = remote.HttpTransport.from_file(token_file, open_request=fake_open)
        body = {'function': 'inspectStudyRemote', 'parameters': []}
        self.assertEqual(transport('POST', RUN, body), {'done': True})
        request, timeout = calls[0]
        self.assertEqual(request.full_url, RUN)
        self.assertEqual(request.get_method(), 'POST')
        self.assertEqual(request.get_header('Authorization'), 'Bearer offline-test')
        self.assertEqual(json.loads(request.data), body)
        self.assertGreaterEqual(timeout, 360)

    def test_http_error_is_safe_and_not_retried(self):
        calls = []

        def fail(request, *, timeout):
            calls.append(request)
            raise HTTPError(request.full_url, 403, 'secret message', {}, BytesIO(b'private data'))

        transport = remote.HttpTransport('offline-test', datetime.now(timezone.utc) + timedelta(hours=1), open_request=fail)
        with self.assertRaisesRegex(remote.RemoteError, r'403') as error:
            transport('GET', USERINFO, None)
        self.assertNotIn('secret message', str(error.exception))
        self.assertEqual(len(calls), 1)

    def test_expired_token_never_reaches_http(self):
        with self.assertRaisesRegex(remote.RemoteError, 'vigencia'):
            remote.HttpTransport('offline-test', datetime.now(timezone.utc), open_request=FakeTransport())(
                'GET', USERINFO, None)

    @unittest.skipUnless(os.getenv('STUDY_TEMA03_FIXTURE'), 'fixture privado no configurado')
    def test_private_fixture_passes_exactly_through_http_encoder_offline(self):
        package = Path(os.environ['STUDY_TEMA03_FIXTURE'])
        digest = sha256(package.read_bytes()).hexdigest()
        approval = {'entryIds': [370843], 'sha256': digest, 'before': BEFORE}
        calls = []

        def offline_open(request, *, timeout):
            if request.full_url == USERINFO:
                return BytesIO(json.dumps(IDENTITY).encode())
            body = json.loads(request.data)
            func = body['function']
            calls.append(func)
            if func == 'inspectStudyRemote':
                result = BEFORE
            else:
                self.assertTrue(self.journal.exists())
                raw, approved = body['parameters']
                self.assertEqual(sha256(raw.encode('utf-8')).hexdigest(), digest)
                self.assertEqual(approved, approval)
                status = {'appendStudyRemote': 'saved_pending_readback', 'verifyStudyRemote': 'verified'}[func]
                result = {'status': status, 'entryIds': [370843]}
            return BytesIO(json.dumps(operation(result)).encode())

        transport = remote.HttpTransport('offline-test', datetime.now(timezone.utc) + timedelta(hours=1),
                                         open_request=offline_open)
        result = remote.StudyRemote(DEPLOYMENT, SUBJECT, transport).publish(
            package, approval, apply=True, journal=self.journal)
        self.assertEqual(result['status'], 'verified')
        self.assertEqual(calls, ['inspectStudyRemote', 'appendStudyRemote', 'verifyStudyRemote'])
