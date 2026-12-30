# Licensed under the MIT License
# https://github.com/craigahobbs/bare-script-py/blob/main/LICENSE

# pylint: disable=missing-class-docstring, missing-function-docstring, missing-module-docstring

import collections
import concurrent.futures
import datetime
import math
import re
import threading
import unittest
import unittest.mock

from bare_script import BareScriptRuntimeError, barescript_parse_script, execute_script
from bare_script import runtime_compile
from bare_script.library import SCRIPT_FUNCTIONS
from bare_script.runtime_compile import COMPILE_SETTINGS, ScriptFunction, compile_configure


# Get a value's exact representation - the compiler must not change a number's type or sign
def _exact(value):
    if isinstance(value, list):
        return [_exact(item) for item in value]
    elif isinstance(value, dict):
        return {key: _exact(item) for key, item in value.items()}
    elif isinstance(value, re.Pattern):
        return f'regex {value.pattern}'
    return 'function' if callable(value) else repr(value)


class TestRuntimeCompile(unittest.TestCase):

    # Set the compiler's threshold for the rest of the test
    def set_threshold(self, threshold):
        patcher = unittest.mock.patch.dict(COMPILE_SETTINGS, {'threshold': threshold})
        patcher.start()
        self.addCleanup(patcher.stop)


    # Execute a script and get its observable outcome
    def outcome(self, threshold, script, options_extra, globals_fn):
        logs = []
        options = {'globals': globals_fn() if globals_fn is not None else {}, 'debug': True, 'logFn': logs.append, **(options_extra or {})}
        result = None
        error = None
        with unittest.mock.patch.dict(COMPILE_SETTINGS, {'threshold': threshold}):
            if isinstance(script, str):
                script = barescript_parse_script(script, 1, 'test.bare')
            try:
                result = execute_script(script, options)
            except Exception as exc: # pylint: disable=broad-exception-caught
                error = f'{type(exc).__name__}: {exc}'
        globals_ = {name: _exact(value) for name, value in options['globals'].items() if not name.startswith('__barescript')}
        return {
            'result': result,
            'exact': _exact(result),
            'error': error,
            'globals': globals_,
            # Python's recursion error message has a suffix that depends on which call exceeds the limit
            'logs': [re.sub(r'(maximum recursion depth exceeded) (?:while|in) .*', r'\1', log) for log in logs],
            'statementCount': options.get('statementCount')
        }


    # Execute a script with the interpreter and with the compiler and assert that the outcomes are identical. The compiler
    # executes compiling each function on its first call, and after its statements are interpreted once or twice, which
    # also enters the compiled code at a loop.
    def execute_both(self, script, options_extra=None, globals_fn=None, statement_count=True):
        expected = self.outcome(0, script, options_extra, globals_fn)
        for threshold in (1, 2, 3):
            actual = self.outcome(threshold, script, options_extra, globals_fn)
            if not statement_count:
                actual['statementCount'] = expected['statementCount']
            actual['result'] = expected['result']
            self.assertDictEqual(actual, expected, f'threshold {threshold}')
        return expected


    # Compile a script's functions and assert that every one compiles - returns the options
    def compile_all(self, script_text, globals_=None):
        self.set_threshold(1)
        options = {'globals': globals_ if globals_ is not None else {}}
        execute_script(barescript_parse_script(script_text, 1, 'test.bare'), options)
        for value in options['globals'].values():
            if isinstance(value, ScriptFunction):
                self.assertTrue(value.compile())
        return options


    def test_arithmetic(self):
        outcome = self.execute_both('''\
function test(a, b, s, d):
    results = []
    arrayPush(results, a + b, a - b, a * b, a / b, a % b, a ** b)
    arrayPush(results, a + 1, 1 + a, a - 1, 1 - a, 2 * a, a / 2, a % 2, a ** 2, -a, -(a + b))
    arrayPush(results, a * a + b * b, (a - b) * (a + b) / (a * b), a / (b - b), a % (b - b), a ** (b * 1000))
    arrayPush(results, 1e308 * 10 + a, 1e308 * 10 - 1e308 * 10, a / (1e308 * 10), a ** (a / 0), 2 * a * b + 1)
    arrayPush(results, mathSqrt(a * a + b * b), mathSqrt(a - b * 10), mathFloor(a / b), mathCeil(a / b + 0.5), mathAbs(b - a * 3))
    arrayPush(results, mathSqrt(a * a + b * b) > 2, a * 2 < b + 10, a + 1 == b - 1, a * b != 12, a - 1 >= b, 1 + a <= b * 2)
    arrayPush(results, s + a, a + s, s + s, s + null, null + s, s + true, s + [1, 2], s + {'a': 1}, s + d)
    arrayPush(results, null + 1, 1 + null, null - 1, null * 2, s * 2, s - 1, s / 2, -s, -null, true + 1)
    arrayPush(results, d + 1000, 1000 + d, d - d, d - 1, 1 - d, d + d, d + s)
    arrayPush(results, s * 2 + 1, (s + 1) * 2, s + 1 + 2, 1 + 2 + s, a + b + s, mathFloor(s) + 1, mathSqrt(s * 2))
    big = 1e308
    arrayPush(results, big + big, big - -big, -big - big, mathSqrt(a) + 1, mathSqrt(s) + 1, mathSqrt(b) * 2, 1 / mathSqrt(a + 1))
    arrayPush(results, d + 1e300, 1e300 + d, 1 < 2, 2 <= 1, 3 == 3, if(a, null, null), a - d, d - a)
    return results
endfunction

return [test(3, 4, 'abc', datetimeNew(2026, 1, 2)), test(1.5, -2, '', datetimeNew(2026, 1, 2)), test(0, 0, 'x', datetimeNew(1970, 1, 1))]
''')
        self.assertIsNone(outcome['error'])
        self.assertEqual(outcome['result'][0][0], 7)


    def test_comparison_and_logical(self):
        outcome = self.execute_both('''\
function test(a, b):
    results = []
    arrayPush(results, a < b, a <= b, a > b, a >= b, a == b, a != b)
    arrayPush(results, a == null, null == a, a != null, a == 1, 1 == a, a == 'a', 'a' != a, a == true, a == false)
    arrayPush(results, a < 1, 1 < a, a >= 'a', a && b, a || b, !a, !!b, a && b && 1, a || b || 1, (a < b) && (b < a))
    arrayPush(results, (a < b) || b, a && (a < b), if(a, 'yes', 'no'), if(a < b, 1), if(a), if(), if(a, b), if(!a, null, b))
    arrayPush(results, a & b, a | b, a ^ b, a << b, a >> b, ~a, a & 3, 3 | b, 1 << 4, 6 >> 1, 5.5 & 1, a ^ 1.5)
    if a && !b:
        arrayPush(results, 'a-not-b')
    elif a || b:
        arrayPush(results, 'a-or-b')
    else:
        arrayPush(results, 'neither')
    endif
    if objectHas({'a': 1}, 'a') && !objectHas({'a': 1}, 'b'):
        arrayPush(results, 'has')
    endif
    return results
endfunction

values = [null, true, false, 0, 1, 2, -1, 1.5, '', 'a', 'b', [], [1], [1, 2], {}, {'a': 1}, datetimeNew(2026, 1, 2), test]
results = []
for a in values:
    for b in values:
        arrayPush(results, test(a, b))
    endfor
endfor
return results
''', statement_count=False)
        self.assertIsNone(outcome['error'])


    def test_control_flow(self):
        outcome = self.execute_both('''\
function loops(n):
    results = []
    ix = 0
    while ix < n:
        ix = ix + 1
        if ix % 2:
            continue
        endif
        if ix > 7:
            break
        endif
        for value, ixValue in [10, 20, 30]:
            if value == 20:
                continue
            endif
            for inner in arrayNewSize(ix, 1):
                if inner > 1:
                    break
                endif
                arrayPush(results, ix * 100 + value + ixValue)
            endfor
        endfor
    endwhile
    for unused in []:
        arrayPush(results, 'never')
    endfor
    return results
endfunction

function early(n):
    if n < 0:
        return 'negative'
    endif
    while true:
        if n > 3:
            return n
        endif
        n = n + 1
    endwhile
endfunction

function noReturn(n):
    n = n + 1
endfunction

function jumps(n):
    count = 0
    jump start
    again:
    count = count + 10
    start:
    count = count + 1
    jumpif (count < n) again
    jumpif (count > 1000) never
    never:
    return count
endfunction

# A top-level loop
total = 0
ixTop = 0
while ixTop < 5:
    total = total + ixTop
    ixTop = ixTop + 1
endwhile

return [loops(10), loops(0), early(-1), early(0), early(10), noReturn(1), jumps(25), jumps(0), total]
''')
        self.assertIsNone(outcome['error'])


    def test_overlapping_loops(self):
        outcome = self.execute_both('''\
function test(n):
    count = 0
    first:
    count = count + 1
    second:
    count = count + 10
    jumpif (count < n) first
    count = count + 100
    jumpif (count < n * 10) second
    return count
endfunction

return [test(0), test(30), test(100)]
''')
        self.assertListEqual(outcome['result'], [111, 353, 1090])


    def test_configure(self):
        with unittest.mock.patch.dict(COMPILE_SETTINGS):
            compile_configure('off')
            self.assertDictEqual(COMPILE_SETTINGS, {'threshold': 0, 'ignoreCoverage': COMPILE_SETTINGS['ignoreCoverage']})
            compile_configure('all')
            self.assertDictEqual(COMPILE_SETTINGS, {'threshold': 1, 'ignoreCoverage': False})
            compile_configure('force')
            self.assertDictEqual(COMPILE_SETTINGS, {'threshold': 1, 'ignoreCoverage': True})

            # Forced compilation ignores statement coverage
            options = {'globals': {'__barescriptCoverage': {'enabled': True}}}
            script = barescript_parse_script('function test():\n    return 1\nendfunction\nreturn test()', 1, 'test.bare')
            self.assertEqual(execute_script(script, options), 1)
            self.assertNotIn('scripts', options['globals']['__barescriptCoverage'])
            compile_configure('5')
            self.assertEqual(COMPILE_SETTINGS['threshold'], 5)
            for mode in (None, '', 'ALL', '-1', '1.5', 'abc'):
                compile_configure(mode)
                self.assertEqual(COMPILE_SETTINGS['threshold'], 5)


    def test_irreducible_jumps(self):
        outcome = self.execute_both('''\
function test(n):
    count = 0
    jumpif (n > 0) inside
    loop:
    count = count + 1
    inside:
    count = count + 100
    jumpif (count < 500) loop
    return count
endfunction

return [test(0), test(1)]
''')
        self.assertListEqual(outcome['result'], [505, 504])


    def test_functions_and_variables(self):
        outcome = self.execute_both('''\
globalValue = 'global'
shadow = 'global-shadow'
constructor = 'ctor'

function args(a, b, c):
    return [a, b, c]
endfunction

function rest(a, b...):
    return [a, b]
endfunction

function restOnly(a...):
    return a
endfunction

function fib(n):
    return if(n < 2, n, fib(n - 1) + fib(n - 2))
endfunction

function variables(flag):
    before = [globalValue, shadow, unknown, toString, constructor, valueOf]
    if flag:
        shadow = 'local-shadow'
        flagOnly = 1
    endif
    return [before, shadow, flagOnly, globalValue, __proto__, hasOwnProperty]
endfunction

function callLocal(fn, flag):
    if flag:
        args = rest
    endif
    partial = systemPartial(fn, 7)
    return [fn(1, 2, 3), args(4, 5, 6), partial(8, 9)]
endfunction

function setGlobal():
    systemGlobalSet('globalValue', 'changed')
    return globalValue
endfunction

function globalFunctionChange():
    first = helper()
    systemGlobalSet('helper', helper2)
    return [first, helper()]
endfunction

function helper():
    return 'helper'
endfunction

function helper2():
    return 'helper2'
endfunction

results = [args(), args(1), args(1, 2, 3, 4), rest(), rest(1), rest(1, 2, 3), restOnly(), restOnly(1, 2), fib(15)]
arrayPush(results, variables(false), variables(true), callLocal(args, false), callLocal(rest, true), setGlobal())
arrayPush(results, globalFunctionChange(), arraySort([3, 1, 2], systemPartial(args, 1)), fib)
return results
''')
        self.assertIsNone(outcome['error'])


    def test_intrinsics(self):
        outcome = self.execute_both('''\
function test(value):
    results = []
    object = {'a': 1, 'constructor': 2, 'nil': null}
    array = [1, 2, 3]
    match = regexMatch(regexNew('(?<first>a)|(?<second>b)'), 'b')
    groups = objectGet(match, 'groups')
    arrayPush(results, objectGet(object, 'a'), objectGet(object, 'b'), objectGet(object, 'b', 5), objectGet(object, 'nil', 5))
    arrayPush(results, objectGet(object, 'constructor'), objectGet(object, 'toString'), objectGet(object, 'toString', 5))
    arrayPush(results, objectGet(groups, 'first'), objectGet(groups, 'first', 5), objectGet(groups, 'second'), objectHas(groups, 'first'))
    arrayPush(results, objectGet(object, value), objectGet(object, value, 5), objectGet(groups, value, 5), objectHas(groups, value))
    arrayPush(results, objectGet(value, 'a'), objectGet(value, value), objectGet(), objectGet(object), objectGet(object, 'a', 1, 2))
    arrayPush(results, objectHas(object, 'a'), objectHas(object, 'b'), objectHas(object, 'nil'), objectHas(object, 'toString'))
    arrayPush(results, objectHas(object, value), objectHas(value, 'a'), objectHas(value, value), objectHas(object))
    arrayPush(results, objectSet(object, 'b', 2), objectSet(object, value, 3), objectSet(value, 'a', 1), objectSet(object, 'c'))
    arrayPush(results, objectSet(object, '__proto__', 4), objectGet(object, '__proto__'), objectKeys(object), objectKeys(value))
    arrayPush(results, objectDelete(object, 'b'), objectDelete(object, value), objectDelete(value, 'a'), objectCopy(object))
    arrayPush(results, objectCopy(value), {'x': value, 'y': 1, 'x': 2}, {'__proto__': 1}, {value: 1}, objectNew('a'))
    arrayPush(results, arrayGet(array, 0), arrayGet(array, 2), arrayGet(array, 3), arrayGet(array, -1), arrayGet(array, 1.5))
    arrayPush(results, arrayGet(array, value), arrayGet(value, 0), arrayGet(array), arrayLength(array), arrayLength(value))
    arrayPush(results, arraySet(array, 0, 9), arraySet(array, 5, 9), arraySet(array, value, 9), arraySet(value, 0, 9))
    arrayPush(results, arrayPush(array, 4), arrayPush(array, 5, 6), arrayPush(value, 1), arrayPush(array), arrayPop(array))
    arrayPush(results, arrayPop([]), arrayPop(value), arrayCopy(array), arrayCopy(value), arrayExtend(array, [7, 8]))
    arrayPush(results, arrayExtend(array, value), arrayExtend(value, array), arrayJoin(array, ','), arrayJoin([1, null, 'a', [2]], '-'))
    arrayPush(results, arrayJoin(array, value), arrayJoin(value, ','), arraySlice(array), arraySlice(array, 1), arraySlice(array, 1, 3))
    arrayPush(results, arraySlice(array, 1, null), arraySlice(array, 99), arraySlice(array, 1, 99), arraySlice(value, 1), [], [value])
    arrayPush(results, stringLength('abc'), stringLength(value), stringSlice('abcdef', 2), stringSlice('abcdef', 2, 4))
    arrayPush(results, stringSlice('abcdef', 2, null), stringSlice('abcdef', 9), stringSlice('abcdef', 1, 9), stringSlice(value, 1))
    arrayPush(results, stringIndexOf('abcabc', 'c'), stringIndexOf('abcabc', 'c', 3), stringIndexOf('abcabc', 'c', 9))
    arrayPush(results, stringIndexOf('abcabc', value), stringIndexOf(value, 'c'))
    arrayPush(results, stringStartsWith('abc', 'ab'), stringStartsWith('abc', value))
    arrayPush(results, stringEndsWith('abc', 'bc'), stringEndsWith(value, 'bc'), stringTrim(' a '), stringTrim(value), stringLower('AbC'))
    arrayPush(results, stringLower(value), stringUpper('AbC'), stringUpper(value), stringSplit('a,b', ','), stringSplit('a,b', value))
    arrayPush(results, stringCharAt('abc', 1), stringCharAt('abc', 3), stringCharAt(value, 0), stringCharCodeAt('abc', 1))
    arrayPush(results, stringCharCodeAt('abc', -1), stringCharCodeAt('abc', value), stringNew(value), stringNew(1.5), stringNew(array))
    arrayPush(results, mathSqrt(16), mathSqrt(-1), mathSqrt(value), mathFloor(1.5), mathFloor(value), mathCeil(1.5), mathCeil(value))
    arrayPush(results, mathAbs(-1.5), mathAbs(value), mathMax(1, 2), mathMax(2, 1), mathMax(value, 1), mathMax(1, 2, 3), mathMin(1, 2))
    arrayPush(results, mathMin(2, 1), mathMin(1, value), mathMin(), numberParseInt('12'), numberParseInt(' 12 '), numberParseInt('1.5'))
    arrayPush(results, numberParseInt(value), numberParseInt('ff', 16), systemType(value), systemType(array), systemType())
    arrayPush(results, regexMatch(regexNew('b'), 'abc'), regexMatch(regexNew('z'), 'abc'))
    arrayPush(results, regexMatch(value, 'abc'), regexMatch(regexNew('b'), value))
    arrayPush(results, regexMatch(regexNew('b', 'g'), 'abcb'), regexMatchAll(regexNew('b'), 'abcb'), regexMatchAll(value, 'abcb'))
    arrayPush(results, regexMatchAll(regexNew('(?<__proto__>b)|(c)'), 'abcb'), regexMatchAll(regexNew(''), 'ab'))
    arrayPush(results, regexReplace(regexNew('b'), 'abcb', 'x'), regexReplace(value, 'abcb', 'x'))
    arrayPush(results, regexReplace(regexNew('b'), 'abcb', value))
    arrayPush(results, stringTrim(), stringTrim('a', 'b'), mathFloor(), mathFloor(1, 2), stringSlice('abc'), stringSlice('abc', 1, 2, 3))
    arrayPush(results, stringIndexOf('abc'), stringIndexOf('abc', 'b', 0, 1), arraySlice(), arraySlice(array, 1, 2, 3))
    arrayPush(results, arrayLength(), arraySet(array, 0), mathSqrt(), objectKeys(), stringLength(), arrayCopy(), arrayExtend(array))
    arrayPush(results, arrayJoin(array), arrayPop(), objectCopy(), objectDelete(object), regexMatch(regexNew('b')), stringSlice())
    arrayPush(results, regexMatchAll(regexNew('b')), regexReplace(regexNew('b'), 'b'), stringCharAt('abc'), stringCharCodeAt('abc'))
    arrayPush(results, stringNew(), stringNew(1, 2), systemType(1, 2), objectHas(object), objectSet(object, 'a'))
    return results
endfunction

results = []
for value in [null, 'a', 'toString', '__proto__', 1, 1.5, [1, 2], {'a': 2}, regexNew('b'), true]:
    arrayPush(results, test(value))
endfor
return results
''')
        self.assertIsNone(outcome['error'])
        self.assertNotEqual(len(outcome['logs']), 0)


    def test_intrinsic_overrides(self):
        outcome = self.execute_both('''\
function arrayLengthMock(array):
    return 'mock'
endfunction

function mockDuring(array):
    before = arrayLength(array)
    systemGlobalSet('arrayLength', arrayLengthMock)
    during = arrayLength(array)
    systemGlobalSet('arrayLength', arrayLengthOriginal)
    return [before, during, arrayLength(array)]
endfunction

function useLength(array):
    return arrayLength(array)
endfunction

arrayLengthOriginal = arrayLength
results = [mockDuring([1, 2]), useLength([1])]

# Override by assignment
arrayLength = arrayLengthMock
arrayPush(results, useLength([1]), mathSqrt(4))
arrayLength = arrayLengthOriginal
arrayPush(results, useLength([1]))

# Override by definition
function objectGet(object, key):
    return 'objectGet mock'
endfunction
arrayPush(results, objectGet({'a': 1}, 'a'), useLength([1, 2, 3]))
return results
''')
        self.assertListEqual(outcome['result'], [[2, 'mock', 2], 1, 'mock', 2, 1, 'objectGet mock', 3])

        # Host-provided overrides of the intrinsic functions
        outcome = self.execute_both('''\
function test(array):
    return [arrayLength(array), arrayGet(array, 0)]
endfunction

return test([1, 2])
''', None, lambda: {'arrayLength': lambda unused_args, unused_options: 'host'})
        self.assertListEqual(outcome['result'], ['host', 1])


    def test_errors(self):
        for script_text, error in (
                (
                    'function test():\n    return unknownFunction(1)\nendfunction\nreturn test()',
                    'test.bare:2: Undefined function "unknownFunction"'
                ),
                (
                    'function test():\n    value = null\n    return value(1)\nendfunction\nreturn test()',
                    'test.bare:3: Undefined function "value"'
                ),
                (
                    'function test():\n    jump unknownLabel\nendfunction\nreturn test()',
                    'test.bare:2: Unknown jump label "unknownLabel"'
                ),
                (
                    'function test(n):\n    jumpif (n) unknownLabel\n    return 1\nendfunction\nreturn test(1)',
                    'test.bare:2: Unknown jump label "unknownLabel"'
                )
        ):
            with self.subTest(script_text=script_text):
                self.assertEqual(self.execute_both(script_text)['error'], f'BareScriptRuntimeError: {error}')

        # Non-error function failures
        outcome = self.execute_both('''\
function test(value):
    number = 5
    return [number(1), value(2), value, arrayGet(value, 0)]
endfunction

return [test('abc'), test(5), jsonParse('bad')]
''')
        self.assertIsNone(outcome['error'])
        self.assertEqual(len(outcome['logs']), 7)
        outcome = self.execute_both('function test(n):\n    jumpif (n) unknownLabel\n    return 1\nendfunction\nreturn test(0)')
        self.assertEqual(outcome['result'], 1)

        # A runtime error within a library function's script function argument
        outcome = self.execute_both('''\
function compare(a, b):
    return unknownFunction(a, b)
endfunction

function test(array):
    return arraySort(array, compare)
endfunction

return test([2, 1])
''')
        self.assertEqual(outcome['error'], 'BareScriptRuntimeError: test.bare:2: Undefined function "unknownFunction"')


    def test_max_statements(self):
        script_text = '''\
function test(n):
    total = 0
    ix = 0
    while ix < n:
        if ix % 2:
            systemLog('odd ' + ix)
        endif
        total = total + ix
        ix = ix + 1
    endwhile
    return total
endfunction

count = 0
while count < 2:
    systemLog('total ' + test(3))
    count = count + 1
endwhile
return count
'''
        complete = self.execute_both(script_text)
        self.assertIsNone(complete['error'])
        self.assertEqual(complete['statementCount'], 52)

        # The statement limit is exact at every statement
        for max_statements in range(1, complete['statementCount'] + 2):
            outcome = self.execute_both(script_text, {'maxStatements': max_statements})
            if max_statements < complete['statementCount']:
                self.assertRegex(outcome['error'], r'^BareScriptRuntimeError: test\.bare:\d+: Exceeded maximum script statements \(\d+\)$')
                self.assertEqual(outcome['statementCount'], max_statements + 1)
            else:
                self.assertIsNone(outcome['error'])

        # No statement limit
        self.assertIsNone(self.execute_both(script_text, {'maxStatements': 0})['error'])
        self.assertIsNone(self.execute_both(script_text, {'maxStatements': -1})['error'])
        self.assertRegex(
            self.execute_both(script_text, {'maxStatements': 20.5})['error'],
            r'Exceeded maximum script statements \(20\.5\)$'
        )


    def test_coverage(self):
        outcome = self.execute_both('''\
function test(n):
    total = 0
    while n > 0:
        total = total + n
        n = n - 1
    endwhile
    return total
endfunction

function coverage():
    systemGlobalSet('__barescriptCoverage', {'enabled': true})
    result = test(3)
    covered = objectGet(objectGet(objectGet(systemGlobalGet('__barescriptCoverage'), 'scripts'), 'test.bare'), 'covered')
    systemGlobalSet('__barescriptCoverage', {'enabled': false})
    counts = []
    for lineno in objectKeys(covered):
        arrayPush(counts, lineno + '=' + objectGet(objectGet(covered, lineno), 'count'))
    endfor
    return [result, counts, test(4)]
endfunction

return [test(2), coverage(), test(5)]
''')
        self.assertListEqual(outcome['result'], [3, [6, ['2=1', '3=4', '4=3', '5=3', '6=4', '7=1'], 10], 15])


    def test_includes(self):
        script_text = '''\
include <url.bare>

function test(value):
    return urlEncodeComponent(value) + '|' + urlDecodeComponent('a%20b')
endfunction

function define():
    systemGlobalSet('defined', test('x y'))
endfunction

define()
results = []
ix = 0
while ix < 3:
    arrayPush(results, test('a b&' + ix))
    ix = ix + 1
endwhile
return results
'''
        outcome = self.execute_both(script_text)
        self.assertListEqual(outcome['result'], ['a%20b%260|a b', 'a%20b%261|a b', 'a%20b%262|a b'])

        # A script model that is executed again uses its compiled code
        self.set_threshold(1)
        script = barescript_parse_script(script_text, 1, 'test.bare')
        result = execute_script(script, {'globals': {}})
        self.assertListEqual(execute_script(script, {'globals': {}}), result)

        # A script function is callable by the host application
        options = {'globals': {}}
        execute_script(script, options)
        self.assertEqual(options['globals']['test'](['a b'], options), 'a%20b|a b')
        self.assertEqual(options['globals']['test']([], options), '|a b')
        self.assertEqual(options['globals']['test'](['c d'], {'globals': options['globals']}), 'c%20d|a b')


    def test_library_function_redefinition(self):
        outcome = self.execute_both('''\
function test(value):
    return stringRepeat(value, 2) + helper(value)
endfunction

function helper(value):
    return '-' + value
endfunction

function stringRepeatMock(value, count):
    return 'mock'
endfunction

results = [test('a')]
systemGlobalSet('stringRepeat', stringRepeatMock)
systemGlobalSet('helper', stringUpper)
arrayPush(results, test('b'))
return results
''')
        self.assertListEqual(outcome['result'], ['aa-a', 'mockB'])


    def test_function_arguments(self):
        outcome = self.execute_both('''\
function compare(a, b):
    return b - a
endfunction

function test(array):
    return arraySort(arrayCopy(array), compare)
endfunction

return [test([1, 3, 2]), test([]), test([5, 4])]
''')
        self.assertListEqual(outcome['result'], [[3, 2, 1], [], [5, 4]])


    def test_undefined_values(self):
        outcome = self.execute_both('''\
suffix = 'GLOBAL'
part = 'GLOBAL'

function parse(text):
    groups = objectGet(regexMatch(regexNew('^(a)(b)?$'), text), 'groups')
    suffix = objectGet(groups, '2')
    part = arrayGet(regexSplit(regexNew('(x)?,'), text + ',b'), 1)
    return 'suffix=' + suffix + ' part=' + part + ' ' + objectGet(groups, '2', 'default') + ' ' + objectHas(groups, '2')
endfunction

return [parse('a'), parse('a'), parse('a')]
''')
        self.assertListEqual(outcome['result'], ['suffix=null part=null null true'] * 3)


    def test_host_function_calls(self):
        for threshold in (0, 1):
            with self.subTest(threshold=threshold), unittest.mock.patch.dict(COMPILE_SETTINGS, {'threshold': threshold}):
                script = barescript_parse_script('''\
function spin(n):
    ix = 0
    while ix < n:
        ix = ix + 1
    endwhile
    return ix
endfunction

function count(array):
    return arrayLength(array)
endfunction

return [spin(10), count([1, 2])]
''', 1, 'test.bare')
                options = {'globals': {}, 'maxStatements': 1000000}
                self.assertListEqual(execute_script(script, options), [10, 2])

                # The maximum statements are read on every call
                options['maxStatements'] = 50
                options['statementCount'] = 0
                with self.assertRaises(BareScriptRuntimeError) as cm_exc:
                    options['globals']['spin']([1000], options)
                self.assertEqual(str(cm_exc.exception), 'test.bare:5: Exceeded maximum script statements (50)')
                options['maxStatements'] = 0
                options['statementCount'] = 0
                self.assertEqual(options['globals']['spin']([1000], options), 1000)

                # The intrinsic functions are validated for every call
                options['globals']['arrayLength'] = lambda unused_args, unused_options: 'HOST'
                self.assertEqual(options['globals']['count']([[1, 2, 3]], {'globals': options['globals']}), 'HOST')


    def test_computed_object_keys(self):
        outcome = self.execute_both('''\
function makeRow(name, value):
    return {'col-' + name: value, if(value > 1, 'big', 'small'): name, 'fixed': 1}
endfunction

function counts(words):
    result = {}
    for word in words:
        objectSet(result, '' + word, objectGet(result, '' + word, 0) + 1)
    endfor
    return [result, objectHas(result, '' + 'a'), objectHas({}, '' + 'constructor'), objectGet({}, '' + 'toString')]
endfunction

function proto(key):
    object = {}
    objectSet(object, '' + key, {'inherited': 1})
    return [systemType(object), objectGet(object, 'inherited'), objectKeys(object)]
endfunction

results = [makeRow('a', 1), makeRow('b', 2), makeRow('c', 3)]
ix = 0
while ix < 3:
    arrayPush(results, {'k' + ix: ix})
    ix = ix + 1
endwhile
arrayPush(results, counts(['a', 'toString', 'a', 'toString']), counts(['constructor', '__proto__']), proto('__proto__'), proto('x'))
return results
''')
        self.assertListEqual(outcome['result'][:6], [
            {'col-a': 1, 'fixed': 1, 'small': 'a'}, {'big': 'b', 'col-b': 2, 'fixed': 1}, {'big': 'c', 'col-c': 3, 'fixed': 1},
            {'k0': 0}, {'k1': 1}, {'k2': 2}
        ])


    def test_number_literal_arguments(self):
        script_text = '''\
function test():
    return [arrayLength(5), objectGet(1, 'a'), stringSlice(5, 1), stringLength(1.5), arrayGet([1, 2], 1), objectKeys(0)]
endfunction

return [test(), test()]
'''
        self.assertListEqual(self.execute_both(script_text)['result'], [[0, None, None, 0, 2, None]] * 2)
        self.assertEqual(self.compile_all(script_text)['globals']['test'].direct.__name__, 'bs_test')


    def test_fused_evaluation_order(self):
        outcome = self.execute_both('''\
trace = []

function mathFloorTrace(value):
    arrayPush(trace, 'floor ' + value)
    return value
endfunction

function other(value):
    arrayPush(trace, 'other ' + value)
    globalValue = value
    systemGlobalSet('globalValue', globalValue + 1)
    return value
endfunction

function test(a, b):
    return [mathFloor(a) * 2 + other(b), mathFloor(a) * 2 + globalValue, mathSqrt(a * a) + other(b) > 2, mathFloor(a / 2) * 2 + b]
endfunction

globalValue = 100
results = [test(1.5, 2), test('x', arrayLength(2)), test(3, 4)]
mathFloorOriginal = mathFloor
systemGlobalSet('mathFloor', mathFloorTrace)
arrayPush(results, test(1.5, 2), test(5, 6))
systemGlobalSet('mathFloor', mathFloorOriginal)
arrayPush(results, test(7.5, 8), trace)
return results
''')
        self.assertIsNone(outcome['error'])
        self.assertListEqual(outcome['result'][6], [
            'other 2', 'other 2', 'other 0', 'other 0', 'other 4', 'other 4',
            'floor 1.5', 'other 2', 'floor 1.5', 'other 2', 'floor 0.75', 'floor 5', 'other 6', 'floor 5', 'other 6', 'floor 2.5',
            'other 8', 'other 8'
        ])


    def test_intrinsic_alias(self):
        outcome = self.execute_both('''\
function test(array):
    return [arrayGet(array, 0), arrayLength(array)]
endfunction

results = [test([5, 6])]
arrayGetOriginal = arrayGet
systemGlobalSet('arrayGet', arrayLength)
arrayPush(results, test([5, 6]), arrayGet([5, 6, 7]))
systemGlobalSet('arrayGet', arrayGetOriginal)
arrayPush(results, test([5, 6]))
return results
''')
        self.assertListEqual(outcome['result'], [[5, 2], [0, 2], 3, [5, 2]])
        self.assertListEqual(outcome['logs'], ['test.bare:2: BareScript: Function "arrayGet" failed with error: Too many arguments (2)'])


    def test_off_option(self):
        script_text = '''\
function test(n):
    ix = 0
    while ix < n:
        ix = ix + arrayLength([1])
    endwhile
    return ix
endfunction

ix = 0
while ix < 2:
    ix = ix + 1
endwhile
return test(ix)
'''
        self.set_threshold(1)

        # Script functions are not compiled
        script = barescript_parse_script(script_text)
        options = {'globals': {}, 'compile': False}
        self.assertEqual(execute_script(script, options), 2)
        self.assertEqual(options['globals']['test']([5], options), 5)
        self.assertIsNone(options['globals']['test'].direct)

        # Script functions are compiled by default
        for options_compile in ({'compile': True}, {'compile': None}, {}):
            options = {'globals': {}, **options_compile}
            self.assertEqual(execute_script(barescript_parse_script(script_text), options), 2)
            self.assertIsNotNone(options['globals']['test'].direct)

        # Script functions that are already compiled are interpreted - only the interpreter sees the model change
        self.assertEqual(execute_script(script, {'globals': {}}), 2)
        script['statements'][0]['function']['statements'][-1]['return']['expr'] = {'string': 'interpreted'}
        self.assertEqual(execute_script(script, {'globals': {}}), 2)
        self.assertEqual(execute_script(script, {'globals': {}, 'compile': False}), 'interpreted')

        # Compiled code calls a function compiled with the option off by another execution
        options['compile'] = False
        self.assertEqual(options['globals']['test']([3], options), 3)


    def test_function_errors(self):
        # A function error (any error but a runtime error) is handled where the function is called
        script_text = '''\
function inner(value):
    ix = 0
    while ix < 3:
        ix = ix + 1
        value = value << (1 - ix)
    endwhile
    return value
endfunction

function outer(n):
    value = if(n == 3, inner(n), 'skip')
    return 'outer: ' + value
endfunction

function compare(a, b):
    return inner(1) + a - b
endfunction

return [outer(1), outer(2), outer(3), outer(3), arraySort([2, 1], compare)]
'''
        outcome = self.execute_both(script_text, statement_count=False)
        self.assertListEqual(outcome['result'], ['outer: skip', 'outer: skip', 'outer: null', 'outer: null', None])
        self.assertListEqual(outcome['logs'], [
            'test.bare:11: BareScript: Function "inner" failed with error: negative shift count',
            'test.bare:11: BareScript: Function "inner" failed with error: negative shift count',
            'test.bare:16: BareScript: Function "inner" failed with error: negative shift count',
            'test.bare:19: BareScript: Function "arraySort" failed with error: '
            "'<' not supported between instances of 'NoneType' and 'int'"
        ])

        # A function error within a script function called by the host application is raised
        options = self.compile_all(script_text)
        for _ in range(2):
            with self.assertRaises(ValueError):
                options['globals']['inner']([1], options)

        # An error within an intrinsic function's fast path is the function call's error
        outcome = self.execute_both('''\
function test(cyclic):
    return [stringNew(cyclic), arrayJoin([cyclic], ','), 'after']
endfunction

cyclic = {}
objectSet(cyclic, 'self', cyclic)
results = [test(cyclic), test(cyclic)]
cyclic = null
return results
''')
        self.assertListEqual(outcome['result'], [[None, None, 'after']] * 2)
        self.assertEqual(len(outcome['logs']), 4)


    def test_host_values(self):
        class HostDict(dict):
            pass

        class HostList(list):
            pass

        class HostString(str):
            pass

        def globals_fn():
            return {
                'values': [
                    7, -3, 0, 2 ** 70, 2.5, -2.0, math.nan, math.inf, -math.inf, -0.0, True, None, 'abc', HostString('abc'), HostDict(a=1),
                    HostDict(), HostList([1, 2.0, 3]), {'a': 1}, [4, 5, 6], (1, 2), re.compile('b'), datetime.datetime(2026, 1, 2),
                    datetime.date(2026, 1, 2), collections.OrderedDict(b=2)
                ],
                'hostInt': 3,
                'sum': lambda args, unused_options: sum(args),
                'count': lambda unused_args, options: options['statementCount']
            }

        outcome = self.execute_both('''\
function test(a, b):
    results = [a + b, a - b, a * b, a / b, a % b, a < b, a <= b, a > b, a >= b, a == b, a != b, a && b, a || b, !a, -a]
    arrayPush(results, a + 1, a * 2 + b, (a + b) / 2, a % 2 == 1, a * b < 10, a - 1 == b, a == 1, a == 0, a != 1, a == 'abc', a == null)
    arrayPush(results, arrayGet(values, a), arrayGet(a, 1), arrayGet(a, hostInt), arrayLength(a), objectGet(a, 'a'), objectHas(a, b))
    arrayPush(results, stringLength(a), stringSlice(a, 1), stringCharAt('abcdef', a), mathMax(a, b), mathMin(a, b), mathAbs(a))
    arrayPush(results, mathFloor(a), mathCeil(a), mathSqrt(a), stringNew(a), systemType(a), numberParseInt(a), if(a, 1, 2), a + 'x')
    arrayPush(results, arraySlice(values, 1, a), regexMatch(a, 'abc'), regexReplace(a, 'abc', 'x'), stringSplit('abc'), objectKeys(a))
    return results
endfunction

ints = []
for ix in [1, 2, 3]:
    arrayPush(ints, (hostInt & ix) | (hostInt ^ ix), ~hostInt, 7 & hostInt, sum(hostInt, 1), count(), hostInt ** ix, (0 - 8) ** 0.5)
endfor
results = []
for a in values:
    for b in values:
        arrayPush(results, test(a, b))
    endfor
endfor
return [ints, results]
''', None, globals_fn, statement_count=False)
        self.assertIsNone(outcome['error'])
        self.assertListEqual(outcome['result'][0][:4], [3, -4, 3, 4])


    def test_statements(self):
        outcome = self.execute_both('''\
function empty():
endfunction

function emptyBlocks(a):
    if a:
    endif
    if a:
    else:
        a = 5
    endif
    while false:
    endwhile
    return a
endfunction

function counters(n):
    down = -(1)
    up = 0
    other = 0
    while up < n:
        up = up + 1
        down = down - 1
        other = other + 1.5
    endwhile
    return [up, down, other, up + 1, down - 1, up == n, up == 'a', arrayGet([1, 2, 3, 4], up), arrayGet([1, 2, 3, 4], down), up / 2]
endfunction

function nestedJumps(n):
    count = 0
    outer:
    count = count + 1
    middle:
    count = count + 1
    inner:
    count = count + 1
    jumpif (count > n) done
    jumpif (count % 7 == 6) done
    jumpif (count % 5 == 1) outer
    jumpif (count % 4 == 1) outer
    jumpif (count % 3 == 1) middle
    jumpif (count % 2 == 1) inner
    jump outer
    done:
    return count
endfunction

function rest(a, b...):
    return [a, b]
endfunction

function literals():
    return ['a' * 2 + 1, 1 == 'a', 1 != 'a', null == 1, -(5), 2 == 2, ('a' + 1) * 2, 5 % 0 + 1, 5 / 0, 'a' < 'b', 1 < 'a', -'a', 'a' == 'a']
endfunction

class = 5
def = class + 1
results = [empty(), emptyBlocks(1), emptyBlocks(0), counters(0), counters(3), literals(), class, def]
for n in [1, 5, 10, 50]:
    arrayPush(results, nestedJumps(n), rest(), rest(n), rest(n, 1, 2))
endfor
return results
''')
        self.assertIsNone(outcome['error'])
        self.assertListEqual(outcome['result'][:3], [None, 1, 5])


    def test_loop_entry(self):
        # A local variable that is a counter variable in the statements after the loop's entry is something else before it
        script_text = '''\
function test(first, start, n):
    value = first
    index = start
    ix = 0
    while ix < n:
        ix = ix + 1
        index = index + 1
        if ix == n:
            unassigned = ix
        endif
    endwhile
    while ix < n * 2:
        ix = ix + 1
        last = value
        value = 1
    endwhile
    return [first, last, value, index, ix, unassigned]
endfunction

total = 0
ixTop = 0
while ixTop < 100:
    ixTop = ixTop + 1
    total = total + ixTop
endwhile
return [test('text', 0, 20), test(0.5, -5, 20), test(1e300, 0.5, 20), test(-1, 1e300, 20), total]
'''
        outcome = self.execute_both(script_text)
        self.assertListEqual(outcome['result'][0], ['text', 1, 1, 20, 40, 20])
        self.assertEqual(outcome['result'][4], 5050)

        # The first call's loop is entered
        with unittest.mock.patch.object(runtime_compile, '_execute_compiled', wraps=runtime_compile._execute_compiled) as execute_mock: # pylint: disable=protected-access
            self.assertEqual(self.outcome(10, script_text, None, None)['result'][4], 5050)
        self.assertGreater(execute_mock.call_count, 0)

        # A loop within a loop is not entered - the function is still compiled
        script_text = '''\
function test(n):
    count = 0
    for unused in arrayNewSize(2, 0):
        ix = 0
        while ix < n:
            ix = ix + 1
            count = count + 1
        endwhile
    endfor
    return count
endfunction

return [test(50), test(50)]
'''
        self.assertListEqual(self.execute_both(script_text)['result'], [100, 100])
        self.set_threshold(5)
        options = {'globals': {}}
        execute_script(barescript_parse_script(script_text), options)
        self.assertIsNotNone(options['globals']['test'].direct)


    def test_deep_nesting(self):
        # Python limits the count of nested blocks - the function is interpreted
        depth = 25
        lines = ['function test(n):', 'count = 0']
        for ix in range(depth):
            lines.extend([f'ix{ix} = 0', f'while ix{ix} < n:', f'ix{ix} = ix{ix} + 1'])
        lines.append('count = count + 1')
        lines.extend(['endwhile'] * depth)
        lines.extend(['return count', 'endfunction', 'return [test(1), test(1), test(0)]'])
        self.assertListEqual(self.execute_both('\n'.join(lines))['result'], [1, 1, 0])


    def test_hand_built_models(self):
        outcome = self.execute_both({
            'statements': [
                {'function': {
                    'name': 'test',
                    'args': ['a', 'a'],
                    'statements': [
                        {'expr': {'name': 'b', 'expr': {'number': -0.0}}},
                        {'expr': {'expr': {'function': {'name': 'noArgs'}}}},
                        {'expr': {'expr': {'function': {'name': 'if'}}}},
                        {'expr': {'expr': {'function': {'name': 'arrayLength'}}}},
                        {'expr': {'expr': {'function': {'name': 'mathSqrt'}}}},
                        {'unknownStatement': {}},
                        {'function': {'name': 'nested', 'statements': [{'return': {'expr': {'string': 'nested'}}}]}},
                        {'include': {'includes': []}},
                        {'expr': {'name': 'a b', 'expr': {'number': 3}}},
                        {'return': {'expr': {'function': {'name': 'arrayNew', 'args': [
                            {'variable': 'a'},
                            {'binary': {'op': '/', 'left': {'number': 1}, 'right': {'variable': 'b'}}},
                            {'unary': {'op': '~', 'expr': {'number': 5}}},
                            {'unary': {'op': '-', 'expr': {'number': 5}}},
                            {'unary': {'op': '-', 'expr': {'string': 'abc'}}},
                            {'unary': {'op': '~', 'expr': {'number': 1.5}}},
                            {'binary': {'op': '>>', 'left': {'number': -16}, 'right': {'number': 2}}},
                            {'function': {'name': 'nested', 'args': []}},
                            {'number': 'not-a-number'},
                            {'number': math.inf},
                            {'string': 7},
                            {'variable': 'a b'},
                            {'variable': 'c d'},
                            {'variable': 'ƒg'}
                        ]}}}}
                    ]
                }},
                {'function': {'name': 'noArgs', 'statements': [{'return': {'expr': {'number': 1}}}]}},
                {'expr': {'name': 'c d', 'expr': {'number': 4}}},
                {'return': {'expr': {'function': {'name': 'test', 'args': [{'number': 1}, {'number': 2}]}}}}
            ]
        })
        self.assertListEqual(outcome['result'], [2, None, -6, -5, None, None, -4, 'nested', 'not-a-number', math.inf, 7, 3, 4, None])

        # The compiler raises an error for an invalid model that the interpreter tolerates
        outcome = self.execute_both({
            'statements': [
                {'function': {
                    'name': 'test',
                    'statements': [
                        {'expr': {'name': 'value', 'expr': {'function': {'name': 'host', 'args': []}}}},
                        {'jump': {'label': 'done', 'expr': {'variable': 'value'}}},
                        {'expr': {'expr': {'invalid': None}}},
                        {'label': {'name': 'done'}},
                        {'return': {'expr': {'variable': 'value'}}}
                    ]
                }},
                {'return': {'expr': {'function': {'name': 'test', 'args': []}}}}
            ]
        }, None, lambda: {'host': lambda unused_args, unused_options: 'host'})
        self.assertEqual(outcome['result'], 'host')


    def test_globals(self):
        # Global variables with the names of Python built-ins are not Python's
        outcome = self.execute_both('''\
function test():
    return [print, len, __builtins__, __name__, open, self, None, __import__, list]
endfunction

list = 5
return [test(), print, len, __builtins__, list]
''')
        self.assertListEqual(outcome['result'], [[None, None, None, None, None, None, None, None, 5], None, None, None, 5])

        # Globals that cannot be a Python function's globals are interpreted
        for globals_fn in (lambda: collections.OrderedDict(value=1), lambda: {'value': 1, '__builtins__': 2}):
            outcome = self.execute_both('''\
function test(n):
    ix = 0
    while ix < n:
        ix = ix + value
    endwhile
    return [ix, __builtins__]
endfunction

ix = 0
while ix < 5:
    ix = ix + 1
endwhile
return [test(5), test(5)]
''', None, globals_fn)
            self.assertEqual(outcome['result'][0][0], 5)

        # Compiled code called with other globals
        options = self.compile_all('''\
function inner(a, b...):
    return [value, a, b]
endfunction

function outer(a):
    return inner(a, 1, 2)
endfunction

value = 'first'
return outer(0)
''')
        globals2 = {**SCRIPT_FUNCTIONS, 'value': 'second', 'inner': options['globals']['inner']}
        self.assertListEqual(options['globals']['outer']([3], {'globals': options['globals']}), ['first', 3, [1, 2]])
        self.assertListEqual(options['globals']['outer']([3], {'globals': globals2}), ['second', 3, [1, 2]])
        options2 = {'globals': {'inner': options['globals']['inner'], 'value': 'third'}}
        script = barescript_parse_script('function test():\n    return inner(4, 5)\nendfunction\nreturn [test(), test()]')
        self.assertListEqual(execute_script(script, options2), [['third', 4, [5]]] * 2)


    def test_statement_count(self):
        # The statement counter passes the first statement limit step
        script_text = '''\
function test(n):
    ix = 0
    while ix < n:
        ix = ix + 1
    endwhile
    return ix
endfunction

return [test(10), test(20)]
'''
        with unittest.mock.patch.object(runtime_compile, '_LIMIT_STEP', 7):
            outcome = self.execute_both(script_text)
            self.assertIsNone(outcome['error'])
            for max_statements in range(1, outcome['statementCount'] + 1, 3):
                self.execute_both(script_text, {'maxStatements': max_statements})


        # A host function changes the statement count
        script_text = '''\
function test(n):
    ix = 0
    while ix < n:
        ix = ix + 1
        setCount()
    endwhile
    return ix
endfunction

return [test(3), test(4)]
'''
        for count in (0.5, True, 40, 2 ** 70):
            def set_count(unused_args, options, count=count):
                options['statementCount'] = count

            for max_statements in (0, 5, 42, 1000000):
                with self.subTest(count=count, max_statements=max_statements):
                    self.execute_both(script_text, {'maxStatements': max_statements}, lambda set_count=set_count: {'setCount': set_count})

        # A host function removes the statement count
        outcome = self.execute_both(
            'removeCount()\nreturn 1', None, lambda: {'removeCount': lambda unused_args, options: options.pop('statementCount')}
        )
        self.assertEqual(outcome['error'], "KeyError: 'statementCount'")


    def test_script_states(self):
        self.set_threshold(1)
        states = runtime_compile._SCRIPT_STATES # pylint: disable=protected-access
        script_text = 'function test(a):\n    return a + 1\nendfunction\nreturn test(1)'

        # The least recently created states are removed - their scripts still execute
        with unittest.mock.patch.object(runtime_compile, '_SCRIPT_STATES', {}), \
             unittest.mock.patch.object(runtime_compile, '_SCRIPT_STATES_MAX', 3):
            scripts = [barescript_parse_script(script_text) for _ in range(6)]
            all_options = [{'globals': {}} for _ in scripts]
            for script, options in zip(scripts, all_options):
                self.assertEqual(execute_script(script, options), 2)
            self.assertEqual(len(runtime_compile._SCRIPT_STATES), 3) # pylint: disable=protected-access
            self.assertEqual(all_options[0]['globals']['test']([5], all_options[0]), 6)
            self.assertEqual(execute_script(scripts[0], all_options[0]), 2)
        self.assertIs(runtime_compile._SCRIPT_STATES, states) # pylint: disable=protected-access

        # Another thread creates a script's states first
        script = barescript_parse_script(script_text)
        states_other = {None: runtime_compile._State(script, None)} # pylint: disable=protected-access
        lock_mock = unittest.mock.MagicMock()
        lock_mock.__enter__.side_effect = lambda: states.setdefault(id(script), states_other)
        with unittest.mock.patch.object(runtime_compile, '_SCRIPT_STATES_LOCK', lock_mock):
            self.assertIs(runtime_compile._script_states(script), states_other) # pylint: disable=protected-access
        self.assertEqual(execute_script(script), 2)


    def test_threads(self):
        # Threads that execute the same script share its compiled code - the executions do not interfere
        script = barescript_parse_script('''\
include <url.bare>

function fib(n):
    return if(n < 2, n, fib(n - 1) + fib(n - 2))
endfunction

ix = 0
while ix < 20:
    ix = ix + 1
    systemGlobalSet('last', urlEncodeComponent('a ' + id) + fib(8))
endwhile
return last
''')
        barrier = threading.Barrier(8)

        def worker(id_):
            barrier.wait()
            options = {'globals': {'id': id_}}
            return execute_script(script, options), options['statementCount']

        for threshold in (1, 3, 30):
            with unittest.mock.patch.dict(COMPILE_SETTINGS, {'threshold': threshold}), \
                 concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
                results = list(executor.map(worker, map(str, range(8))))
            self.assertListEqual([result for result, _ in results], [f'a%20{id_}21' for id_ in range(8)])
            self.assertEqual(len({statement_count for _, statement_count in results}), 1)
