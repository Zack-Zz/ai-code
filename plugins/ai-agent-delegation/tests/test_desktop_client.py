"""Desktop transport tests do not establish native application support."""
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / 'scripts/bridge_client.py'
spec = importlib.util.spec_from_file_location('desktop_client', path)
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)


class DesktopClientTests(unittest.TestCase):
    def test_desktop_create_sends_one_stdin_payload(self):
        payload = {'groupId': 'g', 'requestId': 'create-1', 'tasks': [{'taskSpec': {'scopeReference': 'user:1'}}]}
        intent = {'source': 'current-user', 'kind': 'delegation', 'scopeReference': 'user:1'}
        reply = {'apiVersion': client.API_VERSION, 'operation': 'desktop.create', 'requestId': 'create-1', 'data': {'groupId': 'g'}}
        with patch.object(client.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(reply), '')) as run:
            result = client.BridgeClient(executable='bridge').desktop('create', payload, intent=intent)
        self.assertEqual(reply, result)
        self.assertEqual(['bridge', 'desktop', 'create', '--spec-file', '-', '--json'], run.call_args.args[0])
        self.assertEqual(payload, json.loads(run.call_args.kwargs['input']))
        self.assertFalse(run.call_args.kwargs['shell'])

    def test_unrelated_intent_cannot_start_desktop_work(self):
        with patch.object(client.subprocess, 'run') as run:
            with self.assertRaises(client.ClientError):
                client.BridgeClient().desktop('create', {'requestId': 'x', 'scopeReference': 'user:1'}, intent={'source': 'quoted'})
        run.assert_not_called()

    def test_timeout_is_unknown_and_never_retried(self):
        with patch.object(client.subprocess, 'run', side_effect=subprocess.TimeoutExpired('bridge', 30)) as run:
            with self.assertRaises(client.ClientError) as caught:
                client.BridgeClient().desktop('report', {'groupId': 'g', 'requestId': 'r'})
        self.assertEqual('unknown', caught.exception.execution_disposition)
        self.assertEqual(1, run.call_count)

    def test_mismatched_request_rejected(self):
        reply = {'apiVersion': client.API_VERSION, 'operation': 'desktop.feedback', 'requestId': 'wrong', 'data': {}}
        with patch.object(client.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(reply), '')):
            with self.assertRaises(client.ClientError):
                client.BridgeClient().desktop('feedback', {'groupId': 'g', 'requestId': 'f'})

    def test_unknown_operation_and_missing_request_rejected_before_launch(self):
        with patch.object(client.subprocess, 'run') as run:
            for verb, payload in [('shell', {}), ('claim', {})]:
                with self.assertRaises(client.ClientError):
                    client.BridgeClient().desktop(verb, payload)
        run.assert_not_called()

    def test_foreign_group_is_unknown(self):
        reply = {'apiVersion': client.API_VERSION, 'operation': 'desktop.claim', 'requestId': 'c', 'data': {'groupId': 'foreign'}}
        with patch.object(client.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, json.dumps(reply), '')):
            with self.assertRaises(client.ClientError) as caught:
                client.BridgeClient().desktop('claim', {'groupId': 'g', 'requestId': 'c'})
        self.assertEqual('unknown', caught.exception.execution_disposition)

    def test_payload_cannot_supply_host_identity(self):
        with patch.object(client.subprocess, 'run') as run:
            with self.assertRaises(client.ClientError):
                client.BridgeClient().desktop('get', {'groupId': 'g', 'coordinatorSessionId': 'forged'})
        run.assert_not_called()

    def test_create_checks_every_scope(self):
        with patch.object(client.subprocess, 'run') as run:
            with self.assertRaises(client.ClientError):
                client.BridgeClient().desktop('create', {'groupId': 'g', 'requestId': 'r', 'tasks': [{'taskSpec': {'scopeReference': 'other'}}]}, intent={'source': 'current-user', 'kind': 'delegation', 'scopeReference': 'user:1'})
        run.assert_not_called()

    def test_wait_is_bounded(self):
        for wait in (True, -1, 45001, '10'):
            with self.assertRaises(client.ClientError):
                client.BridgeClient().desktop('watch', {'groupId': 'g', 'waitMs': wait})

    def test_missing_group_rejected_without_transport(self):
        with patch.object(client.subprocess, 'run') as run:
            with self.assertRaises(client.ClientError):
                client.BridgeClient().desktop('get', {})
        run.assert_not_called()

    def test_guard_accepts_exact_draft_and_rejects_truncation(self):
        payload={'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','engine':'antigravity','focus':'clear','draft':'中文\r\ncomplete','sessionId':'s'}
        view={'data':{'groupId':'g','tasks':[{'slot':'F','phase':'claimed','engine':'antigravity','desktopProject':'project','sessionId':'s','action':{'actionId':'a','marker':'m','kind':'work','prompt':'中文\ncomplete','expiresAt':9999999999999}}]}}
        with patch.object(client.BridgeClient,'desktop',return_value=view):
            result=client.BridgeClient().guard(payload)
            self.assertTrue(result['data']['canSend'])
            with self.assertRaises(client.ClientError) as error:
                client.BridgeClient().guard({**payload,'draft':'中文'})
            self.assertNotIn('中文',str(error.exception))

    def test_guard_rejects_stale_focus_project_session_and_cancellation(self):
        payload={'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','engine':'antigravity','focus':'clear','draft':'complete','sessionId':'s'}
        task={'slot':'F','phase':'claimed','engine':'antigravity','desktopProject':'project','sessionId':'s','action':{'actionId':'a','marker':'m','kind':'work','prompt':'complete','expiresAt':9999999999999}}
        for change in ({'phase':'running'},{'desktopProject':'other'},{'sessionId':'other'},{'cancelling':True},{'action':{**task['action'],'expiresAt':0}}):
            with patch.object(client.BridgeClient,'desktop',return_value={'data':{'groupId':'g','tasks':[{**task,**change}]}}):
                with self.assertRaises(client.ClientError):client.BridgeClient().guard(payload)
        with patch.object(client.BridgeClient,'desktop') as call:
            with self.assertRaises(client.ClientError):client.BridgeClient().guard({**payload,'focus':'busy'})
        call.assert_not_called()

    def test_guard_rejects_repeated_draft_and_wrong_action_without_echo(self):
        payload={'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','engine':'antigravity','focus':'clear','draft':'complete','sessionId':'s'}
        task={'slot':'F','phase':'claimed','engine':'antigravity','desktopProject':'project','sessionId':'s','action':{'actionId':'a','marker':'m','kind':'work','prompt':'complete','expiresAt':9999999999999}}
        with patch.object(client.BridgeClient,'desktop',return_value={'data':{'tasks':[task]}}):
            for change in ({'draft':'completecomplete'},{'actionId':'old'},{'marker':'old'},{'draft':'complete\n'}):
                with self.assertRaises(client.ClientError):client.BridgeClient().guard({**payload,**change})

    def test_guard_cli_reads_stdin_and_never_calls_desktop_guard_service(self):
        import contextlib
        import io
        payload={'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','engine':'antigravity','focus':'clear','draft':'complete'}
        task={'slot':'F','phase':'claimed','engine':'antigravity','desktopProject':'project','action':{'actionId':'a','marker':'m','kind':'check','prompt':'complete','expiresAt':9999999999999}}
        output=io.StringIO()
        with patch.object(client.sys,'stdin',io.StringIO(json.dumps(payload))), patch.object(client.BridgeClient,'desktop',return_value={'data':{'tasks':[task]}}) as call, contextlib.redirect_stdout(output):
            self.assertEqual(0,client.main(['desktop','guard','--spec-file','-']))
        call.assert_called_once_with('get',{'groupId':'g'})
        result=json.loads(output.getvalue())
        self.assertTrue(result['data']['canSend'])
        self.assertNotIn('complete',output.getvalue())

    def test_guard_rejects_wrong_app_in_same_named_project(self):
        payload={'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','engine':'zcode','focus':'clear','draft':'complete'}
        task={'slot':'F','phase':'claimed','engine':'antigravity','desktopProject':'project','action':{'actionId':'a','marker':'m','kind':'check','prompt':'complete','expiresAt':9999999999999}}
        with patch.object(client.BridgeClient,'desktop',return_value={'data':{'tasks':[task]}}):
            with self.assertRaises(client.ClientError):client.BridgeClient().guard(payload)

    def test_guard_bad_response_is_a_structured_error(self):
        payload={'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','engine':'antigravity','focus':'clear','draft':'complete'}
        for data in ({'tasks':None},{'tasks':['bad']},{'tasks':[{'slot':'F','action':'bad'}]}):
            with patch.object(client.BridgeClient,'desktop',return_value={'data':data}):
                with self.assertRaises(client.ClientError):client.BridgeClient().guard(payload)

    def test_guard_missing_engine_does_not_query_bridge(self):
        with patch.object(client.BridgeClient,'desktop') as call:
            with self.assertRaises(client.ClientError):
                client.BridgeClient().guard({'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','focus':'clear','draft':'complete'})
        call.assert_not_called()

    def test_guard_limits_configuration_recovery_to_pending_stop(self):
        payload = {'groupId':'g','slot':'F','actionId':'a','marker':'m','desktopProject':'project','engine':'antigravity','focus':'clear','draft':'complete','sessionId':'s'}
        task = {'slot':'F','phase':'claimed','engine':'antigravity','desktopProject':'project','sessionId':'s','action':{'actionId':'a','marker':'m','kind':'work','prompt':'complete','expiresAt':9999999999999}}
        for kind, cancelling in [('work',False), ('check',False), ('stop',False), ('stop',True)]:
            current = {**task,'cancelling':cancelling,'action':{**task['action'],'kind':kind}}
            with patch.object(client.BridgeClient,'desktop',return_value={'data':{'recoveryOnly':True,'tasks':[current]}}):
                if kind == 'stop' and cancelling:
                    self.assertTrue(client.BridgeClient().guard(payload)['data']['canSend'])
                else:
                    with self.assertRaises(client.ClientError):client.BridgeClient().guard(payload)

    def test_slow_desktop_preparation_keeps_transport_open_for_service_deadline(self):
        reply = {'apiVersion':client.API_VERSION,'operation':'desktop.claim','requestId':'c','data':{'groupId':'g'}}
        with patch.object(client.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps(reply),'')) as run:
            client.BridgeClient().desktop('claim',{'groupId':'g','requestId':'c'})
        self.assertGreater(run.call_args.kwargs['timeout'], 60)
