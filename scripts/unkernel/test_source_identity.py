#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source identity fixtures; no real Git commands. Assisted-by: Briar."""
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from source_identity import source_identity

MOCK_GIT = '''import os, sys
args = sys.argv[1:]
if args[2:] == ['rev-parse', '--show-toplevel']: print(args[1])
elif args[2:] == ['rev-parse', 'HEAD']: print('a' * 40)
elif args[2:] == ['rev-parse', 'HEAD^{tree}']: print('b' * 40)
elif args[2] == 'status': print(os.environ.get('MOCK_GIT_DIRTY', ''))
else: sys.exit(2)
'''


class SourceIdentityTests(unittest.TestCase):
    def test_exact_clean_identity(self):
        with tempfile.TemporaryDirectory() as root:
            with patch('source_identity.subprocess.check_output', side_effect=[root, 'a'*40, 'b'*40, '']):
                self.assertEqual(source_identity(root, 'a'*40)['sourceCommit'], 'a'*40)

    def test_wrong_revision_dirty_tree_and_failed_git_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            for replies, expected in [([root, 'a'*40, 'b'*40], 'c'*40),
                                      ([root, 'a'*40, 'b'*40, ' M file'], 'a'*40)]:
                with patch('source_identity.subprocess.check_output', side_effect=replies):
                    with self.assertRaises(ValueError): source_identity(root, expected)
            with patch('source_identity.subprocess.check_output', side_effect=subprocess.CalledProcessError(1, 'fixture')):
                with self.assertRaises(subprocess.SubprocessError): source_identity(root)


if __name__ == '__main__':
    unittest.main()
