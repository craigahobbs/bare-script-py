# Licensed under the MIT License
# https://github.com/craigahobbs/bare-script-py/blob/main/LICENSE

# pylint: disable=missing-class-docstring, missing-function-docstring, missing-module-docstring

import collections
import concurrent.futures
import datetime
import math
import os
import threading
import unittest

from bare_script import BareScriptParserError, BareScriptRuntimeError, barescript_lint_script, barescript_parse_expression, \
    barescript_parse_script, evaluate_expression, execute_script
from bare_script.include import barescript_validate_expression, barescript_validate_script
from bare_script.include_source import SYSTEM_INCLUDES
from bare_script.library import SCRIPT_FUNCTIONS
import bare_script.runtime
from bare_script.runtime import SYSTEM_GLOBAL_COVERAGE_NAME, SYSTEM_GLOBAL_INCLUDES_NAME
from bare_script.value import ValueArgsError


# Run a function concurrently on several threads released together - returns each thread's result
# (an exception in any thread propagates from its future)
def _run_threads(fn, count=8):
    barrier = threading.Barrier(count)

    def worker():
        barrier.wait()
        return fn()

    with concurrent.futures.ThreadPoolExecutor(max_workers=count) as executor:
        futures = [executor.submit(worker) for _ in range(count)]
        return [future.result() for future in futures]


class TestExecuteScript(unittest.TestCase):

    def test_execute_script(self):
        script = barescript_validate_script({
            'statements': [
                {'expr': {'name': 'a', 'expr': {'number': 5}}},
                {'expr': {'name': 'b', 'expr': {'number': 7}}},
                {'return': {
                    'expr': {'binary': {'op': '+', 'left': {'variable': 'a'}, 'right': {'variable': 'b'}}}
                }}
            ]
        })
        self.assertEqual(execute_script(script), 12)


    def test_execute_script_global_override(self):
        script = barescript_validate_script({
            'statements': [
                {'return': {
                    'expr': {'function': {'name': 'systemFetch', 'args': [{'string': 'the-url'}]}}
                }}
            ]
        })
        options = {
            'globals': {
                'systemFetch': lambda args, unused_options: f'Hello, {args[0]}!'
            }
        }
        self.assertEqual(execute_script(script, options), 'Hello, the-url!')


    # Python base-type subclass globals behave as their base value type (and OrderedDict
    # mutation keeps the object consistent)
    def test_execute_script_subclass_values(self):
        class ListSubclass(list):
            pass

        class StrSubclass(str):
            pass

        class IntSubclass(int):
            pass

        object_value = collections.OrderedDict(a=1)
        object_default = collections.defaultdict(list, a=1)
        array_value = ListSubclass([1, 2, 3])
        script = barescript_validate_script({
            'statements': [
                {'expr': {'expr': {'function': {'name': 'objectSet', 'args': [
                    {'variable': 'vObject'},
                    {'string': 'b'},
                    {'function': {'name': 'objectGet', 'args': [{'variable': 'vObject'}, {'string': 'a'}]}}
                ]}}}},
                {'expr': {'expr': {'function': {'name': 'objectDelete', 'args': [{'variable': 'vObject'}, {'string': 'a'}]}}}},
                {'expr': {'expr': {'function': {'name': 'arraySet', 'args': [
                    {'variable': 'vArray'},
                    {'number': 0},
                    {'function': {'name': 'arrayGet', 'args': [{'variable': 'vArray'}, {'variable': 'vIndex'}]}}
                ]}}}},
                {'expr': {'expr': {'function': {'name': 'arrayPush', 'args': [
                    {'variable': 'vArray'},
                    {'function': {'name': 'stringLength', 'args': [{'variable': 'vString'}]}}
                ]}}}},
                {'return': {
                    'expr': {'function': {'name': 'arrayNew', 'args': [
                        {'function': {'name': 'systemType', 'args': [{'variable': 'vObject'}]}},
                        {'function': {'name': 'objectHas', 'args': [{'variable': 'vObject'}, {'string': 'a'}]}},
                        {'function': {'name': 'objectKeys', 'args': [{'variable': 'vObject'}]}},
                        {'function': {'name': 'objectCopy', 'args': [{'variable': 'vObject'}]}},
                        {'function': {'name': 'objectGet', 'args': [{'variable': 'vDefault'}, {'string': 'missing'}, {'number': 9}]}},
                        {'function': {'name': 'arrayLength', 'args': [{'variable': 'vArray'}]}},
                        {'function': {'name': 'mathSqrt', 'args': [{'variable': 'vIndex'}]}}
                    ]}}
                }}
            ]
        })
        options = {
            'globals': {
                'vObject': object_value,
                'vDefault': object_default,
                'vArray': array_value,
                'vString': StrSubclass('abc'),
                'vIndex': IntSubclass(2)
            }
        }
        self.assertEqual(
            execute_script(script, options),
            ['object', False, ['b'], {'b': 1}, 9, 4, math.sqrt(2)]
        )
        self.assertEqual(list(object_value.items()), [('b', 1)])
        self.assertEqual(dict(object_default), {'a': 1})
        self.assertEqual(array_value, [3, 2, 3, 3])


    def test_execute_script_coverage(self):
        script = barescript_validate_script({
            'scriptName': 'test.bare',
            'scriptLines': [
                'function main():',
                '    jump label',
                '    label:',
                '',
                '    if false:',
                '        ix = 0',
                '    elif false:',
                '        ix = 1',
                '    else:',
                '        ix = 2',
                '    endif',
                '',
                '    for num in [1, 2, 3]:',
                '        systemLog(num)',
                '    endfor  # Numbers ',
                '',
                '    ix = 0',
                '    while true:',
                '        if ix == 5:',
                '            break',
                '        endif',
                '        ix = ix + 1',
                '        if ix == 3:',
                '            continue',
                '        endif',
                '    endwhile',
                '',
                '    return true',
                'endfunction',
                '',
                'return main()'
            ],
            'statements': [
                {'function': {
                    'name': 'main',
                    'lineNumber': 1,
                    'statements': [
                        {'jump': {'label': 'label', 'lineNumber': 2}},
                        {'label': {'lineNumber': 3, 'name': 'label'}},
                        {'jump': {
                            'expr': {'unary': {'expr': {'variable': 'false'}, 'op': '!'}},
                            'label': '__barescriptIf0',
                            'lineNumber': 5
                        }},
                        {'expr': {'expr': {'number': 0.0}, 'lineNumber': 6, 'name': 'ix'}},
                        {'jump': {'label': '__barescriptDone0', 'lineNumber': 7}},
                        {'label': {'lineNumber': 7, 'name': '__barescriptIf0'}},
                        {'jump': {
                            'expr': {'unary': {'expr': {'variable': 'false'},'op': '!'}},
                            'label': '__barescriptIf1',
                            'lineNumber': 7
                        }},
                        {'expr': {'expr': {'number': 1.0}, 'lineNumber': 8, 'name': 'ix'}},
                        {'jump': {'label': '__barescriptDone0', 'lineNumber': 9}},
                        {'label': {'lineNumber': 9, 'name': '__barescriptIf1'}},
                        {'expr': {'expr': {'number': 2.0}, 'lineNumber': 10, 'name': 'ix'}},
                        {'label': {'lineNumber': 11, 'name': '__barescriptDone0'}},
                        {'expr': {
                            'expr': {'function': {'args': [{'number': 1.0}, {'number': 2.0}, {'number': 3.0}], 'name': 'arrayNew'}},
                            'lineNumber': 13,
                            'name': '__barescriptValues2'
                        }},
                        {'expr': {
                            'expr': {'function': {'args': [{'variable': '__barescriptValues2'}], 'name': 'arrayLength'}},
                            'lineNumber': 13,
                            'name': '__barescriptLength2'
                        }},
                        {'jump': {
                            'expr': {'unary': {'expr': {'variable': '__barescriptLength2'}, 'op': '!'}},
                            'label': '__barescriptDone2',
                            'lineNumber': 13
                        }},
                        {'expr': {'expr': {'number': 0.0}, 'lineNumber': 13, 'name': '__barescriptIndex2'}},
                        {'label': {'lineNumber': 13, 'name': '__barescriptLoop2'}},
                        {'expr': {
                            'expr': {
                                'function': {
                                    'args': [{'variable': '__barescriptValues2'}, {'variable': '__barescriptIndex2'}],
                                    'name': 'arrayGet'
                                }
                            },
                            'lineNumber': 13,
                            'name': 'num'
                        }},
                        {'expr': {'expr': {'function': {'args': [{'variable': 'num'}], 'name': 'systemLog'}}, 'lineNumber': 14}},
                        {'expr': {
                            'expr': {'binary': {'left': {'variable': '__barescriptIndex2'}, 'op': '+', 'right': {'number': 1.0}}},
                            'lineNumber': 15,
                            'name': '__barescriptIndex2'
                        }},
                        {'jump': {
                            'expr': {
                                'binary': {
                                    'left': {'variable': '__barescriptIndex2'},
                                    'op': '<',
                                    'right': {'variable': '__barescriptLength2'}}
                            },
                            'label': '__barescriptLoop2',
                            'lineNumber': 15
                        }},
                        {'label': {'lineNumber': 15, 'name': '__barescriptDone2'}},
                        {'expr': {'expr': {'number': 0.0}, 'lineNumber': 17, 'name': 'ix'}},
                        {'jump': {
                            'expr': {'unary': {'expr': {'variable': 'true'}, 'op': '!'}},
                            'label': '__barescriptDone3',
                            'lineNumber': 18
                        }},
                        {'label': {'lineNumber': 18, 'name': '__barescriptLoop3'}},
                        {'jump': {
                            'expr': {
                                'unary': {
                                    'expr': {'binary': {'left': {'variable': 'ix'}, 'op': '==', 'right': {'number': 5.0}}},
                                    'op': '!'
                                }},
                            'label': '__barescriptDone4',
                            'lineNumber': 19
                        }},
                        {'jump': {'label': '__barescriptDone3', 'lineNumber': 20}},
                        {'label': {'lineNumber': 21, 'name': '__barescriptDone4'}},
                        {'expr': {
                            'expr': {'binary': {'left': {'variable': 'ix'}, 'op': '+', 'right': {'number': 1.0}}},
                            'lineNumber': 22,
                            'name': 'ix'
                        }},
                        {'jump': {
                            'expr': {
                                'unary': {
                                    'expr': {'binary': {'left': {'variable': 'ix'}, 'op': '==', 'right': {'number': 3.0}}},
                                    'op': '!'
                                }
                            },
                            'label': '__barescriptDone5',
                            'lineNumber': 23
                        }},
                        {'jump': {'label': '__barescriptLoop3', 'lineNumber': 24}},
                        {'label': {'lineNumber': 25, 'name': '__barescriptDone5'}},
                        {'jump': {'expr': {'variable': 'true'}, 'label': '__barescriptLoop3', 'lineNumber': 26}},
                        {'label': {'lineNumber': 26, 'name': '__barescriptDone3'}},
                        {'return': {'expr': {'variable': 'true'}, 'lineNumber': 28}}
                    ]
                }},
                {'return': {'expr': {'function': {'args': [], 'name': 'main'}}, 'lineNumber': 31}}
            ]
        })
        options = {'globals': {SYSTEM_GLOBAL_COVERAGE_NAME: {'enabled': True}}}
        self.assertEqual(execute_script(script, options), True)
        main_statement = script['statements'][0]
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_COVERAGE_NAME], {
            'enabled': True,
            'scripts': {
                'test.bare': {
                    'script': script,
                    'covered': {
                        '1': {'count': 1, 'statement': main_statement},
                        '2': {'count': 1, 'statement': {'jump': {'label': 'label', 'lineNumber': 2}}},
                        '3': {'count': 1, 'statement': {'label': {'lineNumber': 3, 'name': 'label'}}},
                        '5': {'count': 1, 'statement': {'jump': {
                            'expr': {'unary': {'expr': {'variable': 'false'}, 'op': '!'}},
                            'label': '__barescriptIf0',
                            'lineNumber': 5
                        }}},
                        '7': {'count': 2, 'statement': {'label': {'lineNumber': 7, 'name': '__barescriptIf0'}}},
                        '9': {'count': 1, 'statement': {'label': {'lineNumber': 9, 'name': '__barescriptIf1'}}},
                        '10': {'count': 1, 'statement': {'expr': {'expr': {'number': 2.0}, 'lineNumber': 10, 'name': 'ix'}}},
                        '11': {'count': 1, 'statement': {'label': {'lineNumber': 11, 'name': '__barescriptDone0'}}},
                        '13': {'count': 10, 'statement': {'expr': {
                            'expr': {'function': {'args': [{'number': 1.0}, {'number': 2.0}, {'number': 3.0}], 'name': 'arrayNew'}},
                            'lineNumber': 13,
                            'name': '__barescriptValues2'
                        }}},
                        '14': {'count': 3, 'statement': {'expr': {
                            'expr': {'function': {'args': [{'variable': 'num'}], 'name': 'systemLog'}},
                            'lineNumber': 14
                        }}},
                        '15': {'count': 7, 'statement': {'expr': {
                            'expr': {'binary': {'left': {'variable': '__barescriptIndex2'}, 'op': '+', 'right': {'number': 1.0}}},
                            'lineNumber': 15,
                            'name': '__barescriptIndex2'
                        }}},
                        '17': {'count': 1, 'statement': {'expr': {'expr': {'number': 0.0}, 'lineNumber': 17, 'name': 'ix'}}},
                        '18': {'count': 7, 'statement': {'jump': {
                            'expr': {'unary': {'expr': {'variable': 'true'}, 'op': '!'}},
                            'label': '__barescriptDone3',
                            'lineNumber': 18
                        }}},
                        '19': {'count': 6, 'statement': {'jump': {
                            'expr': {'unary': {
                                'expr': {'binary': {'left': {'variable': 'ix'}, 'op': '==', 'right': {'number': 5.0}}},
                                'op': '!'
                            }},
                            'label': '__barescriptDone4',
                            'lineNumber': 19
                        }}},
                        '20': {'count': 1, 'statement': {'jump': {'label': '__barescriptDone3', 'lineNumber': 20}}},
                        '21': {'count': 5, 'statement': {'label': {'lineNumber': 21, 'name': '__barescriptDone4'}}},
                        '22': {'count': 5, 'statement': {'expr': {
                            'expr': {'binary': {'left': {'variable': 'ix'}, 'op': '+', 'right': {'number': 1.0}}},
                            'lineNumber': 22,
                            'name': 'ix'
                        }}},
                        '23': {'count': 5, 'statement': {'jump': {
                            'expr': {'unary': {
                                'expr': {'binary': {'left': {'variable': 'ix'}, 'op': '==', 'right': {'number': 3.0}}},
                                'op': '!'
                            }},
                            'label': '__barescriptDone5',
                            'lineNumber': 23
                        }}},
                        '24': {'count': 1, 'statement': {'jump': {'label': '__barescriptLoop3', 'lineNumber': 24}}},
                        '25': {'count': 4, 'statement': {'label': {'lineNumber': 25, 'name': '__barescriptDone5'}}},
                        '26': {'count': 5, 'statement': {'jump': {
                            'expr': {'variable': 'true'},
                            'label': '__barescriptLoop3',
                            'lineNumber': 26
                        }}},
                        '28': {'count': 1, 'statement': {'return': {'expr': {'variable': 'true'}, 'lineNumber': 28}}},
                        '31': {'count': 1, 'statement': {'return': {'expr': {'function': {'args': [], 'name': 'main'}}, 'lineNumber': 31}}}
                    }
                }
            }
        })


    def test_execute_script_coverage_include(self):
        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'util.bare')
            return 'b = 2'

        script = barescript_validate_script({
            'scriptName': 'test.bare',
            'scriptLines': [
                'include <sysutil.bare>',
                '',
                "include 'util.bare'"
            ],
            'statements': [
                {'include': {'includes': [{'url': 'sysutil.bare', 'system': True}], 'lineNumber': 1}},
                {'include': {'includes': [{'url': 'util.bare'}], 'lineNumber': 3}}
            ]
        })
        options = {
            'globals': {SYSTEM_GLOBAL_COVERAGE_NAME: {'enabled': True}},
            'fetchFn': fetch_fn
        }
        SYSTEM_INCLUDES['sysutil.bare'] = 'a = 1'
        try:
            self.assertIsNone(execute_script(script, options))
        finally:
            del SYSTEM_INCLUDES['sysutil.bare']
        self.assertEqual(options['globals']['a'], 1)
        self.assertEqual(options['globals']['b'], 2)
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_COVERAGE_NAME], {
            'enabled': True,
            'scripts': {
                'test.bare': {
                    'script': script,
                    'covered': {
                        '1': {
                            'statement': {'include': {'lineNumber': 1, 'includes': [ {'url': 'sysutil.bare', 'system': True}]}},
                            'count': 1
                        },
                        '3': {
                            'statement': {'include': {'lineNumber': 3, 'includes': [ {'url': 'util.bare'}]}},
                            'count': 1
                        }
                    }
                },
                'util.bare': {
                    'script': {
                        'statements': [
                            {'expr': {'name': 'b', 'expr': {'number': 2.0}, 'lineNumber': 1}}
                        ],
                        'scriptLines': [
                            'b = 2'
                        ],
                        'scriptName': 'util.bare'
                    },
                    'covered': {
                        '1': {
                            'statement': {'expr': {'name': 'b', 'expr': {'number': 2.0}, 'lineNumber': 1}},
                            'count': 1
                        }
                    }
                }
            }
        })


    def test_execute_script_coverage_disabled(self):
        script = barescript_validate_script({
            'scriptName': 'test.bare',
            'scriptLines': [
                'include <sysutil.bare>',
                'a = 5',
                'return a + b'
            ],
            'statements': [
                {'include': {'includes': [{'url': 'sysutil.bare', 'system': True}], 'lineNumber': 1}},
                {'expr': {'name': 'a', 'expr': {'number': 5}, 'lineNumber': 2}},
                {'expr': {'name': 'b', 'expr': {'number': 7}, 'lineNumber': 3}},
                {'return': {'expr': {'binary': {'op': '+', 'left': {'variable': 'a'}, 'right': {'variable': 'b'}}}, 'lineNumber': 4}}
            ]
        })
        options = {
            'globals': {SYSTEM_GLOBAL_COVERAGE_NAME: {'enabled': False}}
        }
        SYSTEM_INCLUDES['sysutil.bare'] = 'b = 7'
        try:
            self.assertEqual(execute_script(script, options), 12)
        finally:
            del SYSTEM_INCLUDES['sysutil.bare']
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_COVERAGE_NAME], {'enabled': False})


    def test_execute_script_coverage_non_object(self):
        script = barescript_validate_script({
            'scriptName': 'test.bare',
            'scriptLines': [
                'a = 5',
                'b = 7',
                'return a + b'
            ],
            'statements': [
                {'expr': {'name': 'a', 'expr': {'number': 5}, 'lineNumber': 1}},
                {'expr': {'name': 'b', 'expr': {'number': 7}, 'lineNumber': 2}},
                {'return': {'expr': {'binary': {'op': '+', 'left': {'variable': 'a'}, 'right': {'variable': 'b'}}}, 'lineNumber': 3}}
            ]
        })
        options = {'globals': {SYSTEM_GLOBAL_COVERAGE_NAME: 42}}
        self.assertEqual(execute_script(script, options), 12)
        self.assertEqual(options['globals'][SYSTEM_GLOBAL_COVERAGE_NAME], 42)


    def test_execute_script_coverage_function_redefined(self):
        # Defining a function named for the coverage global ends coverage recording
        script = barescript_parse_script([
            'a = 5',
            f'function {SYSTEM_GLOBAL_COVERAGE_NAME}():',
            'endfunction',
            'b = 7',
            'return a + b'
        ], 1, 'test.bare')
        coverage = {'enabled': True}
        options = {'globals': {SYSTEM_GLOBAL_COVERAGE_NAME: coverage}}
        self.assertEqual(execute_script(script, options), 12)
        self.assertTrue(callable(options['globals'][SYSTEM_GLOBAL_COVERAGE_NAME]))
        self.assertListEqual(sorted(coverage['scripts']['test.bare']['covered'].keys()), ['1', '2', '4', '5'])


    def test_execute_script_globals_replaced(self):
        # A function called after the options' globals are replaced reads the new globals
        globals_new = {'testHelper': lambda unused_args, unused_options: 'new'}
        def replace_globals(unused_args, options):
            options['globals'] = globals_new
        script = barescript_parse_script([
            'function testHelper():',
            "    return 'old'",
            'endfunction',
            'function testFn():',
            '    return testHelper()',
            'endfunction',
            'replaceGlobals()',
            'return [testHelper(), testFn()]'
        ])
        self.assertListEqual(execute_script(script, {'globals': {'replaceGlobals': replace_globals}}), ['old', 'new'])


    def test_execute_script_coverage_object_changed(self):
        # Changing the coverage global's "enabled" with objectAssign or objectDelete takes effect on the next call
        for change, enabled, expected in [
            ("objectAssign(__barescriptCoverage, {'enabled': false})", 'true', {'3': 1}),
            ("objectDelete(__barescriptCoverage, 'enabled')", 'true', {'3': 1}),
            ("objectAssign(__barescriptCoverage, {'enabled': true})", 'false', {'3': 2})
        ]:
            script = barescript_parse_script([
                f"__barescriptCoverage = {{'enabled': {enabled}}}",
                'function testFn():',
                '    return 1',
                'endfunction',
                'testFn()',
                change,
                'testFn()',
                'testFn()'
            ], 1, 'test.bare')
            globals_ = {}
            self.assertIsNone(execute_script(script, {'globals': globals_}))
            covered = globals_[SYSTEM_GLOBAL_COVERAGE_NAME].get('scripts', {}).get('test.bare', {}).get('covered', {})
            self.assertDictEqual({lineno: value['count'] for lineno, value in covered.items()}, expected, change)


    def test_execute_script_statement_count_float(self):
        # A non-integer statement count restarts from the script's statements
        script = barescript_parse_script(['a = 1', 'b = 2', 'return a + b'])
        options = {'statementCount': 0.5}
        self.assertEqual(execute_script(script, options), 3)
        self.assertEqual(options['statementCount'], 3)


    def test_execute_script_statement_count_changed(self):
        # Statements count on from a statement count a Python function changes - to a float, a bool, a large int, or
        # nothing - as runtime.py counts it
        def run(count, max_statements=None):
            def set_count(unused_args, options):
                if count is None:
                    del options['statementCount']
                else:
                    options['statementCount'] = count
            script = barescript_parse_script(['i = 0', 'setCount()', 'while i < 3:', '    i = i + 1', 'endwhile', 'return i'])
            options = {'globals': {'setCount': set_count}}
            if max_statements is not None:
                options['maxStatements'] = max_statements
            try:
                result = execute_script(script, options)
            except (BareScriptRuntimeError, KeyError) as exc:
                result = f'{type(exc).__name__}: {exc}'
            return result, options.get('statementCount')

        self.assertTupleEqual(run(0.5), (3, 10.5))
        self.assertTupleEqual(run(True), (3, 11))
        self.assertTupleEqual(run(2 ** 70), ('BareScriptRuntimeError: :3: Exceeded maximum script statements (1000000000.0)', 2 ** 70 + 1))
        self.assertTupleEqual(run(0.5, 5), ('BareScriptRuntimeError: :4: Exceeded maximum script statements (5)', 5.5))
        self.assertTupleEqual(run(None), ("KeyError: 'statementCount'", None))


    def test_execute_script_local_unassigned(self):
        # A function's unassigned local variable reads the global variable of the same name
        script = barescript_parse_script([
            'function testFn():',
            '    if false:',
            '        x = 1',
            '    endif',
            '    return x',
            'endfunction',
            'return testFn()'
        ])
        self.assertIsNone(execute_script(script, {'globals': {}}))
        self.assertEqual(execute_script(script, {'globals': {'x': 5}}), 5)


    def test_execute_script_coverage_no_name(self):
        script = barescript_validate_script({
            'scriptLines': [
                'a = 5',
                'b = 7',
                'return a + b'
            ],
            'statements': [
                {'expr': {'name': 'a', 'expr': {'number': 5}, 'lineNumber': 1}},
                {'expr': {'name': 'b', 'expr': {'number': 7}, 'lineNumber': 2}},
                {'return': {'expr': {'binary': {'op': '+', 'left': {'variable': 'a'}, 'right': {'variable': 'b'}}}, 'lineNumber': 3}}
            ]
        })
        options = {'globals': {SYSTEM_GLOBAL_COVERAGE_NAME: {'enabled': True}}}
        self.assertEqual(execute_script(script, options), 12)
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_COVERAGE_NAME], {'enabled': True})


    def test_execute_script_coverage_no_linenos(self):
        script = barescript_validate_script({
            'scriptName': 'test.bare',
            'scriptLines': [
                'a = 5',
                'b = 7',
                'return a + b'
            ],
            'statements': [
                {'expr': {'name': 'a', 'expr': {'number': 5}}},
                {'expr': {'name': 'b', 'expr': {'number': 7}}},
                {'return': {'expr': {'binary': {'op': '+', 'left': {'variable': 'a'}, 'right': {'variable': 'b'}}}}}
            ]
        })
        options = {'globals': {SYSTEM_GLOBAL_COVERAGE_NAME: {'enabled': True}}}
        self.assertEqual(execute_script(script, options), 12)
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_COVERAGE_NAME], {'enabled': True})


    def test_function(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'multiplyNumbers',
                        'args': ['a', 'b'],
                        'statements': [
                            {'expr': {'name': 'c', 'expr': {'variable': 'b'}}},
                            {'return': {
                                'expr': {'binary': {'op': '*', 'left': {'variable': 'a'}, 'right': {'variable': 'c'}}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'multiplyNumbers', 'args': [{'number': 5}, {'number': 7}]}}
                }}
            ]
        })
        self.assertEqual(execute_script(script), 35)


    def test_function_missing_arg(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'createPair',
                        'args': ['a', 'b'],
                        'statements': [
                            {'return': {
                                'expr': {'function': {'name': 'arrayNew', 'args': [{'variable': 'a'}, {'variable': 'b'}]}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'createPair', 'args': [{'number': 5}]}}
                }}
            ]
        })
        self.assertListEqual(execute_script(script), [5, None])


    def test_function_last_arg_array(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'test',
                        'args': ['a', 'b'],
                        'lastArgArray': True,
                        'statements': [
                            {'return': {
                                'expr': {'function': {'name': 'arrayNew', 'args': [{'variable': 'a'}, {'variable': 'b'}]}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'test', 'args': [{'number': 1}, {'number': 2}, {'number': 3}]}}
                }}
            ]
        })
        self.assertListEqual(execute_script(script), [1, [2, 3]])


    def test_function_last_arg_array_missing(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'test',
                        'args': ['a', 'b'],
                        'lastArgArray': True,
                        'statements': [
                            {'return': {
                                'expr': {'function': {'name': 'arrayNew', 'args': [{'variable': 'a'}, {'variable': 'b'}]}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'test', 'args': [{'number': 1}]}}
                }}
            ]
        })
        self.assertListEqual(execute_script(script), [1, []])


    def test_function_last_arg_array_missing_intermediate(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'test',
                        'args': ['a', 'b', 'c'],
                        'lastArgArray': True,
                        'statements': [
                            {'return': {
                                'expr': {'function': {
                                    'name': 'arrayNew', 'args': [{'variable': 'a'}, {'variable': 'b'}, {'variable': 'c'}]
                                }}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'test', 'args': [{'number': 1}]}}
                }}
            ]
        })
        self.assertListEqual(execute_script(script), [1, None, []])


    def test_function_async(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'async': True,
                        'name': 'multiplyNumbers',
                        'args': ['a', 'b'],
                        'statements': [
                            {'expr': {'name': 'c', 'expr': {'variable': 'b'}}},
                            {'return': {
                                'expr': {'binary': {'op': '*', 'left': {'variable': 'a'}, 'right': {'variable': 'c'}}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'multiplyNumbers', 'args': [{'number': 5}, {'number': 7}]}}
                }}
            ]
        })
        self.assertEqual(execute_script(script), 35)


    def test_function_async_missing_arg(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'async': True,
                        'name': 'createPair',
                        'args': ['a', 'b'],
                        'statements': [
                            {'return': {
                                'expr': {'function': {'name': 'arrayNew', 'args': [{'variable': 'a'}, {'variable': 'b'}]}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'createPair', 'args': [{'number': 5}]}}
                }}
            ]
        })
        self.assertListEqual(execute_script(script), [5, None])


    def test_function_async_last_arg_array(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'async': True,
                        'name': 'test',
                        'args': ['a', 'b'],
                        'lastArgArray': True,
                        'statements': [
                            {'return': {
                                'expr': {'function': {'name': 'arrayNew', 'args': [{'variable': 'a'}, {'variable': 'b'}]}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'test', 'args': [{'number': 1}, {'number': 2}, {'number': 3}]}}
                }}
            ]
        })
        self.assertListEqual(execute_script(script), [1, [2, 3]])


    def test_function_async_last_arg_array_missing(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'async': True,
                        'name': 'test',
                        'args': ['a', 'b'],
                        'lastArgArray': True,
                        'statements': [
                            {'return': {
                                'expr': {'function': {'name': 'arrayNew', 'args': [{'variable': 'a'}, {'variable': 'b'}]}}
                            }}
                        ]
                    }
                },
                {'return': {
                    'expr': {'function': {'name': 'test', 'args': [{'number': 1}]}}
                }}
            ]
        })
        self.assertListEqual(execute_script(script), [1, []])


    def test_function_error(self):
        script = barescript_validate_script({
            'statements': [
                {'return': {
                    'expr': {'function': {'name': 'errorFunction'}}
                }}
            ]
        })

        def error_function(unused_args, unused_options):
            raise ValueError('unexpected error')

        options = {'globals': {'errorFunction': error_function}}
        self.assertIsNone(execute_script(script, options))


    def test_function_argument_error(self):
        script = barescript_validate_script({
            'statements': [
                {'return': {
                    'expr': {'function': {'name': 'errorFunction'}}
                }}
            ]
        })

        def error_function(unused_args, unused_options):
            raise ValueArgsError('myArg', None, -1)

        options = {'globals': {'errorFunction': error_function}}
        self.assertEqual(execute_script(script, options), -1)


    def test_function_error_log(self):
        script = barescript_validate_script({
            'statements': [
                {'return': {
                    'expr': {'function': {'name': 'errorFunction'}}
                }}
            ]
        })

        def error_function(unused_args, unused_options):
            raise ValueError('unexpected error')

        logs = []
        def log_fn(message):
            logs.append(message)

        options = {'globals': {'errorFunction': error_function}, 'logFn': log_fn, 'debug': True}
        self.assertIsNone(execute_script(script, options))
        self.assertListEqual(logs, ['BareScript: Function "errorFunction" failed with error: unexpected error'])


    def test_function_error_log_no_debug(self):
        script = barescript_validate_script({
            'statements': [
                {'return': {
                    'expr': {'function': {'name': 'errorFunction'}}
                }}
            ]
        })

        def error_function(unused_args, unused_options):
            raise ValueError('unexpected error')

        logs = []
        def log_fn(message):
            logs.append(message)
        log_fn('empty')

        options = {'globals': {'errorFunction': error_function}, 'logFn': log_fn, 'debug': False}
        self.assertIsNone(execute_script(script, options))
        self.assertListEqual(logs, ['empty'])


    def test_function_native_call(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'multiplyNumbers',
                        'args': ['a', 'b'],
                        'statements': [
                            {'expr': {'name': 'c', 'expr': {'variable': 'b'}}},
                            {'return': {
                                'expr': {'binary': {'op': '*', 'left': {'variable': 'a'}, 'right': {'variable': 'c'}}}
                            }}
                        ]
                    }
                }
            ]
        })
        globals_ = {}
        execute_script(script, {'globals': globals_})
        options = {'globals': globals_}
        self.assertEqual(globals_['multiplyNumbers']([2, 3], options), 6)
        self.assertEqual(options['statementCount'], 2)


    def test_jump(self):
        script = barescript_validate_script({
            'statements': [
                {'expr': {'name': 'a', 'expr': {'number': 5}}},
                {'jump': {'label': 'lab2'}},
                {'label': {'name': 'lab'}},
                {'expr': {'name': 'a', 'expr': {'number': 6}}},
                {'jump': {'label': 'lab3'}},
                {'label': {'name': 'lab2'}},
                {'expr': {'name': 'a', 'expr': {'number': 7}}},
                {'jump': {'label': 'lab'}},
                {'label': {'name': 'lab3'}},
                {'return': {'expr': {'variable': 'a'}}}
            ]
        })
        self.assertEqual(execute_script(script), 6)


    def test_jumpif(self):
        script = barescript_validate_script({
            'statements': [
                {'expr': {'name': 'n', 'expr': {'number': 10}}},
                {'expr': {'name': 'i', 'expr': {'number': 0}}},
                {'expr': {'name': 'a', 'expr': {'number': 0}}},
                {'expr': {'name': 'b', 'expr': {'number': 1}}},
                {'label': {'name': 'fib'}},
                {'jump': {
                    'label': 'fibend',
                    'expr': {'binary': {'op': '>=', 'left': {'variable': 'i'}, 'right': {'variable': 'n'}}}
                }},
                {'expr': {'name': 'tmp', 'expr': {'variable': 'b'}}},
                {'expr': {
                    'name': 'b',
                    'expr': {'binary': {'op': '+', 'left': {'variable': 'a'}, 'right': {'variable': 'b'}}}
                }},
                {'expr': {'name': 'a', 'expr': {'variable': 'tmp'}}},
                {'expr': {'name': 'i', 'expr': {'binary': {'op': '+', 'left': {'variable': 'i'}, 'right': {'number': 1}}}}},
                {'jump': {'label': 'fib'}},
                {'label': {'name': 'fibend'}},
                {'return': {'expr': {'variable': 'a'}}}
            ]
        })
        self.assertEqual(execute_script(script), 55)


    def test_jumpif_non_boolean(self):
        script = barescript_validate_script({
            'statements': [
                {'jump': {
                    'label': 'label',
                    'expr': {'function': {'name': 'arrayNew', 'args': []}}
                }},
                {'return': {'expr': {'number': 2}}},
                {'label': {'name':  'label'}},
                {'return': {'expr': {'number': 1}}}
            ]
        })
        self.assertEqual(execute_script(script), 2)


    def test_jump_error_unknown_label(self):
        script = barescript_validate_script({
            'statements': [
                {'jump': {'label': 'unknownLabel'}}
            ]
        })
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            execute_script(script)
        self.assertEqual(str(cm_exc.exception), 'Unknown jump label "unknownLabel"')


    def test_jump_error_unknown_label_script_name(self):
        script = barescript_validate_script({
            'scriptName': 'test.bare',
            'statements': [
                {'jump': {'label': 'unknownLabel', 'lineNumber': 1}}
            ]
        })
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            execute_script(script)
        self.assertEqual(str(cm_exc.exception), 'test.bare:1: Unknown jump label "unknownLabel"')


    def test_jump_label_indexes_cache(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'countTo',
                        'args': ['n'],
                        'statements': [
                            {'expr': {'name': 'i', 'expr': {'number': 0}}},
                            {'label': {'name': 'loop'}},
                            {'expr': {
                                'name': 'i',
                                'expr': {'binary': {'op': '+', 'left': {'variable': 'i'}, 'right': {'number': 1}}}
                            }},
                            {'jump': {
                                'label': 'loop',
                                'expr': {'binary': {'op': '<', 'left': {'variable': 'i'}, 'right': {'variable': 'n'}}}
                            }},
                            {'return': {'expr': {'variable': 'i'}}}
                        ]
                    }
                }
            ]
        })
        globals_ = {}
        execute_script(script, {'globals': globals_})
        options = {'globals': globals_}
        self.assertEqual(globals_['countTo']([3], options), 3)
        self.assertEqual(globals_['countTo']([5], options), 5)


    def test_jump_prototype_label_names(self):
        script = barescript_validate_script({
            'statements': [
                {'expr': {'name': 'a', 'expr': {'number': 1}}},
                {'jump': {'label': 'skip'}},
                {'label': {'name': 'skip'}},
                {'jump': {'label': 'constructor'}},
                {'label': {'name': 'constructor'}},
                {'jump': {'label': '__proto__'}},
                {'label': {'name': '__proto__'}},
                {'expr': {'name': 'a', 'expr': {'number': 2}}},
                {'return': {'expr': {'variable': 'a'}}}
            ]
        })
        self.assertEqual(execute_script(script), 2)


    def test_unknown_statement_noop(self):
        # An unvalidated, unknown statement kind executes as a no-op
        script = {
            'statements': [
                {'unknown': {}},
                {'return': {'expr': {'number': 1}}}
            ]
        }
        self.assertEqual(execute_script(script), 1)


    def test_return(self):
        script = barescript_validate_script({
            'statements': [
                {'return': {'expr': {'number': 5}}}
            ]
        })
        self.assertEqual(execute_script(script), 5)


    def test_return_blank(self):
        script = barescript_validate_script({
            'statements': [
                {'return': {}}
            ]
        })
        self.assertIsNone(execute_script(script))


    def test_include(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url in ('test.bare', 'test2.bare'), True)
            return 'b = 2' if url == 'test2.bare' else '''\
include 'test2.bare'
a = 1
'''

        options = {'globals': {}, 'fetchFn': fetch_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertEqual(options['globals']['a'], 1)
        self.assertEqual(options['globals']['b'], 2)


    def test_include_twice(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}},
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'test.bare')
            return 'a = if(a, a + 1, 1)'

        options = {'globals': {}, 'fetchFn': fetch_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertEqual(options['globals']['a'], 1)
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_INCLUDES_NAME], {'test.bare': True})


    def test_include_grouped_nested(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}, {'url': 'test2.bare'}]}}
            ]
        })

        urls = []
        def fetch_fn(request):
            url = request['url']
            urls.append(url)
            return 'a = 1' if url == 'test2.bare' else '''\
include 'test2.bare'
b = a
'''

        options = {'globals': {}, 'fetchFn': fetch_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertEqual(options['globals']['a'], 1)
        self.assertEqual(options['globals']['b'], 1)
        self.assertListEqual(urls, ['test.bare', 'test2.bare'])
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_INCLUDES_NAME], {'test.bare': True, 'test2.bare': True})


    def test_include_nested(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}},
                {'include': {'includes': [{'url': 'test2.bare'}]}},
                {'include': {'includes': [{'url': 'test3.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            if url == 'test3.bare':
                return '''\
function test3_fn():
endfunction
'''
            elif url == 'test2.bare':
                return '''\
include 'test3.bare'
test3_fn()
'''
            else: # url == 'test.bare'
                return '''\
include 'test2.bare'
include 'test3.bare'
'''

        options = {'globals': {}, 'fetchFn': fetch_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_INCLUDES_NAME], {'test.bare': True, 'test2.bare': True, 'test3.bare': True})


    def test_include_no_fetch_fn(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        options = {}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            self.assertIsNone(execute_script(script, options))
        self.assertEqual(str(cm_exc.exception), 'Include of "test.bare" failed')


    def test_include_system(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare', 'system': True}]}}
            ]
        })

        options = {'globals': {}}
        SYSTEM_INCLUDES['test.bare'] = 'a = 1'
        try:
            self.assertIsNone(execute_script(script, options))
            self.assertEqual(options['globals']['a'], 1)
            self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_INCLUDES_NAME], {'<test.bare>': True})
        finally:
            del SYSTEM_INCLUDES['test.bare']


    def test_include_system_and_local_same_name(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare', 'system': True}, {'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            self.assertEqual(request['url'], 'test.bare')
            return 'b = 2'

        options = {'globals': {}, 'fetchFn': fetch_fn}
        SYSTEM_INCLUDES['test.bare'] = 'a = 1'
        try:
            self.assertIsNone(execute_script(script, options))
            self.assertEqual(options['globals']['a'], 1)
            self.assertEqual(options['globals']['b'], 2)
            self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_INCLUDES_NAME], {'<test.bare>': True, 'test.bare': True})
        finally:
            del SYSTEM_INCLUDES['test.bare']


    def test_include_local_and_system_same_name(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}},
                {'include': {'includes': [{'url': 'test.bare', 'system': True}]}}
            ]
        })

        def fetch_fn(request):
            self.assertEqual(request['url'], 'test.bare')
            return 'b = 2'

        options = {'globals': {}, 'fetchFn': fetch_fn}
        SYSTEM_INCLUDES['test.bare'] = 'a = 1'
        try:
            self.assertIsNone(execute_script(script, options))
            self.assertEqual(options['globals']['a'], 1)
            self.assertEqual(options['globals']['b'], 2)
            self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_INCLUDES_NAME], {'<test.bare>': True, 'test.bare': True})
        finally:
            del SYSTEM_INCLUDES['test.bare']


    def test_include_system_unknown(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare', 'system': True}]}}
            ]
        })

        options = {'globals': {}}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            execute_script(script, options)
        self.assertEqual(str(cm_exc.exception), 'Include of "test.bare" failed')


    def test_include_system_url_fn(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare', 'system': True}]}}
            ]
        })

        options = {'globals': {}, 'urlFn': lambda url: f'/base/{url}'}
        SYSTEM_INCLUDES['test.bare'] = 'a = 1'
        try:
            self.assertIsNone(execute_script(script, options))
            self.assertEqual(options['globals']['a'], 1)
            self.assertDictEqual(options['globals'][SYSTEM_GLOBAL_INCLUDES_NAME], {'<test.bare>': True})
        finally:
            del SYSTEM_INCLUDES['test.bare']


    def test_include_multiple(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare', 'system': True}, {'url': 'test2.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'test2.bare')
            return 'b = a + 1'

        options = {'globals': {}, 'fetchFn': fetch_fn}
        SYSTEM_INCLUDES['test.bare'] = 'a = 1'
        try:
            self.assertIsNone(execute_script(script, options))
            self.assertEqual(options['globals']['a'], 1)
            self.assertEqual(options['globals']['b'], 2)
        finally:
            del SYSTEM_INCLUDES['test.bare']


    def test_include_subdir(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'lib/test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url in ('lib/test.bare', os.path.join('lib', 'test2.bare')), True)
            return 'b = 2' if url.endswith('test2.bare') else '''\
include 'test2.bare'
a = 1
'''

        options = {'globals': {}, 'fetchFn': fetch_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertEqual(options['globals']['a'], 1)
        self.assertEqual(options['globals']['b'], 2)


    def test_include_absolute(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url in ('test.bare', 'http://foo.local/test2.bare'), True)
            return 'b = 2' if url.endswith('test2.bare') else '''\
include 'http://foo.local/test2.bare'
a = 1
'''

        options = {'globals': {}, 'fetchFn': fetch_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertEqual(options['globals']['a'], 1)
        self.assertEqual(options['globals']['b'], 2)


    def test_include_lint(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'test.bare')
            return '''\
function test(a):
endfunction
'''

        logs = []
        def log_fn(message):
            logs.append(message)

        options = {'debug': True, 'globals': {}, 'fetchFn': fetch_fn, 'logFn': log_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertListEqual(logs, [
            'BareScript: Include "test.bare" static analysis... 1 warning:',
            'BareScript: test.bare:1: Unused argument "a" of function "test"'
        ])


    def test_include_lint_multiple(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'test.bare')
            return '''\
function test(a, b):
endfunction
'''

        logs = []
        def log_fn(message):
            logs.append(message)

        options = {'debug': True, 'globals': {}, 'fetchFn': fetch_fn, 'logFn': log_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertListEqual(logs, [
            'BareScript: Include "test.bare" static analysis... 2 warnings:',
            'BareScript: test.bare:1: Unused argument "a" of function "test"',
            'BareScript: test.bare:1: Unused argument "b" of function "test"'
        ])


    def test_include_lint_ok(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'test.bare')
            return '''\
function test():
endfunction
'''

        logs = []
        def log_fn(message):
            logs.append(message)
        log_fn('empty')

        options = {'debug': True, 'globals': {}, 'fetchFn': fetch_fn, 'logFn': log_fn}
        self.assertIsNone(execute_script(script, options))
        self.assertListEqual(logs, ['empty'])


    def test_barescript_lint_script(self):
        script = barescript_validate_script({'statements': [], 'scriptName': 'test.bare', 'scriptLines': []})
        self.assertListEqual(barescript_lint_script(script), ['test.bare:1: Empty script'])

        # Call again (the lint globals are already initialized)
        self.assertListEqual(barescript_lint_script(script), ['test.bare:1: Empty script'])


    def test_barescript_lint_script_globals(self):
        script = barescript_validate_script({
            'statements': [
                {'function': {'name': 'testFn', 'statements': [
                    {'return': {'expr': {'function': {'name': 'unknownFn'}}}}
                ]}}
            ]
        })
        self.assertListEqual(barescript_lint_script(script, {}), [
            ':1: Unknown global variable "unknownFn"'
        ])


    def test_barescript_parse_script(self):
        script = barescript_parse_script('a = 1 + \\\n    2\nfunction foo():\n    return a\nendfunction', 1, 'test.bare')
        self.assertDictEqual(script, {
            'statements': [
                {'expr': {
                    'name': 'a',
                    'expr': {'binary': {'op': '+', 'left': {'number': 1}, 'right': {'number': 2}}},
                    'lineNumber': 1,
                    'lineCount': 2
                }},
                {'function': {'name': 'foo', 'statements': [{'return': {'lineNumber': 4, 'expr': {'variable': 'a'}}}], 'lineNumber': 3}}
            ],
            'scriptLines': ['a = 1 + \\', '    2', 'function foo():', '    return a', 'endfunction'],
            'scriptName': 'test.bare'
        })

        # Call again (the parser globals are already initialized)
        self.assertDictEqual(barescript_parse_script('b = 2'), {
            'statements': [{'expr': {'name': 'b', 'expr': {'number': 2}, 'lineNumber': 1}}],
            'scriptLines': ['b = 2']
        })


    def test_barescript_parse_script_error(self):
        with self.assertRaises(BareScriptParserError) as cm_exc:
            barescript_parse_script('a = ', 1, 'test.bare')
        self.assertEqual(cm_exc.exception.error, 'Syntax error')
        self.assertEqual(cm_exc.exception.line, 'a = ')
        self.assertEqual(cm_exc.exception.column_number, 4)
        self.assertEqual(cm_exc.exception.line_number, 1)
        self.assertEqual(cm_exc.exception.script_name, 'test.bare')
        self.assertEqual(str(cm_exc.exception), 'test.bare:1: Syntax error\na = \n   ^\n')

        # No script name
        with self.assertRaises(BareScriptParserError) as cm_exc:
            barescript_parse_script('a = ')
        self.assertEqual(str(cm_exc.exception), ':1: Syntax error\na = \n   ^\n')


    def test_barescript_parse_script_error_long_line(self):
        # Long line, error on the left
        with self.assertRaises(BareScriptParserError) as cm_exc:
            barescript_parse_script(f'a = * {"x" * 130}', 1, 'test.bare')
        self.assertEqual(cm_exc.exception.error, 'Syntax error')
        self.assertEqual(cm_exc.exception.column_number, 5)

        # Long line, error on the right
        with self.assertRaises(BareScriptParserError) as cm_exc:
            barescript_parse_script(f'a = 1 + {"b * " * 60}', 1, 'test.bare')
        self.assertEqual(cm_exc.exception.error, 'Syntax error')
        self.assertEqual(cm_exc.exception.column_number, 248)

        # Long line, error in the middle
        with self.assertRaises(BareScriptParserError) as cm_exc:
            barescript_parse_script(f'a = foo({"1, " * 45}* {"1, " * 45}2)', 1, 'test.bare')
        self.assertEqual(cm_exc.exception.error, 'Syntax error')
        self.assertEqual(cm_exc.exception.column_number, 143)


    def test_barescript_parse_expression(self):
        self.assertDictEqual(barescript_parse_expression('1 + 2 * 3'), {
            'binary': {'op': '+', 'left': {'number': 1}, 'right': {'binary': {'op': '*', 'left': {'number': 2}, 'right': {'number': 3}}}}
        })

        # Array literals
        self.assertDictEqual(barescript_parse_expression('[1, 2]', None, None, True), {
            'function': {'name': 'arrayNew', 'args': [{'number': 1}, {'number': 2}]}
        })


    def test_barescript_parse_expression_error(self):
        with self.assertRaises(BareScriptParserError) as cm_exc:
            barescript_parse_expression('foo bar', 3, 'expr.bare')
        self.assertEqual(cm_exc.exception.error, 'Syntax error')
        self.assertEqual(cm_exc.exception.line, 'foo bar')
        self.assertEqual(cm_exc.exception.column_number, 4)
        self.assertEqual(cm_exc.exception.line_number, 3)
        self.assertEqual(cm_exc.exception.script_name, 'expr.bare')
        self.assertEqual(str(cm_exc.exception), 'expr.bare:3: Syntax error\nfoo bar\n   ^\n')

        # No line number
        with self.assertRaises(BareScriptParserError) as cm_exc:
            barescript_parse_expression('foo bar')
        self.assertIsNone(cm_exc.exception.line_number)
        self.assertIsNone(cm_exc.exception.script_name)
        self.assertEqual(str(cm_exc.exception), 'Syntax error\nfoo bar\n   ^\n')


    # Script models and globals may be shared across threads once populated; each thread uses its own
    # options (the runtime records the statement count there)
    def test_execute_script_threads(self):
        script = barescript_parse_script('''\
function fn(n):
    total = 0
    for i in arrayNew(1, 2, 3, 4, 5):
        total = total + i * n
    endfor
    return total + arrayLength(vArr) + objectGet(vObj, 'a')
endfunction
''')
        globals_ = {'vArr': [1, 2, 3], 'vObj': {'a': 10}}
        execute_script(script, {'globals': globals_})
        call_script = barescript_parse_script('return fn(vN)')

        def run():
            options = {'globals': dict(globals_, vN=2)}
            return execute_script(call_script, options), options['statementCount']

        # Run concurrently first so the threads race on the shared function's first call
        results = _run_threads(run)
        self.assertListEqual(results, [run()] * 8)
        self.assertEqual(results[0][0], 43)


    # The parser globals initialize lazily on first use - concurrent first-use callers must all observe
    # the complete parser
    def test_barescript_parse_script_threads(self):
        bare_script.runtime._PARSER_GLOBALS = None # pylint: disable=protected-access
        results = _run_threads(lambda: barescript_parse_script('a = 1 + 2'))
        self.assertListEqual(results, [barescript_parse_script('a = 1 + 2')] * 8)


    # The parse and lint wrappers' include libraries run on the package-selected runtime
    def test_barescript_parse_script_package_runtime(self):
        package_execute_script = bare_script.execute_script
        includes = []
        def execute_script_spy(script, options=None):
            includes.append(script['statements'][0]['include']['includes'][0]['url'])
            return package_execute_script(script, options)
        bare_script.runtime._PARSER_GLOBALS = None # pylint: disable=protected-access
        bare_script.runtime._LINT_GLOBALS = None # pylint: disable=protected-access
        bare_script.execute_script = execute_script_spy
        try:
            script = barescript_parse_script('a = 1')
            self.assertListEqual(barescript_lint_script(script), [])
        finally:
            bare_script.execute_script = package_execute_script
        self.assertListEqual(includes, ['barescriptParser.bare', 'barescriptLint.bare'])


    def test_barescript_lint_script_threads(self):
        bare_script.runtime._LINT_GLOBALS = None # pylint: disable=protected-access
        script = barescript_validate_script({'statements': [], 'scriptName': 'test.bare', 'scriptLines': []})
        self.assertListEqual(_run_threads(lambda: barescript_lint_script(script)), [['test.bare:1: Empty script']] * 8)


    def test_include_fetch_fn_error(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'test.bare')
            raise Exception('response error')

        options = {'fetchFn': fetch_fn}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            execute_script(script, options)
        self.assertEqual(str(cm_exc.exception), 'Include of "test.bare" failed')


    def test_include_parser_error(self):
        script = barescript_validate_script({
            'statements': [
                {'include': {'includes': [{'url': 'test.bare'}]}}
            ]
        })

        def fetch_fn(request):
            url = request['url']
            self.assertEqual(url, 'test.bare')
            return 'foo bar'

        options = {'fetchFn': fetch_fn}
        with self.assertRaises(BareScriptParserError) as cm_exc:
            execute_script(script, options)
        self.assertEqual(str(cm_exc.exception), '''\
test.bare:1: Syntax error
foo bar
   ^
''')


    def test_error_max_statements(self):
        script = barescript_validate_script({
            'statements': [
                {
                    'function': {
                        'name': 'fn',
                        'statements': [
                            {'expr': {'expr': {'variable': 'a'}}},
                            {'expr': {'expr': {'variable': 'b'}}}
                        ]
                    }
                },
                {'expr': {'expr': {'function': {'name': 'fn'}}}}
            ]
        })
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            execute_script(script, {'maxStatements': 3})
        self.assertEqual(str(cm_exc.exception), 'Exceeded maximum script statements (3)')
        self.assertIsNone(execute_script(script, {'maxStatements': 4}))
        self.assertIsNone(execute_script(script, {'maxStatements': 0}))


class TestEvaluateExpression(unittest.TestCase):

    def test_evaluate_expression(self):
        expr = barescript_validate_expression({
            'binary': {
                'op': '+',
                'left': {'number': 7},
                'right': {
                    'binary': {
                        'op': '*',
                        'left': {'number': 3},
                        'right': {
                            'function': {
                                'name': 'testNumber'
                            }
                        }
                    }
                }
            }
        })
        options = {'globals': {'testNumber': _test_number}}
        self.assertEqual(evaluate_expression(expr, options), 13)


    def test_no_globals(self):
        expr = barescript_validate_expression({'string': 'abc'})
        options = {}
        self.assertEqual(evaluate_expression(expr, options), 'abc')


    def test_string(self):
        expr = barescript_validate_expression({'string': 'abc'})
        self.assertEqual(evaluate_expression(expr), 'abc')


    def test_variable(self):
        expr = barescript_validate_expression({'variable': 'varName'})
        options = {'globals': {'varName': 4}}
        self.assertEqual(evaluate_expression(expr, options), 4)


    def test_variable_local(self):
        expr = barescript_validate_expression({'variable': 'varName'})
        locals_ = {'varName': 4}
        self.assertEqual(evaluate_expression(expr, None, locals_), 4)
        self.assertDictEqual(locals_, {'varName': 4})


    def test_variable_null_local_non_null_global(self):
        expr = barescript_validate_expression({'variable': 'varName'})
        options = {'globals': {'varName': 4}}
        locals_ = {'varName': None}
        self.assertEqual(evaluate_expression(expr, options, locals_), None)


    def test_variable_unknown(self):
        expr = barescript_validate_expression({'variable': 'varName'})
        self.assertEqual(evaluate_expression(expr), None)


    def test_variable_mapping_types(self):
        # Null globals, and options, globals, and locals that are dict subclasses
        expr = barescript_validate_expression({'variable': 'varName'})
        self.assertIsNone(evaluate_expression(expr, {'globals': None}))
        self.assertEqual(evaluate_expression(expr, collections.OrderedDict(globals={'varName': 1})), 1)
        self.assertEqual(evaluate_expression(expr, {'globals': collections.OrderedDict(varName=2)}), 2)
        self.assertEqual(evaluate_expression(expr, None, collections.OrderedDict(varName=3)), 3)


    def test_builtins_non_bool(self):
        expr = barescript_validate_expression({'function': {'name': 'abs', 'args': [{'number': -4}]}})
        self.assertEqual(evaluate_expression(expr, None, None, 1), 4)
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            evaluate_expression(expr, None, None, 0)
        self.assertEqual(str(cm_exc.exception), 'Undefined function "abs"')


    def test_variable_inherited_property_name(self):
        # Inherited property names must not resolve as global variables
        options = {'globals': {}}
        self.assertIsNone(evaluate_expression(barescript_validate_expression({'variable': '__proto__'}), options))
        self.assertIsNone(evaluate_expression(barescript_validate_expression({'variable': 'constructor'}), options))


    def test_variable_proto(self):
        # Assigning a "__proto__" variable sets an own global, not the object prototype
        script = barescript_validate_script({
            'statements': [
                {'expr': {'name': '__proto__', 'expr': {'function': {'name': 'objectNew', 'args': [{'string': 'x'}, {'number': 99}]}}}},
                {'return': {'expr': {'function': {'name': 'arrayNew', 'args': [
                    {'variable': 'x'},
                    {'function': {'name': 'systemType', 'args': [{'variable': '__proto__'}]}}
                ]}}}}
            ]
        })
        options = {}
        self.assertListEqual(execute_script(script, options), [None, 'object'])
        self.assertEqual(options['globals']['__proto__'], {'x': 99})


    def test_variable_function_local_proto(self):
        # A "__proto__" function argument is an own local, not the prototype; an unassigned local
        # (an inherited property name) does not resolve
        script = barescript_validate_script({
            'statements': [
                {'function': {
                    'name': 'testFn',
                    'args': ['__proto__'],
                    'statements': [
                        {'return': {'expr': {'function': {'name': 'arrayNew', 'args': [
                            {'variable': '__proto__'},
                            {'function': {'name': 'systemType', 'args': [{'variable': 'constructor'}]}}
                        ]}}}}
                    ]
                }},
                {'return': {'expr': {'function': {'name': 'testFn', 'args': [{'number': 5}]}}}}
            ]
        })
        self.assertListEqual(execute_script(script, {}), [5, 'null'])


    def test_variable_literal_null(self):
        expr = barescript_validate_expression({'variable': 'null'})
        self.assertEqual(evaluate_expression(expr), None)


    def test_variable_literal_true(self):
        expr = barescript_validate_expression({'variable': 'true'})
        self.assertEqual(evaluate_expression(expr), True)


    def test_variable_literal_false(self):
        expr = barescript_validate_expression({'variable': 'false'})
        self.assertEqual(evaluate_expression(expr), False)


    def test_variable_literal_binary_operands(self):
        # Keyword literals as binary expression operands
        for keyword in ('null', 'false', 'true'):
            expr = barescript_validate_expression({
                'binary': {
                    'op': '==',
                    'left': {'variable': keyword},
                    'right': {'variable': keyword}
                }
            })
            self.assertEqual(evaluate_expression(expr), True, keyword)


    def test_variable_null_binary_operands(self):
        # Null-valued globals as binary expression operands and function arguments
        options = {'globals': {'varNull': None, 'myFunc': lambda args, unusedOptions: args[0]}}
        expr_binary = barescript_validate_expression({
            'binary': {
                'op': '==',
                'left': {'variable': 'varNull'},
                'right': {'variable': 'varNull'}
            }
        })
        self.assertEqual(evaluate_expression(expr_binary, options), True)
        expr_function = barescript_validate_expression({
            'function': {'name': 'myFunc', 'args': [{'variable': 'varNull'}]}
        })
        self.assertEqual(evaluate_expression(expr_function, options), None)


    def test_function(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'myFunc',
                'args': [{'number': 1}, {'number': 2}]
            }
        })
        options = {
            'globals': {
                'myFunc': lambda args, unusedOptions: args[0] + args[1]
            }
        }
        self.assertEqual(evaluate_expression(expr, options), 3)


    def test_function_no_return(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'myFunc'
            }
        })

        def my_func(unused_args, unused_options):
            pass

        options = {
            'globals': {
                'myFunc': my_func
            }
        }
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_function_if(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'if',
                'args': [
                    {'variable': 'test'},
                    {'function': {'name': 'testValue', 'args': [{'string': 'a'}]}},
                    {'function': {'name': 'testValue', 'args': [{'function': {'name': 'testString'}}]}}
                ]
            }
        })

        test_values = []
        def test_value(args, unused_options):
            value, = args
            test_values.append(value)
            return value

        options = {
            'globals': {
                'test': True,
                'testString': _test_string,
                'testValue': test_value
            }
        }
        self.assertEqual(evaluate_expression(expr, options), 'a')
        self.assertListEqual(test_values, ['a'])
        options['globals']['test'] = False
        self.assertEqual(evaluate_expression(expr, options), 'abc')
        self.assertListEqual(test_values, ['a', 'abc'])


    def test_function_if_non_boolean(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'if',
                'args': [
                    {'function': {'name': 'arrayNew', 'args': []}},
                    {'number': 1},
                    {'number': 2}
                ]
            }
        })
        self.assertEqual(evaluate_expression(expr), 2)


    def test_function_if_no_value_expression(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'if'
            }
        })
        self.assertEqual(evaluate_expression(expr), None)


    def test_function_if_no_true_expression(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'if',
                'args': [
                    {'function': {'name': 'testNumber'}}
                ]
            }
        })
        options = {'globals': {'testNumber': _test_number}}
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_function_if_no_false_expression(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'if',
                'args': [
                    {'function': {'name': 'testFalse'}},
                    {'number': 1}
                ]
            }
        })
        options = {'globals': {'testFalse': _test_false}}
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_function_builtin(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'abs',
                'args': [
                    {'function': {'name': 'testNumber'}}
                ]
            }
        })
        options = {'globals': {'testNumber': _test_number}}
        self.assertEqual(evaluate_expression(expr, options), 2)


    def test_function_no_builtins(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'abs',
                'args': [
                    {'function': {'name': 'testNumber'}}
                ]
            }
        })
        options = {'globals': {'testNumber': _test_number}}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            evaluate_expression(expr, options, None, False)
        self.assertEqual(str(cm_exc.exception), 'Undefined function "abs"')


    def test_function_global(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'fnName',
                'args': [
                    {'function': {'name': 'testNumber'}}
                ]
            }
        })

        def fn_name(args, unused_options):
            number, = args
            return 2 * number

        options = {'globals': {'testNumber': _test_number, 'fnName': fn_name}}
        self.assertEqual(evaluate_expression(expr, options), 4)


    def test_function_local(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'fnLocal',
                'args': [
                    {'function': {'name': 'testNumber'}}
                ]
            }
        })

        def fn_local(args, unused_options):
            number, = args
            return 2 * number

        options = {'globals': {'testNumber': _test_number}}
        locals_ = {'fnLocal': fn_local}
        self.assertEqual(evaluate_expression(expr, options, locals_), 4)


    def test_function_local_null(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'fnLocal',
                'args': [
                    {'function': {'name': 'testString'}}
                ]
            }
        })
        options = {'globals': {'testString': _test_string, 'fnLocal': 'abc'}}
        locals_ = {'fnLocal': None}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            evaluate_expression(expr, options, locals_)
        self.assertEqual(str(cm_exc.exception), 'Undefined function "fnLocal"')


    def test_function_non_function(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'fnLocal',
                'args': [
                    {'function': {'name': 'testString'}}
                ]
            }
        })
        options = {'globals': {'testString': _test_string, 'fnLocal': 'abc'}}
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_function_non_function_log_fn(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'fnLocal',
                'args': [
                    {'function': {'name': 'testString'}}
                ]
            }
        })

        logs = []
        def log_fn(message):
            logs.append(message)

        options = {'globals': {'testString': _test_string, 'fnLocal': 'abc'}, 'logFn': log_fn, 'debug': True}
        self.assertEqual(evaluate_expression(expr, options), None)
        self.assertListEqual(logs, ['BareScript: Function "fnLocal" failed with error: \'str\' object is not callable'])


    def test_function_inherited_property_name(self):
        # Inherited property names must not resolve as callable global functions
        expr = barescript_validate_expression({'function': {'name': 'constructor'}})
        options = {'globals': {}}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            evaluate_expression(expr, options)
        self.assertEqual(str(cm_exc.exception), 'Undefined function "constructor"')


    def test_function_unknown(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'fnUnknown',
                'args': [
                    {'function': {'name': 'testString'}}
                ]
            }
        })
        options = {'globals': {}}
        locals_ = {'testString': _test_string}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            evaluate_expression(expr, options, locals_)
        self.assertEqual(str(cm_exc.exception), 'Undefined function "fnUnknown"')


    def test_function_unknown_no_globals(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'fnUnknown',
                'args': [
                    {'function': {'name': 'testString'}}
                ]
            }
        })
        locals_ = {'testString': _test_string}
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            evaluate_expression(expr, None, locals_)
        self.assertEqual(str(cm_exc.exception), 'Undefined function "fnUnknown"')


    def test_error_max_statements_library_error(self):
        # Library function argument errors must not disturb the statement counter
        script = barescript_validate_script({
            'statements': [
                {'expr': {'name': 'i', 'expr': {'number': 0}}},
                {'label': {'name': 'loop'}},
                {'expr': {'name': 'x', 'expr': {'function': {'name': 'arrayLength', 'args': [{'number': 0}]}}}},
                {'expr': {'name': 'i', 'expr': {'binary': {'op': '+', 'left': {'variable': 'i'}, 'right': {'number': 1}}}}},
                {'jump': {'label': 'loop', 'expr': {'binary': {'op': '<', 'left': {'variable': 'i'}, 'right': {'number': 50}}}}},
                {'return': {'expr': {'variable': 'i'}}}
            ]
        })
        self.assertEqual(execute_script(script, {'globals': {}}), 50)
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            execute_script(script, {'globals': {}, 'maxStatements': 100})
        self.assertEqual(str(cm_exc.exception), 'Exceeded maximum script statements (100)')


    def test_function_library_error_message(self):
        # Library function error messages must match the reference implementation exactly
        script = barescript_validate_script({
            'statements': [
                {'return': {'expr': {'function': {'name': 'stringFromCharCode', 'args': [
                    {'binary': {'op': '*', 'left': {'number': 1e308}, 'right': {'number': 10}}}
                ]}}}}
            ]
        })
        logs = []
        options = {'debug': True, 'logFn': logs.append}
        self.assertIsNone(execute_script(script, options))
        self.assertListEqual(logs, [
            'BareScript: Function "stringFromCharCode" failed with error: Invalid "charCodes" argument value, null'
        ])


    def test_function_args_model_mutation(self):
        # Mutating a function model's argument names between calls rebinds like the reference
        script = barescript_validate_script({
            'statements': [
                {'function': {
                    'name': 'fn',
                    'args': ['a'],
                    'statements': [
                        {'return': {'expr': {'variable': 'b'}}}
                    ]
                }}
            ]
        })
        globals_ = {}
        execute_script(script, {'globals': globals_})
        options = {'globals': globals_}
        self.assertIsNone(globals_['fn']([1, 2], options))
        script['statements'][0]['function']['args'].append('b')
        self.assertEqual(globals_['fn']([1, 2], options), 2)


    def test_function_library_override(self):
        # A library function name overridden in globals must be called instead of the library
        # implementation (guards the C runtime's library intrinsics)
        script = barescript_validate_script({
            'statements': [
                {'return': {
                    'expr': {'function': {'name': 'mathSqrt', 'args': [{'number': 16}]}}
                }}
            ]
        })
        self.assertEqual(execute_script(script), 4)
        options = {'globals': {'mathSqrt': lambda args, unused_options: args[0] + 100}}
        self.assertEqual(execute_script(script, options), 116)


    def test_function_intrinsic_alias_no_args(self):
        # An intrinsic library function called under another name without arguments takes the normal call - arrayNew
        # returns its null arguments, arrayLength's argument validation fails
        script = barescript_validate_script({
            'statements': [
                {'return': {'expr': {'function': {'name': 'arrayNew', 'args': [
                    {'function': {'name': 'aliasNew'}},
                    {'function': {'name': 'aliasLength'}},
                    {'function': {'name': 'arrayNew'}}
                ]}}}}
            ]
        })
        logs = []
        options = {
            'debug': True,
            'logFn': logs.append,
            'globals': {'aliasNew': SCRIPT_FUNCTIONS['arrayNew'], 'aliasLength': SCRIPT_FUNCTIONS['arrayLength']}
        }
        self.assertListEqual(execute_script(script, options), [None, None, None])
        self.assertListEqual(logs, [
            'BareScript: Function "aliasLength" failed with error: object of type \'NoneType\' has no len()'
        ])


    def test_function_script_function_no_globals(self):
        script = barescript_validate_script({
            'statements': [
                {'function': {
                    'name': 'fn',
                    'statements': [
                        {'return': {'expr': {'number': 5}}}
                    ]
                }}
            ]
        })
        globals_ = {}
        execute_script(script, {'globals': globals_})
        expr = barescript_validate_expression({'function': {'name': 'fn', 'args': []}})

        # Options with globals - the script function call succeeds
        self.assertEqual(evaluate_expression(expr, {'globals': globals_}), 5)

        # No options - the script function call fails internally and evaluates to null
        self.assertIsNone(evaluate_expression(expr, None, {'fn': globals_['fn']}))

        # Options without globals - same
        self.assertIsNone(evaluate_expression(expr, {}, {'fn': globals_['fn']}))


    def test_function_runtime_error(self):
        expr = barescript_validate_expression({
            'function': {
                'name': 'test'
            }
        })

        def test(unused_args, unused_options):
            raise BareScriptRuntimeError(None, None, 'Test error')

        options = {
            'globals': {
                'test': test
            }
        }
        with self.assertRaises(BareScriptRuntimeError) as cm_exc:
            evaluate_expression(expr, options)
        self.assertEqual(str(cm_exc.exception), 'Test error')


    def test_binary_logical_and(self):
        expr = barescript_validate_expression({
            'binary': {
                'op': '&&',
                'left': {'variable': 'leftValue'},
                'right': {'function': {'name': 'testValue', 'args': [{'function': {'name': 'testString'}}]}}
            }
        })

        test_values = []
        def test_value(args, unused_options):
            value, = args
            test_values.append(value)
            return value

        options = {
            'globals': {
                'testString': _test_string,
                'testValue': test_value
            }
        }
        self.assertEqual(evaluate_expression(expr, options), None)
        self.assertListEqual(test_values, [])
        options['globals']['leftValue'] = True
        self.assertEqual(evaluate_expression(expr, options), 'abc')
        self.assertListEqual(test_values, ['abc'])


    def test_binary_logical_or(self):
        expr = barescript_validate_expression({
            'binary': {
                'op': '||',
                'left': {'variable': 'leftValue'},
                'right': {'function': {'name': 'testValue', 'args': [{'function': {'name': 'testString'}}]}}
            }
        })

        test_values = []
        def test_value(args, unused_options):
            value, = args
            test_values.append(value)
            return value

        options = {
            'globals': {
                'leftValue': True,
                'testString': _test_string,
                'testValue': test_value
            }
        }
        self.assertEqual(evaluate_expression(expr, options), True)
        self.assertListEqual(test_values, [])
        options['globals']['leftValue'] = False
        self.assertEqual(evaluate_expression(expr, options), 'abc')
        self.assertListEqual(test_values, ['abc'])


    def test_binary_addition(self):
        options = {
            'globals': {
                'dt3': datetime.date(2024, 1, 6),
                'testDate': _test_date,
                'testNumber': _test_number,
                'testString': _test_string
            }
        }

        # number + number
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 12)

        # string + string
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'string': 'foo'},
            'right': {'function': {'name': 'testString'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 'fooabc')

        # string + <non-string>
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'string': 'foo'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 'foo2')

        # <non-string> + string
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'string': 'foo'}
        }})
        self.assertEqual(evaluate_expression(expr, options), '2foo')

        # datetime + number
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'function': {'name': 'testDate'}},
            'right': {'number': 86400000}
        }})
        self.assertEqual(evaluate_expression(expr, options), datetime.datetime(2024, 1, 7))

        # datetime (date) + number
        expr = barescript_validate_expression({'binary': {'op': '+', 'left': {'variable': 'dt3'}, 'right': {'number': 86400000}}})
        self.assertEqual(evaluate_expression(expr, options), datetime.datetime(2024, 1, 7))

        # number + datetime
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'number': -86400000},
            'right': {'function': {'name': 'testDate'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), datetime.datetime(2024, 1, 5))

        # number + datetime (date)
        expr = barescript_validate_expression({'binary': {'op': '+', 'left': {'number': -86400000}, 'right': {'variable': 'dt3'}}})
        self.assertEqual(evaluate_expression(expr, options), datetime.datetime(2024, 1, 5))

        # Invalid - bool + number
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - number + bool
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - datetime + bool
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'function': {'name': 'testDate'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - bool + datetime
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testDate'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '+',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_subtraction(self):
        options = {
            'globals': {
                'dt2': datetime.datetime(2024, 1, 7),
                'dt3': datetime.date(2024, 1, 6),
                'testDate': _test_date,
                'testNumber': _test_number
            }
        }

        # number - number
        expr = barescript_validate_expression({'binary': {
            'op': '-',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 8)

        # datetime - datetime
        expr = barescript_validate_expression({'binary': {
            'op': '-',
            'left': {'variable': 'dt2'},
            'right': {'function': {'name': 'testDate'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 86400000)

        # datetime (date) - datetime
        expr = barescript_validate_expression({'binary': {'op': '-', 'left': {'variable': 'dt2'}, 'right': {'variable': 'dt3'}}})
        self.assertEqual(evaluate_expression(expr, options), 86400000)

        # datetime - datetime (date)
        expr = barescript_validate_expression({'binary': {'op': '-', 'left': {'variable': 'dt3'}, 'right': {'variable': 'dt2'}}})
        self.assertEqual(evaluate_expression(expr, options), -86400000)

        # Invalid - bool - number
        expr = barescript_validate_expression({'binary': {
            'op': '-',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - number - bool
        expr = barescript_validate_expression({'binary': {
            'op': '-',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '-',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_multiplication(self):
        options = {'globals': {'testNumber': _test_number}}

        # number * number
        expr = barescript_validate_expression({'binary': {
            'op': '*',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 20)

        # Invalid - bool * number
        expr = barescript_validate_expression({'binary': {
            'op': '*',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - number * bool
        expr = barescript_validate_expression({'binary': {
            'op': '*',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '*',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_division(self):
        options = {'globals': {'testNumber': _test_number}}

        # number / number
        expr = barescript_validate_expression({'binary': {
            'op': '/',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 5)

        # Invalid - bool / number
        expr = barescript_validate_expression({'binary': {
            'op': '/',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - number / bool
        expr = barescript_validate_expression({'binary': {
            'op': '/',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '/',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_equality(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({'binary': {
            'op': '==',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), False)


    def test_binary_inequality(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({'binary': {
            'op': '!=',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), True)


    def test_binary_less_than_or_equal_to(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({'binary': {
            'op': '<=',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), False)


    def test_binary_less_than(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({'binary': {
            'op': '<',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), False)


    def test_binary_greater_than_or_equal_to(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({'binary': {
            'op': '>=',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), True)


    def test_binary_greater_than(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({'binary': {
            'op': '>',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), True)


    def test_binary_comparison_non_number(self):
        # String compare exercises the value_compare fallthrough for all comparison operators
        expr = barescript_validate_expression({'binary': {'op': '==', 'left': {'string': 'a'}, 'right': {'string': 'b'}}})
        self.assertEqual(evaluate_expression(expr), False)
        expr = barescript_validate_expression({'binary': {'op': '!=', 'left': {'string': 'a'}, 'right': {'string': 'b'}}})
        self.assertEqual(evaluate_expression(expr), True)
        expr = barescript_validate_expression({'binary': {'op': '<=', 'left': {'string': 'a'}, 'right': {'string': 'b'}}})
        self.assertEqual(evaluate_expression(expr), True)
        expr = barescript_validate_expression({'binary': {'op': '<', 'left': {'string': 'a'}, 'right': {'string': 'b'}}})
        self.assertEqual(evaluate_expression(expr), True)
        expr = barescript_validate_expression({'binary': {'op': '>=', 'left': {'string': 'a'}, 'right': {'string': 'b'}}})
        self.assertEqual(evaluate_expression(expr), False)
        expr = barescript_validate_expression({'binary': {'op': '>', 'left': {'string': 'a'}, 'right': {'string': 'b'}}})
        self.assertEqual(evaluate_expression(expr), False)


    def test_binary_comparison_array(self):
        # Arrays compare item by item, then by length
        for left, op, right, expected in [
            ([1, 2], '<', [1, 3], True),
            ([1, 3], '<', [1, 2], False),
            ([1, 2], '==', [1, 2.0], True),
            ([1.5], '>', [1], True),
            ([2], '<=', [2], True),
            ([3], '>=', [10], False),
            ([1, 2], '<', [1], False)
        ]:
            expr = barescript_validate_expression({'binary': {
                'op': op,
                'left': {'function': {'name': 'arrayNew', 'args': [{'number': value} for value in left]}},
                'right': {'function': {'name': 'arrayNew', 'args': [{'number': value} for value in right]}}
            }})
            self.assertEqual(evaluate_expression(expr), expected, (left, op, right))


    def test_binary_modulus(self):
        options = {'globals': {'testNumber': _test_number}}

        # number % number
        expr = barescript_validate_expression({'binary': {
            'op': '%',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 0)

        # The remainder has the dividend's sign
        for left, right, expected in [(7, 512, 7), (-7, 512, -7), (7, -512, 7), (-7, -512, -7), (-7.5, 2, -1.5), (-4, 2, 0)]:
            expr = barescript_validate_expression({'binary': {'op': '%', 'left': {'number': left}, 'right': {'number': right}}})
            result = evaluate_expression(expr, options)
            self.assertEqual(result, expected, f'{left} % {right}')
            self.assertIs(type(result), type(expected))

        # An int too large for a double
        expr = barescript_validate_expression({'binary': {'op': '%', 'left': {'number': 10 ** 400}, 'right': {'number': 3}}})
        self.assertIsNone(evaluate_expression(expr, options))

        # Invalid - bool % number
        expr = barescript_validate_expression({'binary': {
            'op': '%',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - number % bool
        expr = barescript_validate_expression({'binary': {
            'op': '%',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '%',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_exponentiation(self):
        options = {'globals': {'testNumber': _test_number}}

        # number ** number
        expr = barescript_validate_expression({'binary': {
            'op': '**',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 100)

        # Invalid - left bool
        expr = barescript_validate_expression({'binary': {
            'op': '**',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right bool
        expr = barescript_validate_expression({'binary': {
            'op': '**',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '**',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_non_finite_result(self):
        # Non-finite arithmetic results are invalid operation values
        for bin_op, left, right in [
            ('/', 1, 0),
            ('/', 0, 0),
            ('%', 5, 0),
            ('**', 10, 1000),
            ('**', 10.5, 1000.5),
            ('**', -8, 0.5),
            ('**', 0, -1),
            ('*', 1e308, 10),
            ('+', 1e308, 1e308),
            ('-', -1e308, 1e308)
        ]:
            expr = barescript_validate_expression({'binary': {'op': bin_op, 'left': {'number': left}, 'right': {'number': right}}})
            self.assertIsNone(evaluate_expression(expr), f'{left} {bin_op} {right}')

        # Datetime addition overflow
        options = {'globals': {'testDatetime': datetime.datetime(2024, 1, 1)}}
        expr = barescript_validate_expression({'binary': {'op': '+', 'left': {'variable': 'testDatetime'}, 'right': {'number': 1e308}}})
        self.assertIsNone(evaluate_expression(expr, options))
        expr = barescript_validate_expression({'binary': {'op': '+', 'left': {'number': 1e308}, 'right': {'variable': 'testDatetime'}}})
        self.assertIsNone(evaluate_expression(expr, options))


    def test_binary_bitwise_and(self):
        options = {'globals': {'testNumber': _test_number}}

        # number & number
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 2)

        # Left float
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'number': 10.},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 2)

        # Right float
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 6.}
        }})
        self.assertEqual(evaluate_expression(expr, options), 2)

        # Invalid - left non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'number': 10.5},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 2.5}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - left bool
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right bool
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '&',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_bitwise_or(self):
        options = {'globals': {'testNumber': _test_number}}

        # number | number
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 10)

        # Left float
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'number': 10.},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 10)

        # Right float
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 6.}
        }})
        self.assertEqual(evaluate_expression(expr, options), 6)

        # Invalid - left non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'number': 10.5},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 2.5}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - left bool
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right bool
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '|',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_bitwise_xor(self):
        options = {'globals': {'testNumber': _test_number}}

        # number ^ number
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 8)

        # Left float
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'number': 10.},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 8)

        # Right float
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 6.}
        }})
        self.assertEqual(evaluate_expression(expr, options), 4)

        # Invalid - left non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'number': 10.5},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 2.5}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - left bool
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right bool
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '^',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_left_shift(self):
        options = {'globals': {'testNumber': _test_number}}

        # number << number
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 40)

        # Left float
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'number': 10.},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 40)

        # Right float
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 2.}
        }})
        self.assertEqual(evaluate_expression(expr, options), 8)

        # Invalid - left non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'number': 10.5},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 2.5}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - left bool
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right bool
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '<<',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_binary_right_shift(self):
        options = {'globals': {'testNumber': _test_number}}

        # number >> number
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'number': 10},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 2)

        # Left float
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'number': 10.},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), 2)

        # Right float
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 1.}
        }})
        self.assertEqual(evaluate_expression(expr, options), 1)

        # Invalid - left non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'number': 10.5},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right non-integer
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'number': 2.5}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - left bool
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'variable': 'true'},
            'right': {'function': {'name': 'testNumber'}}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - right bool
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'true'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'binary': {
            'op': '>>',
            'left': {'function': {'name': 'testNumber'}},
            'right': {'variable': 'null'}
        }})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_unary_not(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({'unary': {'op': '!', 'expr': {'function': {'name': 'testNumber'}}}})
        self.assertEqual(evaluate_expression(expr, options), False)


    def test_unary_negate(self):
        options = {'globals': {'testNumber': _test_number, 'testString': _test_string}}

        # - number
        expr = barescript_validate_expression({'unary': {'op': '-', 'expr': {'function': {'name': 'testNumber'}}}})
        self.assertEqual(evaluate_expression(expr, options), -2)

        # Invalid
        expr = barescript_validate_expression({'unary': {'op': '-', 'expr': {'function': {'name': 'testString'}}}})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_unary_bitwise_not(self):
        options = {'globals': {'testNumber': _test_number, 'testString': _test_string}}

        # ~ number
        expr = barescript_validate_expression({'unary': {'op': '~', 'expr': {'function': {'name': 'testNumber'}}}})
        self.assertEqual(evaluate_expression(expr, options), -3)

        # Float
        expr = barescript_validate_expression({'unary': {'op': '~', 'expr': {'number': 2.}}})
        self.assertEqual(evaluate_expression(expr, options), -3)

        # Invalid - non-integer
        expr = barescript_validate_expression({'unary': {'op': '~', 'expr': {'number': 2.5}}})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid - bool
        expr = barescript_validate_expression({'unary': {'op': '~', 'expr': {'variable': 'true'}}})
        self.assertEqual(evaluate_expression(expr, options), None)

        # Invalid
        expr = barescript_validate_expression({'unary': {'op': '~', 'expr': {'variable': 'null'}}})
        self.assertEqual(evaluate_expression(expr, options), None)


    def test_group(self):
        options = {'globals': {'testNumber': _test_number}}
        expr = barescript_validate_expression({
            'group': {
                'binary': {
                    'op': '*',
                    'left': {'function': {'name': 'testNumber'}},
                    'right': {
                        'group': {
                            'binary': {
                                'op': '+',
                                'left': {'number': 3},
                                'right': {'number': 5}
                            }
                        }
                    }
                }
            }
        })
        self.assertEqual(evaluate_expression(expr, options), 16)


class TestIntrinsics(unittest.TestCase):

    @staticmethod
    def _run(expr, options=None):
        return execute_script(barescript_validate_script({'statements': [{'return': {'expr': expr}}]}), options)

    @staticmethod
    def _fn(name, *args):
        return {'function': {'name': name, 'args': list(args)}}

    @staticmethod
    def _num(value):
        return {'number': value}

    @staticmethod
    def _str(value):
        return {'string': value}

    @classmethod
    def _arr(cls, *values):
        return cls._fn('arrayNew', *(cls._num(value) for value in values))

    def test_intrinsic_array_get(self):
        run, fn, num, str_, arr = self._run, self._fn, self._num, self._str, self._arr
        # valid - float literal index (coerced) in bounds, and a positive int index (from mathFloor)
        self.assertEqual(run(fn('arrayGet', arr(7, 8, 9), num(1.0))), 8)
        self.assertEqual(run(fn('arrayGet', arr(7, 8, 9), fn('mathFloor', num(1.5)))), 8)
        # error paths - each returns null, observationally identical to value_args_validate
        self.assertIsNone(run(fn('arrayGet')))                                            # array missing
        self.assertIsNone(run(fn('arrayGet', num(5.0), num(0.0))))                        # array not a list
        self.assertIsNone(run(fn('arrayGet', arr(1))))                                    # index missing
        self.assertIsNone(run(fn('arrayGet', arr(1, 2, 3), num(1.5))))                    # float index not integer
        self.assertIsNone(run(fn('arrayGet', arr(1, 2, 3), num(-1.0))))                   # float index negative
        self.assertIsNone(run(fn('arrayGet', arr(1, 2, 3), fn('mathFloor', num(-1.5)))))  # int index negative
        self.assertIsNone(run(fn('arrayGet', arr(1, 2, 3), str_('x'))))                   # index not a number
        self.assertIsNone(run(fn('arrayGet', arr(1, 2, 3), num(0.0), num(9.0))))          # too many arguments
        self.assertIsNone(run(fn('arrayGet', arr(1, 2, 3), num(9.0))))                    # index out of bounds

    # Unsynchronized concurrent mutation of a shared array is a script-level data race with unspecified
    # results, but it must never crash the runtime (free-threaded build)
    def test_intrinsic_array_shared_threads(self):
        script = barescript_parse_script('''\
i = 0
while i < 200:
    arrayPush(vShared, [i], {'i': i})
    arraySet(vShared, 0, arrayGet(vShared, arrayLength(vShared) - 1))
    arrayPop(vShared)
    arrayPop(vShared)
    i = i + 1
endwhile
''')
        shared = [0]
        self.assertListEqual(_run_threads(lambda: execute_script(script, {'globals': {'vShared': shared}})), [None] * 8)

    def test_intrinsic_array_push(self):
        run, fn, num, arr = self._run, self._fn, self._num, self._arr
        # valid - returns the (mutated) array, with and without extra values
        self.assertEqual(run(fn('arrayPush', arr(1), num(2.0), num(3.0))), [1, 2, 3])
        self.assertEqual(run(fn('arrayPush', arr(5))), [5])
        # error paths
        self.assertIsNone(run(fn('arrayPush')))                       # array missing
        self.assertIsNone(run(fn('arrayPush', num(5.0), num(1.0))))   # array not a list

    def test_intrinsic_array_length(self):
        run, fn, num, arr = self._run, self._fn, self._num, self._arr
        self.assertEqual(run(fn('arrayLength', arr(1, 2, 3))), 3)
        # error paths - each returns 0, observationally identical to value_args_validate
        self.assertEqual(run(fn('arrayLength')), 0)                    # array missing
        self.assertEqual(run(fn('arrayLength', num(5.0))), 0)          # array not a list
        self.assertEqual(run(fn('arrayLength', arr(1), num(9.0))), 0)  # too many arguments

    def test_intrinsic_array_new(self):
        run, fn, num = self._run, self._fn, self._num
        self.assertEqual(run(fn('arrayNew', num(1.0), num(2.0))), [1, 2])
        self.assertEqual(run(fn('arrayNew')), [])
        # No arguments at all - the function expression "args" member is absent
        self.assertIsNone(run({'function': {'name': 'arrayNew'}}))

    def test_intrinsic_zero_args_next_instruction(self):
        # A call with zero arguments has no argument DATA words - the C runtime's intrinsic fast path must not read
        # the next instruction (here, a jump past a long "else") as argument registers. The read is out of bounds,
        # so a build with AddressSanitizer reports it; without one it crashes only when the memory isn't mapped.
        script = barescript_parse_script(
            'function zeroArgs(c):\n    if c:\n        x = []\n        y = {}\n    else:\n'
            + '        z = 0\n' + '        z = z + 1\n' * 300
            + '    endif\n    return [x, y]\nendfunction\n'
            + 'return [zeroArgs(true), zeroArgs(true), zeroArgs(true)]\n'
        )
        self.assertListEqual(execute_script(script), [[[], {}], [[], {}], [[], {}]])

    def test_intrinsic_object_get(self):
        run, fn, num, str_ = self._run, self._fn, self._num, self._str
        obj = fn('objectNew', str_('k'), str_('v'))
        # valid - present key, missing key (default null), explicit default, null value (not the default)
        self.assertEqual(run(fn('objectGet', obj, str_('k'))), 'v')
        self.assertIsNone(run(fn('objectGet', obj, str_('z'))))
        self.assertEqual(run(fn('objectGet', fn('objectNew'), str_('z'), str_('D'))), 'D')
        self.assertIsNone(run(fn('objectGet', fn('objectNew', str_('k'), {'variable': 'null'}), str_('k'), str_('D'))))
        # error paths
        self.assertIsNone(run(fn('objectGet')))                             # object missing
        self.assertIsNone(run(fn('objectGet', num(5.0), str_('k'))))        # object not a dict
        self.assertIsNone(run(fn('objectGet', fn('objectNew'))))            # key missing
        self.assertIsNone(run(fn('objectGet', fn('objectNew'), num(5.0))))  # key not a string
        # too many arguments - the error return value is the default-value argument
        self.assertEqual(run(fn('objectGet', obj, str_('k'), num(9.0), num(9.0))), 9)

    def test_intrinsic_object_has(self):
        run, fn, num, str_ = self._run, self._fn, self._num, self._str
        obj = fn('objectNew', str_('k'), str_('v'))
        # valid - present key, missing key, null value (key exists)
        self.assertTrue(run(fn('objectHas', obj, str_('k'))))
        self.assertFalse(run(fn('objectHas', obj, str_('z'))))
        self.assertTrue(run(fn('objectHas', fn('objectNew', str_('k'), {'variable': 'null'}), str_('k'))))
        # error paths - each returns false, observationally identical to value_args_validate
        self.assertFalse(run(fn('objectHas')))                          # object missing
        self.assertFalse(run(fn('objectHas', num(5.0), str_('k'))))     # object not a dict
        self.assertFalse(run(fn('objectHas', obj)))                     # key missing
        self.assertFalse(run(fn('objectHas', obj, num(5.0))))           # key not a string
        self.assertFalse(run(fn('objectHas', obj, str_('k'), num(9.0))))  # too many arguments

    def test_intrinsic_object_keys(self):
        run, fn, num, str_ = self._run, self._fn, self._num, self._str
        self.assertEqual(run(fn('objectKeys', fn('objectNew', str_('k'), str_('v')))), ['k'])
        # error paths
        self.assertIsNone(run(fn('objectKeys')))                             # object missing
        self.assertIsNone(run(fn('objectKeys', num(5.0))))                   # object not a dict
        self.assertIsNone(run(fn('objectKeys', fn('objectNew'), num(9.0))))  # too many arguments

    def test_intrinsic_array_set(self):
        run, fn, num, str_, arr = self._run, self._fn, self._num, self._str, self._arr
        # valid - returns the set value; float index, int index, and missing value (null)
        self.assertEqual(run(fn('arraySet', arr(1, 2), num(1.0), num(9.0))), 9)
        self.assertEqual(run(fn('arraySet', arr(1, 2, 3), fn('mathFloor', num(1.5)), num(9.0))), 9)
        self.assertIsNone(run(fn('arraySet', arr(1, 2), num(1.0))))                       # value missing -> set null
        # error paths
        self.assertIsNone(run(fn('arraySet')))                                            # array missing
        self.assertIsNone(run(fn('arraySet', num(5.0), num(0.0), num(9.0))))              # array not a list
        self.assertIsNone(run(fn('arraySet', arr(1))))                                    # index missing
        self.assertIsNone(run(fn('arraySet', arr(1, 2, 3), num(1.5), num(9.0))))          # float index not integer
        self.assertIsNone(run(fn('arraySet', arr(1, 2, 3), fn('mathFloor', num(-1.5)), num(9.0))))  # int index negative
        self.assertIsNone(run(fn('arraySet', arr(1, 2, 3), str_('x'), num(9.0))))         # index not a number
        self.assertIsNone(run(fn('arraySet', arr(1, 2), num(0.0), num(9.0), num(9.0))))   # too many arguments
        self.assertIsNone(run(fn('arraySet', arr(1), num(5.0), num(9.0))))                # index out of bounds

    def test_intrinsic_array_index_non_finite(self):
        # A non-finite index is an invalid index argument
        for value in (math.nan, math.inf, -math.inf):
            for name, args in (('arrayGet', []), ('arraySet', [{'number': 1}])):
                logs = []
                expr = self._fn(name, self._arr(1, 2), {'variable': 'index'}, *args)
                options = {'globals': {'index': value}, 'logFn': logs.append, 'debug': True}
                self.assertIsNone(self._run(expr, options))
                self.assertListEqual(logs, [f'BareScript: Function "{name}" failed with error: Invalid "index" argument value, null'])

    def test_intrinsic_math_sqrt(self):
        run, fn, num, str_ = self._run, self._fn, self._num, self._str
        # valid - a float and an int (from mathFloor)
        self.assertEqual(run(fn('mathSqrt', num(9.0))), 3)
        self.assertEqual(run(fn('mathSqrt', fn('mathFloor', num(9.5)))), 3)
        # error paths
        self.assertIsNone(run(fn('mathSqrt')))                      # x missing
        self.assertIsNone(run(fn('mathSqrt', str_('x'))))           # x not a number
        self.assertIsNone(run(fn('mathSqrt', num(-1.0))))           # x negative
        self.assertIsNone(run(fn('mathSqrt', num(9.0), num(9.0))))  # too many arguments

    def test_intrinsic_object_set(self):
        run, fn, num, str_ = self._run, self._fn, self._num, self._str
        # valid - returns the set value, with a value and with a missing value (null)
        self.assertEqual(run(fn('objectSet', fn('objectNew'), str_('k'), num(5.0))), 5)
        self.assertIsNone(run(fn('objectSet', fn('objectNew'), str_('k'))))               # value missing -> set null
        # error paths
        self.assertIsNone(run(fn('objectSet')))                                           # object missing
        self.assertIsNone(run(fn('objectSet', num(5.0), str_('k'), num(1.0))))            # object not a dict
        self.assertIsNone(run(fn('objectSet', fn('objectNew'))))                          # key missing
        self.assertIsNone(run(fn('objectSet', fn('objectNew'), num(5.0), num(1.0))))      # key not a string
        self.assertIsNone(run(fn('objectSet', fn('objectNew'), str_('k'), num(1.0), num(9.0))))  # too many arguments

    def test_intrinsic_string_length(self):
        run, fn, num, str_ = self._run, self._fn, self._num, self._str
        self.assertEqual(run(fn('stringLength', str_('abc'))), 3)
        # error paths - each returns 0, observationally identical to value_args_validate
        self.assertEqual(run(fn('stringLength')), 0)                      # string missing
        self.assertEqual(run(fn('stringLength', num(5.0))), 0)            # string not a string
        self.assertEqual(run(fn('stringLength', str_('a'), str_('b'))), 0)  # too many arguments

    def test_intrinsic_system_type(self):
        run, fn, str_, arr = self._run, self._fn, self._str, self._arr
        self.assertEqual(run(fn('systemType', str_('abc'))), 'string')
        self.assertEqual(run(fn('systemType', arr(1))), 'array')
        self.assertEqual(run(fn('systemType')), 'null')                            # value missing
        self.assertIsNone(run(fn('systemType', str_('a'), str_('b'))))          # too many arguments

    def test_intrinsic_debug_logging(self):
        # On bad arguments an intrinsic raises ValueArgsError, which the shared call-error handler
        # logs exactly as the normal call path would (value_args_validate is never entered).
        logs = []
        options = {'logFn': logs.append, 'debug': True}
        self.assertIsNone(self._run(self._fn('arrayGet', self._str('x'), self._num(0.0)), options))
        self.assertIsNone(self._run(self._fn('arrayGet', self._arr(1), self._num(0.0), self._num(9.0)), options))
        self.assertIsNone(self._run(self._fn('objectSet', self._fn('objectNew'), self._num(5.0), self._num(1.0)), options))
        self.assertListEqual(logs, [
            'BareScript: Function "arrayGet" failed with error: Invalid "array" argument value, "x"',
            'BareScript: Function "arrayGet" failed with error: Too many arguments (3)',
            'BareScript: Function "objectSet" failed with error: Invalid "key" argument value, 5'
        ])

    def test_intrinsic_aliased_name_falls_through(self):
        # Aliasing a library intrinsic to another name: func_value is in the intrinsic set but the
        # call name matches no inlined branch, so it falls through to the normal call path.
        script = barescript_validate_script({'statements': [
            {'expr': {'name': 'myGet', 'expr': {'variable': 'arrayGet'}}},
            {'return': {'expr': self._fn('myGet', self._arr(1, 2, 3), self._num(1.0))}}
        ]})
        self.assertEqual(execute_script(script), 2)

    def test_intrinsic_aliased_intrinsic_name(self):
        # Aliasing an intrinsic to another intrinsic's name calls the aliased function
        script = barescript_validate_script({'statements': [
            {'expr': {'expr': self._fn('systemGlobalSet', self._str('arrayGet'), {'variable': 'arrayLength'})}},
            {'return': {'expr': self._fn('arrayGet', self._arr(5, 6, 7))}}
        ]})
        self.assertEqual(execute_script(script), 3)

    def test_intrinsic_name_not_function(self):
        # A value that is not a function (hashable or not) is called and fails, whatever its name
        for value, type_name in (([1], 'list'), ({}, 'dict'), (5, 'int')):
            for func_name in ('arrayGet', 'value'):
                with self.subTest(type_name=type_name, func_name=func_name):
                    logs = []
                    script = barescript_validate_script({'statements': [{'return': {'expr': self._fn(func_name, self._arr(5))}}]})
                    options = {'globals': {func_name: value}, 'debug': True, 'logFn': logs.append}
                    self.assertIsNone(execute_script(script, options))
                    self.assertListEqual(logs, [
                        f'BareScript: Function "{func_name}" failed with error: \'{type_name}\' object is not callable'
                    ])

    def test_intrinsic_system_global_get(self):
        # systemGlobalGet returns the genuine library function (intrinsics are inlined fast paths,
        # not separate objects). Calling it indirectly hits the intrinsic set but matches no inlined
        # branch, so it falls through to the real function (with full argument validation).
        script = barescript_validate_script({'statements': [
            {'expr': {'name': 'getObj', 'expr': self._fn('systemGlobalGet', self._str('objectGet'))}},
            {'return': {'expr': self._fn('getObj', self._fn('objectNew', self._str('k'), self._str('v')), self._str('k'))}}
        ]})
        self.assertEqual(execute_script(script), 'v')

    def test_intrinsic_override(self):
        # A user/global override resolves to a different function object (not in the intrinsic set),
        # so the override runs instead of the inlined fast path; without it the intrinsic runs.
        def my_object_get(unused_args, unused_options):
            return 'override'
        expr = self._fn('objectGet', self._fn('objectNew', self._str('k'), self._str('v')), self._str('k'))
        self.assertEqual(self._run(expr, {'globals': {'objectGet': my_object_get}}), 'override')
        self.assertEqual(self._run(expr), 'v')

    def test_library_json(self):
        # Floats normalize as integers where integral, small floats and indents format separately, an integer past
        # the double range parses as null, and invalid JSON fails
        logs = []
        script = barescript_parse_script([
            "return [ \\",
            "    jsonStringify([1.0, 2.5, null, true, 'x', {'b': -0.0, 'a': [3.0]}]), \\",
            "    jsonStringify([1e-5, 1e21]), \\",
            "    jsonStringify({'a': 1}, 2), \\",
            "    jsonParse('[1, 2.5, {\"a\": null}]'), \\",
            "    jsonParse(stringRepeat('9', 309)), \\",
            "    jsonParse('[1,') \\",
            "]"
        ])
        self.assertListEqual(execute_script(script, {'logFn': logs.append, 'debug': True}), [
            '[1,2.5,null,true,"x",{"a":[3],"b":0}]',
            '[0.00001,1e+21]',
            '{\n  "a": 1\n}',
            [1, 2.5, {'a': None}],
            None,
            None
        ])
        self.assertListEqual(logs, [':1: BareScript: Function "jsonParse" failed with error: Expecting value: line 1 column 4 (char 3)'])

    def test_library_regex_replace(self):
        # JavaScript replacement syntax - group numbers, "$$", group names, a backslash, and a lone "$"
        logs = []
        script = barescript_parse_script([
            "return [ \\",
            "    regexReplace(regexNew('(a)(b)?'), 'zab abc', '[$1|$2]'), \\",
            "    regexReplace(regexNew('(a)(b)?'), 'zab abc', '$$1'), \\",
            "    regexReplace(regexNew('(?<x>a)'), 'zab', '$<x>$<x>'), \\",
            "    regexReplace(regexNew('b'), 'zab', '\\\\'), \\",
            "    regexReplace(regexNew('b'), 'zab', 'x$'), \\",
            "    regexReplace(regexNew('b'), 'zab', '$1') \\",
            "]"
        ])
        self.assertListEqual(execute_script(script, {'logFn': logs.append, 'debug': True}),
                             ['z[a|b] [a|b]c', 'za ac', 'zaab', 'za\\', 'zax$', None])
        self.assertListEqual(logs, [':1: BareScript: Function "regexReplace" failed with error: invalid group reference 1 at position 1'])

    def test_library_number_to_string_large(self):
        # Integral floats at and past 2^63, and the largest below it
        script = barescript_parse_script([
            'x = 9223372036854775808',
            'return [numberToString(x), numberToString(x, 16), numberToString(x * 2), numberToString(9223372036854774784)]'
        ])
        self.assertListEqual(execute_script(script),
                             ['9223372036854775808', '8000000000000000', '18446744073709551616', '9223372036854774784'])

    def test_library_string_encode_surrogate(self):
        # Unpaired surrogates are encoded as the replacement character - the C runtime's inlined stringEncode defers
        # these strings to the library function
        script = barescript_parse_script([
            "return [ \\",
            "    stringEncode('a' + stringFromCharCode(55296) + 'b'), stringEncode(stringFromCharCode(56320, 55296)), stringEncode('é') \\",
            "]"
        ])
        self.assertListEqual(execute_script(script), [[97, 239, 191, 189, 98], [239, 191, 189, 239, 191, 189], [195, 169]])


# Helper functions to get test values of specific types
def _test_date(unused_args, unused_options):
    return datetime.datetime(2024, 1, 6)


def _test_false(unused_args, unused_options):
    return False


def _test_number(unused_args, unused_options):
    return 2


def _test_string(unused_args, unused_options):
    return 'abc'
