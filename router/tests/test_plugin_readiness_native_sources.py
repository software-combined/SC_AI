"""Native tests and generated Dart stay out of the handwritten source count."""
import json
from pathlib import Path
import tempfile
import unittest

from tests.test_plugin_codebase_readiness import git, run


class NativeSourceMeasurementTests(unittest.TestCase):
    def test_measure_classifies_native_tests_and_generated_dart(self):
        repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        git(repo, 'init', '-q', '-b', 'main')
        marker = '// GENERATED CODE - DO NOT MODIFY BY HAND'
        generated = f'// coverage:ignore-file\n{marker}\n'
        partial_marker = '//' + ' ' * (1024 - len(marker) - 3) + '\n' + marker
        production = {
            'app/lib/main.dart': 'void main() {}\n',
            'app/lib/handwritten.g.dart': '// Handwritten source\n',
            'app/lib/continued-comment.g.dart': f'{partial_marker} in this example\n',
            'app/ios/Contest.swift': 'struct Contest {}\n',
            'app/ios/Latest.swift': 'struct Latest {}\n',
            'app/ios/Sources/ABTests/Bucket.swift': 'struct Bucket {}\n',
            'app/server/Contest.java': 'class Contest {}\n',
            'app/server/Latest.cs': 'class Latest {}\n',
            'app/web/integration_test/theme.ts': 'export const theme = {};\n',
            'app/web/androidtest/theme.scss': 'body { color: red; }\n',
        }
        generated_files = {
            'app/lib/model.freezed.dart': generated + '// generated\n' * 401,
            'app/lib/model.g.dart': generated + '// generated\n' * 401,
        }
        tests = {
            'app/integration_test/helpers/journey.dart': '// test helper\n' * 401,
            'app/ios/RunnerTests/Support.swift': 'import XCTest\n',
            'app/ios/ParcelUITests/Support.swift': 'import XCTest\n',
            'app/ios/CustomTarget/FeatureTests.swift': 'import XCTest\n',
            'app/android/src/androidTest/Support.kt': '// instrumentation test helper\n',
            'app/server/OrderTest.java': 'class OrderTest {}\n',
            'app/server/OrderTests.cs': 'class OrderTests {}\n',
        }
        for name, content in (production | generated_files | tests).items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        git(repo, 'add', '-A')

        measured = run('measure.py', repo, '--path', 'app')
        self.assertEqual(measured.returncode, 0, measured.stderr)
        result = json.loads(measured.stdout)
        self.assertEqual(result['excluded_as_generated_or_vendored'], len(generated_files))
        self.assertEqual(result['test_source']['files'], len(tests))
        self.assertEqual(result['ui']['screen_files'], 1)
        source = result['production_source']
        self.assertEqual((source['files'], source['over_400']), (len(production), 0))
        self.assertEqual({entry['path'] for entry in source['largest']}, set(production))
