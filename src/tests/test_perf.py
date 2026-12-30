# Licensed under the MIT License
# https://github.com/craigahobbs/bare-script-py/blob/main/LICENSE

# pylint: disable=missing-class-docstring, missing-function-docstring, missing-module-docstring

from io import StringIO
import os
import runpy
import unittest
import unittest.mock


PERF_PATH = os.path.join(os.path.dirname(__file__), '..', '..', 'perf', 'test.py')


# Run the performance tests program - its output rows
def run_perf(*args):
    with unittest.mock.patch('sys.argv', [PERF_PATH, *args]), \
         unittest.mock.patch('sys.stdout', StringIO()) as stdout:
        runpy.run_path(PERF_PATH, run_name='__main__')
    return [line.split(',') for line in stdout.getvalue().splitlines()]


class TestPerf(unittest.TestCase):

    def test_perf(self):
        # Every test's language, name, runs, and time (ms)
        rows = run_perf()
        self.assertListEqual([row[:3] for row in rows], [
            ['Python', 'mandelbrot', '1'],
            ['Python', 'schemaParse', '250'],
            ['Python', 'schemaValidate', '250'],
            ['Python', 'urlEncode', '2000'],
            ['Python', 'urlDecode', '2000']
        ])
        for _, name, _, time_ms in rows:
            with self.subTest(name=name):
                self.assertGreater(float(time_ms), 0)


    def test_perf_test(self):
        rows = run_perf('Other', 'urlDecode')
        self.assertListEqual([row[:3] for row in rows], [['Other', 'urlDecode', '2000']])


    def test_perf_test_unknown(self):
        # A test that it doesn't have
        self.assertListEqual(run_perf('Other', 'markdownParse'), [])
