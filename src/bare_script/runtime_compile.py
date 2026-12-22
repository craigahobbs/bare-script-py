# Licensed under the MIT License
# https://github.com/craigahobbs/bare-script-py/blob/main/LICENSE

"""
The BareScript compiler - compiles a script function's statements (or a script's top-level statements) to a
Python function. The interpreter (runtime.py) remains the reference implementation: a compiled function falls
back to it when statement coverage is recording and when the function cannot be compiled (irreducible jumps, or
statements nested too deeply for Python).
"""

import datetime
import functools
import keyword
import math
import os
import re
import sys
import threading
import types
from typing import NamedTuple

from .library import SCRIPT_FUNCTIONS, _regex_match_groups, _regex_replace_valid
from .value import REGEX_TYPE, ValueArgsError, value_boolean, value_compare, value_normalize_datetime, value_parse_integer, \
    value_round_number, value_string, value_type


# The compiler settings - "threshold" is the number of times that a script function's statements are interpreted before
# the function is compiled (0 disables compilation). Compiling a statement takes about as long as interpreting it 30
# times, so a function is compiled when it has taken as long to interpret as it takes to compile.
COMPILE_SETTINGS = {'threshold': 30, 'ignoreCoverage': False}


def compile_configure(mode):
    """
    Configure the compiler from the "BARESCRIPT_COMPILE" environment variable value - "off" to interpret only,
    "all" to compile every function on its first call and every script, "force" to do so even when statement
    coverage is recording (to test the compiler - the coverage is then wrong), or the threshold. Any other value
    is ignored.

    :param mode: The mode
    :type mode: str or None
    """

    if mode == 'off':
        COMPILE_SETTINGS['threshold'] = 0
    elif mode in ('all', 'force'):
        COMPILE_SETTINGS['threshold'] = 1
        COMPILE_SETTINGS['ignoreCoverage'] = mode == 'force'
    elif mode is not None and re.match(r'^[0-9]+$', mode):
        COMPILE_SETTINGS['threshold'] = int(mode)


compile_configure(os.environ.get('BARESCRIPT_COMPILE'))


# The interpreter's functions - set by the runtime (this module does not import it)
_INTERPRETER = {}


def compile_runtime(interpreter):
    """
    Set the interpreter's functions for compiled code

    :param interpreter: The map of name to interpreter function
    :type interpreter: dict
    """

    _INTERPRETER.update(interpreter)


#
# Script function values
#


class ScriptFunction:
    """
    A script function value, callable as (args, options). When the function is compiled, the value's class
    becomes the direct function class for the function's parameters - see :func:`_direct_class`.
    """

    __slots__ = ('state', 'globals', 'direct')


    def __init__(self, state, globals_):
        self.state = state
        self.globals = globals_
        self.direct = None


    def __call__(self, args, options):
        state = self.state
        if _is_compile_off(options):
            return _INTERPRETER['script_function'](state.script, state.function, state.label_indexes, args, options)
        elif options['globals'] is not self.globals or not (self.direct is not None or self.compile()):
            return _INTERPRETER['script_function'](state.script, state.function, state.label_indexes, args, options, state)
        return _execute_compiled(self.direct, _direct_args(state.function, args), options)


    def compile(self):
        """Compile the function if it has been interpreted enough - returns true if the function is compiled"""

        state = self.state
        if state.compiled is None and (state.failed or not state.is_hot()):
            return False
        direct = state.bind(self.globals)
        if direct is None:
            return False
        self.direct = direct
        self.__class__ = _DIRECT_CLASSES[state.compiled.class_name] # pylint: disable=assigning-non-slot
        return True


# Is the compiler off for a script execution?
def _is_compile_off(options):
    return options.get('compile') is False or COMPILE_SETTINGS['threshold'] == 0


# Compute a compiled function's positional arguments - the last-argument array is a list argument
def _direct_args(function, args):
    func_args = function.get('args')
    if not func_args:
        return ()
    arg_count = len(func_args)
    args_length = len(args)
    if function.get('lastArgArray'):
        ix_last = arg_count - 1
        return [*args[:ix_last], *([None] * (ix_last - args_length)), args[ix_last:]]
    if args_length == arg_count:
        return args
    return [*args[:arg_count], *([None] * (arg_count - args_length))]


# The direct function classes - a call site that tests a function value's class knows that the function is
# compiled and what its parameters are, and so can call its compiled function, "direct", with positional arguments
_DIRECT_CLASSES = {}


# Get the direct function class for a parameter count
def _direct_class(arg_count, last_arg_array):
    name = f'ƒF{arg_count}{"A" if last_arg_array else ""}'
    direct_class = _DIRECT_CLASSES.get(name)
    if direct_class is None:
        direct_class = _DIRECT_CLASSES.setdefault(name, type(name, (ScriptFunction,), {'__slots__': ()}))
        _CELLS.setdefault(name, types.CellType(direct_class))
        _VALUE_TYPES.setdefault(direct_class, 'function')
    return name


# The state of a function statement model, shared by every definition of the function, or of a script model's top-level
# statements
class _State:
    __slots__ = ('script', 'function', 'statements', 'label_indexes', 'work', 'failed', 'failed_loops', 'compiled')

    def __init__(self, script, function):
        self.script = script
        self.function = function
        self.statements = (script if function is None else function)['statements']
        self.label_indexes = _INTERPRETER['compute_label_indexes'](self.statements)
        self.work = 0
        self.failed = False
        self.failed_loops = set()
        self.compiled = None


    def is_hot(self):
        """Have the statements been interpreted enough to compile? "work" is the count of interpreted statements."""

        return self.work >= (COMPILE_SETTINGS['threshold'] - 1) * len(self.statements)


    def bind(self, globals_):
        """
        Compile the statements, if necessary, and create their Python function for a script's globals - returns None
        if the statements must be interpreted
        """

        if self.compiled is None and not self.failed:
            self.compiled = _compile_statements(self, globals_)
            self.failed = self.compiled is None
        return self.compiled.bind(globals_) if self.compiled is not None else None


# The most recently executed script models' states, by script model ID. A state refers to its model, so an ID is
# not reused while its state is cached.
_SCRIPT_STATES = {}
_SCRIPT_STATES_MAX = 256
_SCRIPT_STATES_LOCK = threading.Lock()


# Get the states of a script model's functions, by function statement model ID, and of its top-level statements, by None
def _script_states(script):
    entry = _SCRIPT_STATES.get(id(script))
    if entry is None:
        with _SCRIPT_STATES_LOCK:
            entry = _SCRIPT_STATES.get(id(script))
            if entry is None:
                while len(_SCRIPT_STATES) >= _SCRIPT_STATES_MAX:
                    del _SCRIPT_STATES[next(iter(_SCRIPT_STATES))]
                entry = _SCRIPT_STATES[id(script)] = {None: _State(script, None)}
    return entry


def define_script_function(script, function, globals_):
    """
    Create a script function's global function value

    :param script: The script model
    :type script: dict
    :param function: The function statement model
    :type function: dict
    :param globals_: The script global variables
    :type globals_: dict
    :returns: The script function, callable as (args, options)
    """

    states = _script_states(script)
    state = states.get(id(function))
    if state is None:
        state = states.setdefault(id(function), _State(script, function))
    return ScriptFunction(state, globals_)


def compile_script(script, options):
    """
    Get the state of a script's top-level statements, and their Python function if they are compiled

    :param script: The script model
    :type script: dict
    :param options: The script execution options
    :type options: dict
    :returns: The state (None if the compiler is off) and the compiled top-level function, callable as (options), or None
        to interpret
    """

    if _is_compile_off(options):
        return None, None
    state = _script_states(script)[None]
    if not state.is_hot() or _rt_coverage(options['globals']):
        return state, None
    main = state.bind(options['globals'])
    return state, (functools.partial(_execute_compiled, main, ()) if main is not None else None)


def compile_loop(state, ix_label, options, locals_):
    """
    Compile the rest of an interpreted function's (or script's) execution when a loop has been interpreted enough. This
    is called when the interpreter jumps backward.

    :param state: The function's (or script's top-level statements') state
    :type state: object
    :param ix_label: The label statement's index
    :type ix_label: int
    :param options: The script execution options
    :type options: dict
    :param locals_: The local variables
    :type locals_: dict or None
    :returns: The compiled function, callable as (options), which executes the statements that follow the label, or None
        to continue interpreting
    """

    if not state.is_hot() or ix_label in state.failed_loops:
        return None

    # A loop within another loop cannot be entered - the function is compiled when the outer loop, or the function, repeats
    compiled = _compile_statements(state, options['globals'], ix_label, locals_)
    loop = compiled.bind(options['globals']) if compiled is not None else None
    if loop is None:
        state.failed_loops.add(ix_label)
        return None
    args = [locals_.get(name, _UNASSIGNED) for name in compiled.loop_names] if locals_ is not None else ()
    return functools.partial(_execute_compiled, loop, args)


# Execute a compiled function
def _execute_compiled(func, args, options):
    context = Context(options)
    try:
        return func(context, *args)
    finally:
        context.end()


#
# The compiled code's runtime support
#


class Context:
    """
    The execution context of compiled code - the execution options, the globals, and the statement counter, which
    counts down the statements that may be executed before the limit. The limit is raised to the maximum in steps, since
    Python's small integers are its fastest.
    """

    __slots__ = ('options', 'globals', 'maximum', 'limit', 'count')


    def __init__(self, options):
        maximum = options.get('maxStatements', _INTERPRETER['max_statements'])
        self.options = options
        self.globals = options['globals']
        self.maximum = math.floor(maximum) if 0 < maximum < math.inf else math.inf
        self.limit = min(self.maximum, _LIMIT_STEP)
        self.count = self.limit - options.setdefault('statementCount', 0)


    def end(self):
        """Set the options' statement count"""

        if 'statementCount' in self.options:
            self.options['statementCount'] = self.limit - self.count


    def begin(self):
        """Set the statement counter from the options' statement count"""

        self.count = self.limit - self.options['statementCount']


# The statement limit step
_LIMIT_STEP = 1 << 29


# A compiled function's static data
class _Statements(NamedTuple):
    script: dict
    statements: list
    label_indexes: dict
    names: dict


# The value of an unassigned local variable
_UNASSIGNED = object()


# Is statement coverage recording?
def _rt_coverage(globals_):
    coverage_global = globals_.get(_INTERPRETER['coverage_name'])
    return isinstance(coverage_global, dict) and bool(coverage_global.get('enabled')) and not COMPILE_SETTINGS['ignoreCoverage']


# Interpret a compiled function's call, if necessary - the function was called with other globals, or statement
# coverage is recording
def _rt_interpret(context, zz, function, args):
    if function.get('lastArgArray'):
        args = [*args[:-1], *args[-1]]
    context.end()
    try:
        return _INTERPRETER['script_function'](zz.script, function, zz.label_indexes, args, context.options)
    finally:
        context.begin()


# Raise the statement limit toward the maximum
def _rt_limit(context, count):
    step = min(context.maximum - context.limit, _LIMIT_STEP)
    context.limit += step
    context.count += step
    return count + step


# Bail out of compiled code to the interpreter at a statement - there are fewer statements left to the maximum than may
# execute before the statement counter is next tested. The interpreter raises the error at the statement that passes the
# maximum, if any does.
def _rt_bail(context, zz, ix_statement, slots):
    locals_ = None
    if zz.names is not None:
        # A counter variable's value may only be in its integer variable
        locals_ = {
            name: float(slots[slot]) if slot.startswith('ƒi') else slots[slot]
            for slot, name in zz.names.items() if slots.get(slot, _UNASSIGNED) is not _UNASSIGNED
        }
    context.end()
    try:
        return _INTERPRETER['execute'](zz.script, zz.statements, context.options, locals_, zz.label_indexes, ix_statement)
    finally:
        context.begin()


# Unknown jump label
def _rt_unknown_label(zz, ix_statement, label):
    raise _INTERPRETER['error'](zz.script, zz.statements[ix_statement], f'Unknown jump label "{label}"')


# Call a function value
def _rt_call(context, zz, ix_statement, func_name, func_args, func_value, pending=0):
    # Count the pending statements while the function executes, or if it raises a runtime error
    context.count -= pending
    if func_value is None:
        raise _INTERPRETER['error'](zz.script, zz.statements[ix_statement], f'Undefined function "{func_name}"')
    context.end()
    try:
        result = func_value(func_args, context.options)
        context.begin()
    except Exception: # pylint: disable=broad-exception-caught
        context.begin()
        result = _rt_call_error(context, zz, ix_statement, func_name)
    context.count += pending
    return result


# Call a library function that neither executes statements nor uses the statement count
def _rt_call_library(context, zz, ix_statement, func_name, func_args, func_value, pending=0):
    if func_value is not SCRIPT_FUNCTIONS[func_name]:
        return _rt_call(context, zz, ix_statement, func_name, func_args, func_value, pending)
    try:
        return func_value(func_args, context.options)
    except Exception: # pylint: disable=broad-exception-caught
        return _rt_call_error(context, zz, ix_statement, func_name)


# Handle a function call error (within the exception handler)
def _rt_call_error(context, zz, ix_statement, func_name):
    error = sys.exc_info()[1]
    runtime_error = _INTERPRETER['error']
    if isinstance(error, runtime_error):
        raise error

    # Log and return null
    options = context.options
    if 'logFn' in options and options.get('debug'):
        error_message = runtime_error(
            zz.script, zz.statements[ix_statement], f'BareScript: Function "{func_name}" failed with error: {error}'
        )
        options['logFn'](str(error_message))
    if isinstance(error, ValueArgsError):
        return error.return_value
    return None


# Execute a function statement
def _rt_function(context, zz, ix_statement):
    function = zz.statements[ix_statement]['function']
    context.globals[function['name']] = define_script_function(zz.script, function, context.globals)


# Execute an include statement
def _rt_include(context, zz, ix_statement):
    context.end()
    _INTERPRETER['include'](zz.script, zz.statements[ix_statement], context.options)


# Helper to normalize an arithmetic result - see the interpreter's _arithmetic_result
def _rt_result(result):
    if isinstance(result, complex):
        return None
    return result if -sys.float_info.max <= result <= sys.float_info.max else None


# Is a value a number operand?
def _rt_is_number(value):
    return type(value) is float or type(value) is int # pylint: disable=unidiomatic-typecheck


# Is a value an integer operand?
def _rt_is_integer(value):
    return type(value) is int or (type(value) is float and value.is_integer()) # pylint: disable=unidiomatic-typecheck


# The "+" operator
def _rt_add(left_value, right_value):
    if _rt_is_number(left_value) and _rt_is_number(right_value):
        return _rt_result(left_value + right_value)
    elif type(left_value) is str: # pylint: disable=unidiomatic-typecheck
        return left_value + value_string(right_value)
    elif type(right_value) is str: # pylint: disable=unidiomatic-typecheck
        return value_string(left_value) + right_value
    try:
        if isinstance(left_value, datetime.date) and _rt_is_number(right_value):
            return value_normalize_datetime(left_value) + datetime.timedelta(milliseconds=right_value)
        elif _rt_is_number(left_value) and isinstance(right_value, datetime.date):
            return value_normalize_datetime(right_value) + datetime.timedelta(milliseconds=left_value)
    except OverflowError:
        pass
    return None


# The "-" operator
def _rt_sub(left_value, right_value):
    if _rt_is_number(left_value) and _rt_is_number(right_value):
        return _rt_result(left_value - right_value)
    elif isinstance(left_value, datetime.date) and isinstance(right_value, datetime.date):
        left_dt = value_normalize_datetime(left_value)
        right_dt = value_normalize_datetime(right_value)
        return value_round_number((left_dt - right_dt).total_seconds() * 1000, 0)
    return None


# The "*" operator
def _rt_mul(left_value, right_value):
    return _rt_result(left_value * right_value) if _rt_is_number(left_value) and _rt_is_number(right_value) else None


# The "/" operator
def _rt_div(left_value, right_value):
    if _rt_is_number(left_value) and _rt_is_number(right_value) and right_value != 0:
        return _rt_result(left_value / right_value)
    return None


# The "%" operator - the remainder has the dividend's sign, as in JavaScript
def _rt_mod(left_value, right_value):
    if _rt_is_number(left_value) and _rt_is_number(right_value):
        try:
            # Adding zero turns fmod's negative zero (a negative dividend's zero remainder) into zero
            result = math.fmod(left_value, right_value) + 0.0
            return _rt_result(int(result) if isinstance(left_value, int) and isinstance(right_value, int) else result)
        except (OverflowError, ValueError):
            pass
    return None


# The "**" operator
def _rt_pow(left_value, right_value):
    if _rt_is_number(left_value) and _rt_is_number(right_value):
        try:
            return _rt_result(left_value ** right_value)
        except (OverflowError, ZeroDivisionError):
            pass
    return None


# The bitwise operators
def _rt_and(left_value, right_value):
    return int(left_value) & int(right_value) if _rt_is_integer(left_value) and _rt_is_integer(right_value) else None

def _rt_or(left_value, right_value):
    return int(left_value) | int(right_value) if _rt_is_integer(left_value) and _rt_is_integer(right_value) else None

def _rt_xor(left_value, right_value):
    return int(left_value) ^ int(right_value) if _rt_is_integer(left_value) and _rt_is_integer(right_value) else None

def _rt_shl(left_value, right_value):
    return int(left_value) << int(right_value) if _rt_is_integer(left_value) and _rt_is_integer(right_value) else None

def _rt_shr(left_value, right_value):
    return int(left_value) >> int(right_value) if _rt_is_integer(left_value) and _rt_is_integer(right_value) else None

def _rt_not(value):
    return ~int(value) if _rt_is_integer(value) else None


# The arrayJoin function for valid arguments
def _rt_array_join(array, separator):
    try:
        return separator.join(array)
    except TypeError:
        return separator.join([value_string(value) for value in array])


# The value types by class
_VALUE_TYPES = {
    type(None): 'null', str: 'string', bool: 'boolean', int: 'number', float: 'number', dict: 'object', list: 'array',
    datetime.date: 'datetime', datetime.datetime: 'datetime', ScriptFunction: 'function', REGEX_TYPE: 'regex'
}


# The compiled code's runtime. Compiled code refers to these as closure variables, so a script cannot. Every name
# in compiled code other than a script's global variables begins with "ƒ", which cannot begin a script's name.
_CELLS = {name: types.CellType(value) for name, value in {
    # Classes
    'ƒtype': type,
    'ƒbool': bool,
    'ƒdict': dict,
    'ƒfloat': float,
    'ƒint': int,
    'ƒlist': list,
    'ƒregex': REGEX_TYPE,
    'ƒstr': str,
    'ƒException': Exception,

    # The classes whose false values are false (e.g. an empty dict is true)
    'ƒfalsy': frozenset((type(None), bool, float, int, list, str)),

    # Runtime functions
    'ƒU': _UNASSIGNED,
    'ƒlocals': locals,
    'ƒcov': _rt_coverage,
    'ƒinterp': _rt_interpret,
    'ƒbail': _rt_bail,
    'ƒunk': _rt_unknown_label,
    'ƒcall': _rt_call,
    'ƒlib': _rt_call_library,
    'ƒlimit': _rt_limit,
    'ƒerr': _rt_call_error,
    'ƒdef': _rt_function,
    'ƒinc': _rt_include,
    'ƒadd': _rt_add,
    'ƒsub': _rt_sub,
    'ƒmul': _rt_mul,
    'ƒdiv': _rt_div,
    'ƒmod': _rt_mod,
    'ƒpow': _rt_pow,
    'ƒand': _rt_and,
    'ƒor': _rt_or,
    'ƒxor': _rt_xor,
    'ƒshl': _rt_shl,
    'ƒshr': _rt_shr,
    'ƒnot': _rt_not,
    'ƒtb': value_boolean,
    'ƒvc': value_compare,
    'ƒvs': value_string,
    'ƒvt': value_type,
    'ƒvts': _VALUE_TYPES.get,

    # Library functions
    'ƒabs': abs,
    'ƒceil': math.ceil,
    'ƒfloor': math.floor,
    'ƒfmod': math.fmod,
    'ƒsqrt': math.sqrt,
    'ƒlen': len,
    'ƒord': ord,
    'ƒaj': _rt_array_join,
    'ƒpint': value_parse_integer,
    'ƒrg': _regex_match_groups,
    'ƒrr': _regex_replace_valid
}.items()}


#
# The intrinsic function templates - each returns the fast path's condition and value Python expressions for the
# call's argument expressions, or None if there is no fast path for the call. A call that fails the condition calls
# the library function, which handles the invalid arguments. A template with a "stmt" member executes that
# statement before its value is computed. A template whose code can raise (e.g. a recursive array's string) has a
# true "throws" member - the call site then handles the error as the interpreter's function call does.
#


# Number test expression - an expression test is None if it is certainly true, and "False" if it is certainly false
def _expr_is_number(arg, integer_first=False):
    if arg.t is not None:
        return None if arg.t in ('float', 'number') else 'False'
    elif integer_first:
        return f'(ƒtype({arg.c}) is ƒint or ƒtype({arg.c}) is ƒfloat)'
    return f'(ƒtype({arg.c}) is ƒfloat or ƒtype({arg.c}) is ƒint)'

def _expr_is_float(arg):
    return _expr_is_type(arg, 'float', 'ƒfloat')


# Type test expression
def _expr_is_type(arg, type_, class_name):
    if arg.t is not None and not (arg.t == 'number' and type_ == 'float'):
        return None if arg.t == type_ else 'False'
    return f'ƒtype({arg.c}) is {class_name}'

def _expr_is_array(arg):
    return _expr_is_type(arg, 'array', 'ƒlist')

def _expr_is_object(arg):
    return _expr_is_type(arg, 'object', 'ƒdict')

def _expr_is_string(arg):
    return _expr_is_type(arg, 'string', 'ƒstr')


# Array index test and value expressions
def _expr_index(array, index, op='<'):
    if index.t is not None and index.i is None:
        return 'False', None
    elif index.i is not None:
        return (f'{index.i} {op} ƒlen({array.c})' if index.p else f'0 <= {index.i} {op} ƒlen({array.c})'), index.i
    return f'(ƒtype({index.c}) is ƒint or ƒtype({index.c}) is ƒfloat and {index.c}.is_integer()) and 0 <= {index.c} {op} ƒlen({array.c})', \
        f'ƒint({index.c})'


# Join condition expressions
def _conds(*conds):
    return 'False' if 'False' in conds else ' and '.join([cond for cond in conds if cond is not None]) or None


def _template_array_copy(args):
    return {'cond': _expr_is_array(args[0]), 'value': f'{args[0].c}.copy()'} if len(args) == 1 else None

def _template_array_extend(args):
    if len(args) != 2:
        return None
    return {'cond': _conds(*map(_expr_is_array, args)), 'stmt': f'{args[0].c}.extend({args[1].c})', 'value': args[0].c}

def _template_array_get(args):
    if len(args) != 2:
        return None
    cond, index = _expr_index(*args)
    return {'cond': _conds(_expr_is_array(args[0]), cond), 'value': f'{args[0].c}[{index}]'}

def _template_array_join(args):
    if len(args) != 2:
        return None
    return {'cond': _conds(_expr_is_array(args[0]), _expr_is_string(args[1])), 'value': f'ƒaj({args[0].c}, {args[1].c})', 'throws': True}

def _template_array_length(args):
    return {'cond': _expr_is_array(args[0]), 'value': f'ƒlen({args[0].c})'} if len(args) == 1 else None

def _template_array_new(args):
    return {'cond': None, 'value': f'[{", ".join(arg.c for arg in args)}]', 'type': 'array'}

def _template_array_pop(args):
    return {'cond': _conds(_expr_is_array(args[0]), args[0].c), 'value': f'{args[0].c}.pop()'} if len(args) == 1 else None

def _template_array_push(args):
    if len(args) < 2:
        return None
    stmt = f'{args[0].c}.append({args[1].c})' if len(args) == 2 else f'{args[0].c}.extend(({", ".join(arg.c for arg in args[1:])}))'
    return {'cond': _expr_is_array(args[0]), 'stmt': stmt, 'value': args[0].c}

def _template_array_set(args):
    if len(args) != 3:
        return None
    cond, index = _expr_index(*args[:2])
    return {'cond': _conds(_expr_is_array(args[0]), cond), 'stmt': f'{args[0].c}[{index}] = {args[2].c}', 'value': args[2].c}

def _template_array_slice(args):
    return _template_slice(args, _expr_is_array) if len(args) != 1 else \
        {'cond': _expr_is_array(args[0]), 'value': f'{args[0].c}.copy()'}

def _template_math_abs(args):
    return {'cond': _expr_is_number(args[0]), 'value': f'ƒabs({args[0].c})'} if len(args) == 1 else None

def _template_math_ceil(args):
    return {'cond': _expr_is_number(args[0]), 'value': f'ƒceil({args[0].c})', 'throws': True} if len(args) == 1 else None

def _template_math_floor(args):
    return {'cond': _expr_is_number(args[0]), 'value': f'ƒfloor({args[0].c})', 'throws': True} if len(args) == 1 else None

def _template_math_max(args):
    if len(args) != 2:
        return None
    return {'cond': _conds(*map(_expr_is_number, args)), 'value': f'({args[0].c} if {args[1].c} <= {args[0].c} else {args[1].c})'}

def _template_math_min(args):
    if len(args) != 2:
        return None
    return {'cond': _conds(*map(_expr_is_number, args)), 'value': f'({args[1].c} if {args[1].c} < {args[0].c} else {args[0].c})'}

def _template_math_sqrt(args):
    if len(args) != 1:
        return None
    return {'cond': _conds(_expr_is_number(args[0]), f'{args[0].c} >= 0'), 'value': f'ƒsqrt({args[0].c})', 'throws': True}

def _template_number_parse_int(args):
    return {'cond': _expr_is_string(args[0]), 'value': f'ƒpint({args[0].c}, 10)', 'throws': True} if len(args) == 1 else None

def _template_object_copy(args):
    return {'cond': _expr_is_object(args[0]), 'value': f'{args[0].c}.copy()'} if len(args) == 1 else None

def _template_object_delete(args):
    if len(args) != 2:
        return None
    return {
        'cond': _conds(_expr_is_object(args[0]), _expr_is_string(args[1])),
        'stmt': f'{args[0].c}.pop({args[1].c}, None)',
        'value': 'None'
    }

def _template_object_get(args):
    if len(args) not in (2, 3):
        return None
    return {
        'cond': _conds(_expr_is_object(args[0]), _expr_is_string(args[1])),
        'value': f'{args[0].c}.get({", ".join(arg.c for arg in args[1:])})'
    }

def _template_object_has(args):
    if len(args) != 2:
        return None
    return {
        'cond': _conds(_expr_is_object(args[0]), _expr_is_string(args[1])),
        'value': f'{args[1].c} in {args[0].c}',
        'type': 'boolean'
    }

def _template_object_keys(args):
    return {'cond': _expr_is_object(args[0]), 'value': f'[*{args[0].c}]'} if len(args) == 1 else None

def _template_object_new(args):
    if any(arg.t != 'string' for arg in args[::2]):
        return None
    members = [f'{key.c}: {args[ix * 2 + 1].c if ix * 2 + 1 < len(args) else "None"}' for ix, key in enumerate(args[::2])]
    return {'cond': None, 'value': f'{{{", ".join(members)}}}', 'type': 'object'}

def _template_object_set(args):
    if len(args) != 3:
        return None
    return {
        'cond': _conds(_expr_is_object(args[0]), _expr_is_string(args[1])),
        'stmt': f'{args[0].c}[{args[1].c}] = {args[2].c}',
        'value': args[2].c
    }

def _template_regex_match(args):
    if len(args) != 2:
        return None
    return {
        'cond': _conds(_expr_is_type(args[0], 'regex', 'ƒregex'), _expr_is_string(args[1])),
        'value': f'(ƒrg(ƒx) if (ƒx := {args[0].c}.search({args[1].c})) is not None else None)',
        'throws': True
    }

def _template_regex_match_all(args):
    if len(args) != 2:
        return None
    return {
        'cond': _conds(_expr_is_type(args[0], 'regex', 'ƒregex'), _expr_is_string(args[1])),
        'value': f'[ƒrg(ƒm) for ƒm in {args[0].c}.finditer({args[1].c})]',
        'throws': True
    }

def _template_regex_replace(args):
    if len(args) != 3:
        return None
    return {
        'cond': _conds(_expr_is_type(args[0], 'regex', 'ƒregex'), *map(_expr_is_string, args[1:])),
        'value': f'ƒrr({args[0].c}, {args[1].c}, {args[2].c})',
        'throws': True
    }

def _template_string_char_at(args):
    if len(args) != 2:
        return None
    cond, index = _expr_index(*args)
    return {'cond': _conds(_expr_is_string(args[0]), cond), 'value': f'{args[0].c}[{index}]'}

def _template_string_char_code_at(args):
    if len(args) != 2:
        return None
    cond, index = _expr_index(*args)
    return {'cond': _conds(_expr_is_string(args[0]), cond), 'value': f'ƒord({args[0].c}[{index}])'}

def _template_string_ends_with(args):
    return _template_strings(args, 2, 'endswith', 'boolean')

def _template_string_index_of(args):
    if len(args) == 3:
        cond, index = _expr_index(args[0], args[2], '<=')
        return {'cond': _conds(*map(_expr_is_string, args[:2]), cond), 'value': f'{args[0].c}.find({args[1].c}, {index})'}
    return _template_strings(args, 2, 'find', None)

def _template_string_length(args):
    return {'cond': _expr_is_string(args[0]), 'value': f'ƒlen({args[0].c})'} if len(args) == 1 else None

def _template_string_lower(args):
    return _template_strings(args, 1, 'lower', None)

def _template_string_new(args):
    if len(args) != 1:
        return None
    return {'cond': None, 'value': f'({args[0].c} if ƒtype({args[0].c}) is ƒstr else ƒvs({args[0].c}))', 'throws': True}

def _template_string_slice(args):
    return _template_slice(args, _expr_is_string)

def _template_string_split(args):
    if len(args) != 2:
        return None
    return {
        'cond': _conds(*map(_expr_is_string, args), args[1].c),
        'value': f'{args[0].c}.split({args[1].c})'
    }

def _template_string_starts_with(args):
    return _template_strings(args, 2, 'startswith', 'boolean')

def _template_string_trim(args):
    return _template_strings(args, 1, 'strip', None)

def _template_string_upper(args):
    return _template_strings(args, 1, 'upper', None)

def _template_system_type(args):
    return {'cond': None, 'value': f'(ƒvts(ƒtype({args[0].c})) or ƒvt({args[0].c}))'} if len(args) == 1 else None


# Template for a string method of string arguments
def _template_strings(args, count, method, type_):
    if len(args) != count:
        return None
    return {
        'cond': _conds(*map(_expr_is_string, args)),
        'value': f'{args[0].c}.{method}({", ".join(arg.c for arg in args[1:])})',
        'type': type_
    }


# Template for the arraySlice and stringSlice functions
def _template_slice(args, is_type):
    if len(args) not in (2, 3):
        return None
    start_cond, start = _expr_index(args[0], args[1], '<=')
    end_cond, end = _expr_index(args[0], args[2], '<=') if len(args) == 3 and args[2].t != 'null' else (None, '')
    return {'cond': _conds(is_type(args[0]), start_cond, end_cond), 'value': f'{args[0].c}[{start}:{end}]'}


_INTRINSIC_TEMPLATES = {
    'arrayCopy': _template_array_copy,
    'arrayExtend': _template_array_extend,
    'arrayGet': _template_array_get,
    'arrayJoin': _template_array_join,
    'arrayLength': _template_array_length,
    'arrayNew': _template_array_new,
    'arrayPop': _template_array_pop,
    'arrayPush': _template_array_push,
    'arraySet': _template_array_set,
    'arraySlice': _template_array_slice,
    'mathAbs': _template_math_abs,
    'mathCeil': _template_math_ceil,
    'mathFloor': _template_math_floor,
    'mathMax': _template_math_max,
    'mathMin': _template_math_min,
    'mathSqrt': _template_math_sqrt,
    'numberParseInt': _template_number_parse_int,
    'objectCopy': _template_object_copy,
    'objectDelete': _template_object_delete,
    'objectGet': _template_object_get,
    'objectHas': _template_object_has,
    'objectKeys': _template_object_keys,
    'objectNew': _template_object_new,
    'objectSet': _template_object_set,
    'regexMatch': _template_regex_match,
    'regexMatchAll': _template_regex_match_all,
    'regexReplace': _template_regex_replace,
    'stringCharAt': _template_string_char_at,
    'stringCharCodeAt': _template_string_char_code_at,
    'stringEndsWith': _template_string_ends_with,
    'stringIndexOf': _template_string_index_of,
    'stringLength': _template_string_length,
    'stringLower': _template_string_lower,
    'stringNew': _template_string_new,
    'stringSlice': _template_string_slice,
    'stringSplit': _template_string_split,
    'stringStartsWith': _template_string_starts_with,
    'stringTrim': _template_string_trim,
    'stringUpper': _template_string_upper,
    'systemType': _template_system_type
}


# The library functions that execute statements (by calling a function argument) or use the statement count
_CALLING_FUNCTIONS = ('arrayIndexOf', 'arrayLastIndexOf', 'arraySort', 'systemFetch', 'systemLog', 'systemLogDebug')


# The library functions of the intrinsic function templates
_CELLS.update((f'ƒ{name}', types.CellType(SCRIPT_FUNCTIONS[name])) for name in _INTRINSIC_TEMPLATES)


#
# The compiler
#


# An expression's compiled code:
#  c - the Python expression code
#  t - the static type (None if unknown) - "float" is a number that is certainly a float
#  s - true if the code is simple - free of side effects and unaffected by any other expression's evaluation
#  lit - the literal value
#  cc - the code as a condition, if it differs
#  i - the Python expression code of an integer number's integer value
#  p - true if the integer value is certainly not negative
class _Code(NamedTuple):
    c: str
    t: str = None
    s: bool = False
    lit: object = None
    cc: str = None
    i: str = None
    p: bool = False


# The built-in namespace of compiled functions. A compiled function's global namespace is the script's globals, and
# its built-in namespace has every global variable name that compiled code reads, with the value None, so an
# undefined global variable is null.
_BUILTINS = {}


# Create a function whose built-in namespace is _BUILTINS - a new function's built-in namespace is the creating
# function's when its globals have no "__builtins__"
exec( # pylint: disable=exec-used
    'def create_function(function_type, code, globals_, closure):\n return function_type(code, globals_, None, None, closure)\n',
    {'__builtins__': _BUILTINS},
    _BUILTINS_LOCALS := {}
)
_create_function = _BUILTINS_LOCALS['create_function']


# Compiled statements
class _Compiled:
    __slots__ = ('code', 'cells', 'class_name', 'loop_names')

    def __init__(self, code, cells, class_name, loop_names):
        self.code = code
        self.cells = cells
        self.class_name = class_name
        self.loop_names = loop_names


    def bind(self, globals_):
        """Create the compiled function for a script's globals - returns None if the globals must be interpreted"""

        if type(globals_) is not dict or '__builtins__' in globals_: # pylint: disable=unidiomatic-typecheck
            return None
        cells = self.cells
        closure = tuple(types.CellType(globals_) if name == 'ƒg' else (cells.get(name) or _CELLS[name]) for name in self.code.co_freevars)
        return _create_function(types.FunctionType, self.code, globals_, closure)


# The compiler's state for a function
class _Compiler:
    __slots__ = ('statements', 'globals', 'slots', 'counters', 'defined', 'unassigned', 'ix_statement', 'lines', 'temp_count', 'consts',
                 'pending', 'global_names')

    def __init__(self, statements, globals_):
        self.statements = statements
        self.globals = globals_
        self.slots = None
        self.counters = {}
        self.defined = 0
        self.unassigned = set()
        self.ix_statement = 0
        self.lines = []
        self.temp_count = 0
        self.consts = []
        self.pending = 0
        self.global_names = set()


# Compile a function's (or script's top-level) statements. If a loop's label index is provided, the compiled function
# continues the function's execution at the loop, with the interpreter's local variables as its arguments. Returns None
# if the statements cannot be compiled. Any error (e.g. too many nested blocks, or an invalid model the interpreter
# tolerates) means the statements are interpreted.
def _compile_statements(state, globals_, ix_loop=None, locals_=None):
    try:
        return _compile_statements_helper(state, globals_, ix_loop, locals_)
    except Exception: # pylint: disable=broad-exception-caught
        return None


def _compile_statements_helper(state, globals_, ix_loop, locals_):
    script = state.script
    function = state.function
    statements = state.statements
    label_indexes = state.label_indexes
    if ix_loop is not None:
        # Enter the loop with a jump
        statements = [{'jump': {'label': statements[ix_loop]['label']['name']}}, *statements]
        label_indexes = _INTERPRETER['compute_label_indexes'](statements)

    # Compute the jump targets - an unreachable jump has no target
    jump_targets = [label_indexes.get(statement['jump']['label']) if 'jump' in statement else None for statement in statements]
    reachable = set()
    nexts = [0]
    while nexts:
        ix_next = nexts.pop()
        if ix_next < len(statements) and ix_next not in reachable:
            reachable.add(ix_next)
            nexts.extend(_statement_nexts(statements[ix_next], ix_next, jump_targets))
    jump_targets = [ix_label if ix_statement in reachable else None for ix_statement, ix_label in enumerate(jump_targets)]

    # Compute the structured control flow scopes
    scopes = _compile_scopes(statements, jump_targets)
    if scopes is None:
        return None

    # Compute the local variable slots - the function arguments followed by the assigned variables
    cx = _Compiler(statements, globals_)
    params = []
    defined_states = None
    if function is not None:
        cx.slots = {}
        for func_arg in function.get('args') or ():
            cx.slots[func_arg] = f'ƒa{len(params)}'
            params.append(cx.slots[func_arg])
        slot_count = len(params)
        for statement in statements:
            if 'expr' in statement:
                name = statement['expr'].get('name')
                if name is not None and name not in cx.slots:
                    cx.slots[name] = f'ƒl{slot_count}'
                    slot_count += 1
        defined_states = _compile_defined(cx, statements, jump_targets, params if ix_loop is None else map(cx.slots.get, locals_))
        cx.counters = _compile_counters(cx, statements, defined_states)
        if ix_loop is not None:
            # A counter variable's value when the loop is entered must also be an integral float
            for name in [name for name in cx.counters if name in locals_]:
                value = locals_[name]
                if type(value) is float and value.is_integer() and abs(value) <= _COUNTER_MAX: # pylint: disable=unidiomatic-typecheck
                    cx.counters[name] = cx.counters[name] and value >= 0
                else:
                    del cx.counters[name]
            params = list(cx.slots.values())

    # Generate the function's body
    body, has_jump = _compile_body(cx, scopes, jump_targets, defined_states, 1 if ix_loop is None else 0)

    # A counter variable has a number variable and an integer variable - remove the assignments of those not used
    if cx.counters:
        used = set(re.findall(r'ƒ[il][0-9]+', '\n'.join([line for line in body if '#' not in line or not line.endswith('#counter')])))
        body = [
            re.sub('ƒ.*', 'pass', line) if line.endswith('#counter') and line.split(maxsplit=1)[0] not in used else line
            for line in body
        ]
    names = None
    if cx.slots is not None:
        names = {slot if name not in cx.counters or slot in used else f'ƒi{slot[2:]}': name for name, slot in cx.slots.items()}

    # Generate the function
    name = f'bs_{re.sub("[^A-Za-z0-9_]", "_", str(function["name"]))}' if function is not None else 'bs__main'
    header = [f'def {name}(ƒc{"".join(f", {param}" for param in params)}):']
    if function is not None and ix_loop is None:
        coverage_name = _INTERPRETER['coverage_name']
        coverage_code = '' if script.get('system') else f' or {coverage_name} is not None and ƒcov(ƒg)'
        if coverage_code:
            cx.global_names.add(coverage_name)
        header.append(f' if ƒc.globals is not ƒg{coverage_code}:')
        header.append(f'  return ƒinterp(ƒc, ƒz, ƒfn, [{", ".join(params)}])')
    elif function is None and cx.global_names:
        header.append(f' global {", ".join(sorted(cx.global_names))}')
    if has_jump:
        header.append(' ƒj = 0')
    if ix_loop is None:
        header.extend(f' {slot} = ƒU' for slot in sorted(cx.unassigned))
    elif function is not None:
        header.extend(f' ƒi{slot[2:]} = ƒint({slot})' for name, slot in cx.slots.items() if name in cx.counters and name in locals_)
    source = '\n'.join(header + body)

    # Compile the function within a function whose arguments are its closure variables
    cells = {
        'ƒC': types.CellType(cx.consts),
        'ƒfn': types.CellType(function),
        'ƒg': None,
        'ƒz': types.CellType(_Statements(script, statements, label_indexes, names))
    }
    free_names = [free_name for free_name in sorted(set(re.findall(r'ƒ\w+', source))) if free_name in cells or free_name in _CELLS]
    source = f'def ƒ({", ".join(free_names)}):\n ' + source.replace('\n', '\n ') + '\n'
    module_code = compile(source, f'<barescript {script.get("scriptName") or ""}>', 'exec', dont_inherit=True, optimize=0)
    outer_code = next(const for const in module_code.co_consts if isinstance(const, types.CodeType))
    code = next(const for const in outer_code.co_consts if isinstance(const, types.CodeType))

    # An undefined global variable is null
    for global_name in cx.global_names:
        _BUILTINS.setdefault(global_name, None)
    class_name = _direct_class(len(params), bool(params and function.get('lastArgArray'))) if function is not None else None
    return _Compiled(code, cells, class_name, list(cx.slots) if cx.slots is not None else None)


# Generate a function's body - returns the lines and whether the jump variable is used
def _compile_body(cx, scopes, jump_targets, defined_states, entry_cost):
    statements = cx.statements
    statements_length = len(statements)
    scope_blocks = {scope.label: scope for scope in scopes if not scope.loop}
    scope_loops = {scope.label: scope for scope in scopes if scope.loop}
    counts = _compile_counts(cx, jump_targets, {label + 1 for label in scope_loops}, entry_cost)

    # Compute the scope opens and closes at each coordinate (2 * index is before the statement, 2 * index + 1
    # is within it)
    opens = {}
    closes = {}
    for scope in scopes:
        opens.setdefault(scope.start, []).append(scope)
        closes.setdefault(scope.end, []).append(scope)

    # Generate the statements
    body = []
    indent = ' '
    stack = []
    reachable = True
    has_jump = False

    # Generate a jump to a scope. A jump out of more than one Python loop sets the jump variable, which is tested
    # after each loop.
    def jump_lines(scope):
        nonlocal has_jump
        if scope is stack[-1]:
            return ['continue' if scope.loop else 'break']
        has_jump = True
        if scope not in stack[-1].jumps:
            stack[-1].jumps.append(scope)
        return [f'ƒj = {scope.jump_id}', 'break']

    # Generate the scopes' ends and beginnings at a coordinate
    def emit_scopes(coord):
        nonlocal indent
        for scope in sorted(closes.get(coord, ()), key=lambda scope: -scope.start):
            if scope.is_if:
                indent = indent[:-1]
                if scope.else_lines:
                    body.append(f'{indent}else:')
                    body.extend(f'{indent} {line}' for line in scope.else_lines)
                continue
            if reachable:
                body.append(f'{indent}break')
            indent = indent[:-1]
            stack.pop()
            for jump_scope in scope.jumps:
                body.append(f'{indent}if ƒj == {jump_scope.jump_id}:')
                if jump_scope is stack[-1]:
                    body.append(f'{indent} ƒj = 0')
                    body.append(f'{indent} {"continue" if jump_scope.loop else "break"}')
                else:
                    if jump_scope not in stack[-1].jumps:
                        stack[-1].jumps.append(jump_scope)
                    body.append(f'{indent} break')
        for scope in sorted(opens.get(coord, ()), key=lambda scope: -scope.end):
            if not scope.is_if:
                body.append(f'{indent}while True:')
                indent += ' '
                stack.append(scope)

    label_targets = set(jump_targets)
    for ix_statement, statement in enumerate(statements):
        cx.ix_statement = ix_statement
        cx.defined = defined_states[ix_statement] if defined_states is not None else 0
        cx.temp_count = 0
        emit_scopes(2 * ix_statement)

        # Unreachable statement? Only a jump to a label makes the statements that follow reachable again.
        if not reachable:
            emit_scopes(2 * ix_statement + 1)
            reachable = 'label' in statement and ix_statement in label_targets
            continue

        # Update the statement counter
        lines = cx.lines = []
        cx.pending = counts.begin(ix_statement, lines)

        # Generate the statement
        next_indent = indent
        if 'expr' in statement:
            _compile_assign(cx, statement['expr'].get('name'), statement['expr']['expr'])
        elif 'jump' in statement:
            jump = statement['jump']
            ix_label = jump_targets[ix_statement]
            count_lines = counts.edge(ix_statement, ix_label + 1) if ix_label is not None else []
            if ix_label is not None and ix_label > ix_statement and scope_blocks[ix_label].is_if:
                lines.append(f'if not {_compile_cond(cx, jump["expr"])}:')
                next_indent += ' '
                scope_blocks[ix_label].else_lines = count_lines
            else:
                if ix_label is None:
                    jump_code = [f'ƒunk(ƒz, {ix_statement}, {ascii(jump["label"])})']
                else:
                    jump_code = count_lines + jump_lines((scope_blocks if ix_label > ix_statement else scope_loops)[ix_label])
                if 'expr' in jump:
                    lines.append(f'if {_compile_cond(cx, jump["expr"])}:')
                    lines.extend(f' {line}' for line in jump_code)
                else:
                    lines.extend(jump_code)
                    reachable = False
        elif 'return' in statement:
            lines.append(f'return {_compile_expr(cx, statement["return"]["expr"]).c}' if 'expr' in statement['return'] else 'return None')
            reachable = False
        elif 'function' in statement:
            lines.append(f'ƒdef(ƒc, ƒz, {ix_statement})')
        elif 'include' in statement:
            lines.append(f'ƒinc(ƒc, ƒz, {ix_statement})')
        if reachable and ('label' in statement or ix_statement == statements_length - 1):
            lines.extend(counts.edge(ix_statement, ix_statement + 1))
        body.extend([indent + line for line in lines])
        indent = next_indent
        emit_scopes(2 * ix_statement + 1)
    emit_scopes(2 * statements_length)
    if not body:
        body.append(' pass')
    return body, has_jump


# Compile an expression statement
def _compile_assign(cx, name, expr):
    lines = cx.lines
    if name is None:
        result = _compile_expr(cx, expr, '')
        if not result.s:
            lines.append(result.c)
    elif cx.slots is None:
        result = _compile_expr(cx, expr)
        lines.append(f'{_compile_global_name(cx, name)} = {result.c}')
    else:
        slot = cx.slots[name]
        result = _compile_expr(cx, expr, slot)
        if name in cx.counters:
            lines.append(f'{slot} = {result.c} #counter')
            lines.append(f'ƒi{slot[2:]} = {result.i} #counter')
        elif result.c != slot:
            lines.append(f'{slot} = {result.c}')


# The statement counter's updates. The statements that follow a function call, the statements of a loop, and the
# function's statements each begin a region of statements, which ends at the next function calls, loops, jumps to the
# loop, and returns. When a region begins, the statements of its shortest path are counted, and the function is
# interpreted if there are fewer statements left to the maximum than its longest path. The counter is updated for a
# longer path's statements where the path joins another path, and where it ends.
class _Counts:
    __slots__ = ('syncs', 'loops', 'costs', 'shortest', 'longest', 'pending')

    def __init__(self, loops, costs, syncs):
        self.loops = loops
        self.costs = costs
        self.syncs = syncs
        self.shortest = [0] * (len(costs) + 1)
        self.longest = [0] * (len(costs) + 1)
        self.pending = [None] * (len(costs) + 1)


    # Is a statement the first of a region?
    def _is_begin(self, ix_statement):
        return ix_statement in self.loops or ix_statement == 0 or self.syncs[ix_statement - 1]


    # Generate the counter update at a region's beginning
    def _begin_lines(self, ix_statement, count):
        extra = self.longest[ix_statement] - count
        lines = [
            f'if (ƒn := ƒc.count - {count}) < {extra} and (ƒn := ƒlimit(ƒc, ƒn)) < {extra}:',
            f' return ƒbail(ƒc, ƒz, {ix_statement}, ƒlocals())'
        ]
        if count:
            lines.append('ƒc.count = ƒn')
        return lines


    def begin(self, ix_statement, lines):
        """
        Generate the counter updates at a statement - returns the pending count, the number of statements executed
        (including the statement) that the counter does not include
        """

        if self._is_begin(ix_statement) and self.longest[ix_statement]:
            lines.extend(self._begin_lines(ix_statement, self.shortest[ix_statement]))
        pending = self.pending[ix_statement] + self.costs[ix_statement]
        if self.syncs[ix_statement]:
            if pending:
                lines.append(f'ƒc.count -= {pending}')
            pending = 0
        return pending


    def edge(self, ix_statement, ix_next):
        """Generate the counter updates for a jump, or from a label to the next statement"""

        pending = 0 if self.syncs[ix_statement] else self.pending[ix_statement] + self.costs[ix_statement]
        if ix_next == len(self.syncs) or ix_next in self.loops:
            return [f'ƒc.count -= {pending}'] if pending else []
        if self.syncs[ix_statement] and ix_next != ix_statement + 1:
            return self._begin_lines(ix_next, -self.pending[ix_next])
        pending -= self.pending[ix_next]
        return [f'ƒc.count -= {pending}'] if pending else []


# Compute the statement counter's updates
def _compile_counts(cx, jump_targets, loops, entry_cost):
    statements = cx.statements
    statements_length = len(statements)
    costs = [1] * statements_length
    costs[:1] = [entry_cost] * min(1, statements_length)

    # The statements that the counter must be exact at - those that call a function, and those that return
    syncs = []
    for ix_statement, statement in enumerate(statements):
        model = next(iter(statement.values()))
        syncs.append(
            'function' in statement or 'include' in statement or 'return' in statement or \
            ('jump' in statement and jump_targets[ix_statement] is None) or ('expr' in model and _expr_calls(cx, model['expr']))
        )

    # Compute the shortest and longest path from each statement to the end of its region
    counts = _Counts(loops, costs, syncs)
    for ix_statement in range(statements_length - 1, -1, -1):
        nexts = [] if syncs[ix_statement] else _statement_nexts(statements[ix_statement], ix_statement, jump_targets)
        nexts = [0 if ix_next in loops else ix_next for ix_next in nexts]
        cost = costs[ix_statement]
        counts.shortest[ix_statement] = cost + min((counts.shortest[ix_next] if ix_next else 0 for ix_next in nexts), default=0)
        counts.longest[ix_statement] = cost + max((counts.longest[ix_next] if ix_next else 0 for ix_next in nexts), default=0)

    # Compute the pending count before each statement
    pendings = counts.pending
    for ix_statement, statement in enumerate(statements):
        if counts._is_begin(ix_statement): # pylint: disable=protected-access
            pendings[ix_statement] = -counts.shortest[ix_statement]
        elif pendings[ix_statement] is None:
            # Unreachable
            pendings[ix_statement] = 0
            continue
        pending = 0 if syncs[ix_statement] else pendings[ix_statement] + costs[ix_statement]
        for ix_next in _statement_nexts(statement, ix_statement, jump_targets):
            if ix_next > ix_statement and (pendings[ix_next] is None or pending < pendings[ix_next]):
                pendings[ix_next] = pending
    return counts


# Get the indexes of the statements that may execute after a statement
def _statement_nexts(statement, ix_statement, jump_targets):
    if 'return' in statement:
        return []
    nexts = [ix_statement + 1]
    if 'jump' in statement:
        if 'expr' not in statement['jump']:
            nexts = []
        if jump_targets[ix_statement] is not None:
            nexts.append(jump_targets[ix_statement] + 1)
    return nexts


# Is a function call a call of a library function that does not execute statements?
def _is_library_call(cx, func):
    func_name = func['name']
    return func_name in SCRIPT_FUNCTIONS and func_name not in _CALLING_FUNCTIONS and func.get('args') is not None and \
        (cx.slots is None or func_name not in cx.slots) and cx.globals.get(func_name) is SCRIPT_FUNCTIONS[func_name]


# Does an expression call a function that may execute statements?
def _expr_calls(cx, expr):
    if 'function' in expr:
        func = expr['function']
        return (func['name'] != 'if' and not _is_library_call(cx, func)) or any(_expr_calls(cx, arg) for arg in func.get('args') or ())
    elif 'binary' in expr:
        return _expr_calls(cx, expr['binary']['left']) or _expr_calls(cx, expr['binary']['right'])
    elif 'unary' in expr:
        return _expr_calls(cx, expr['unary']['expr'])
    elif 'group' in expr:
        return _expr_calls(cx, expr['group'])
    return False


# A structured control flow scope
class _Scope:
    __slots__ = ('loop', 'label', 'start', 'end', 'is_if', 'else_lines', 'jumps', 'jump_id')

    def __init__(self, loop, label, start, end):
        self.loop = loop
        self.label = label
        self.start = start
        self.end = end
        self.is_if = False
        self.else_lines = []
        self.jumps = []
        self.jump_id = 2 * label + (2 if loop else 1)


# Compute the structured control flow scopes for the statements' jumps - a block that ends at each forward jump's
# label and a loop that begins at each backward jump's label. Returns the scopes, or None if the jumps are
# irreducible (a jump into a loop).
def _compile_scopes(statements, jump_targets):
    # Create the scopes
    blocks = {}
    loops = {}
    jump_counts = {}
    for ix_statement, ix_label in enumerate(jump_targets):
        if ix_label is None:
            continue
        if ix_label > ix_statement:
            jump_counts[ix_label] = jump_counts.get(ix_label, 0) + 1
            if ix_label not in blocks:
                blocks[ix_label] = _Scope(False, ix_label, 2 * ix_statement, 2 * ix_label + 1)
        elif ix_label not in loops:
            loops[ix_label] = _Scope(True, ix_label, 2 * ix_label + 1, 2 * ix_statement + 2)
        else:
            loops[ix_label].end = 2 * ix_statement + 2
    scopes = [*blocks.values(), *loops.values()]

    # A block that only its first statement jumps out of is an "if" statement
    for block in blocks.values():
        block.is_if = jump_counts[block.label] == 1 and 'expr' in statements[block.start // 2]['jump']

    # Nest the scopes - a block's start moves earlier and a loop's end moves later
    changed = True
    while changed:
        changed = False
        for scope1 in scopes:
            for scope2 in scopes:
                if scope1.start < scope2.start < scope1.end < scope2.end:
                    if not scope2.loop:
                        scope2.start = scope1.start
                        scope2.is_if = False
                    elif scope1.loop:
                        scope1.end = scope2.end
                    else:
                        # A block that starts before a loop and ends within it is a jump into the loop
                        return None
                    changed = True
    return scopes


# Get a local variable's bit
def _slot_bit(slot):
    return 1 << int(slot[2:])


# Compute the definitely-assigned local variables at each statement - a forward must-analysis. Returns the list of
# local variable bit sets (None if the statement is unreachable).
def _compile_defined(cx, statements, jump_targets, entry_slots):
    states = [None] * (len(statements) + 1)
    states[0] = 0
    for slot in entry_slots:
        states[0] |= _slot_bit(slot)

    # Iterate to a fixed point
    changed = True
    while changed:
        changed = False
        for ix_statement, statement in enumerate(statements):
            state = states[ix_statement]
            if state is None:
                continue
            if 'expr' in statement and 'name' in statement['expr']:
                state |= _slot_bit(cx.slots[statement['expr']['name']])

            # Merge the statement's output state into the next statements' input states
            for ix_next in _statement_nexts(statement, ix_statement, jump_targets):
                state_next = states[ix_next]
                state_merged = state if state_next is None else state & state_next
                if state_merged != state_next:
                    states[ix_next] = state_merged
                    changed = True
    return states


# Compute the counter variables - the local variables that are only assigned an integer literal or their own value plus or
# minus an integer literal, and so are always integral floats. A counter variable is also kept as a Python integer, which
# is a much faster array index. Returns the map of counter variable name to true if it is never negative.
def _compile_counters(cx, statements, defined_states):
    counters = {}
    for ix_statement, statement in enumerate(statements):
        name = statement['expr'].get('name') if 'expr' in statement else None
        if name is None or defined_states[ix_statement] is None or counters.get(name, True) is None:
            continue
        expr = _expr_ungroup(statement['expr']['expr'])
        value = _expr_counter_literal(expr)
        if value is None and 'binary' in expr and expr['binary']['op'] in ('+', '-') and \
           _expr_ungroup(expr['binary']['left']) == {'variable': name} and defined_states[ix_statement] & _slot_bit(cx.slots[name]):
            value = _expr_counter_literal(expr['binary']['right'])
            if value is not None and expr['binary']['op'] == '-':
                value = -value
        counters[name] = counters.get(name, True) and value >= 0 if value is not None and cx.slots[name][1] == 'l' else None
    return {name: positive for name, positive in counters.items() if positive is not None}


# The maximum value of a counter variable when a loop is entered - far less than the integers that a float cannot represent
_COUNTER_MAX = 1 << 52


# Get a counter variable's integer literal value - returns None if the expression is not one
def _expr_counter_literal(expr):
    expr = _expr_ungroup(expr)
    if 'unary' in expr and expr['unary']['op'] == '-':
        value = _expr_counter_literal(expr['unary']['expr'])
        return -value if value is not None else None
    number = expr.get('number')
    return number if isinstance(number, float) and number.is_integer() and abs(number) <= 1000000 else None


# Allocate a temporary variable
def _temp_alloc(cx):
    cx.temp_count += 1
    return f'ƒt{cx.temp_count}'


# Compile an expression that is used more than once, or before another expression is evaluated - a simple expression
# is used as-is, any other is assigned to a temporary variable
def _compile_operand(cx, expr):
    return _code_operand(cx, _compile_expr(cx, expr))


# Get an expression's compiled code as an operand
def _code_operand(cx, result):
    if result.s:
        return result
    temp = _temp_alloc(cx)
    cx.lines.append(f'{temp} = {result.c}')
    return _Code(temp, result.t, True)


# Compile an expression that is evaluated conditionally - returns its code and its statements
def _compile_block(cx, compile_fn, *args):
    lines = cx.lines
    cx.lines = []
    result = compile_fn(cx, *args)
    block_lines = cx.lines
    cx.lines = lines
    return result, block_lines


# Append an "if" statement that assigns one of two values
def _append_if(cx, target, cond_code, true_block, false_block):
    lines = cx.lines
    lines.append(f'if {cond_code}:')
    for ix_block, (code, block_lines) in enumerate((true_block, false_block)):
        if ix_block == 1:
            lines.append('else:')
        lines.extend(f' {line}' for line in block_lines)
        if code != target:
            lines.append(f' {target} = {code}')
        elif not block_lines:
            lines.append(' pass')


# Compile an expression. The result's code must be evaluated before any other code. If a target variable is
# provided, it may be assigned the expression's value, after every use of its current value - the result's
# code is then the target. An empty target means the expression's value is not used.
def _compile_expr(cx, expr, target=None):
    # Number
    if 'number' in expr:
        number = expr['number']
        if _rt_is_number(number) and math.isfinite(number):
            integer = str(int(number)) if number == int(number) else None
            return _Code(repr(number) if number >= 0 else f'({number!r})', 'float' if isinstance(number, float) else 'number', True, number,
                         None, integer, number >= 0)
        return _compile_const(cx, number)

    # String
    if 'string' in expr:
        string = expr['string']
        if isinstance(string, str):
            return _Code(ascii(string), 'string', True, string)
        return _compile_const(cx, string)

    # Variable
    if 'variable' in expr:
        variable = expr['variable']

        # Keywords
        if variable == 'null':
            return _Code('None', 'null', True)
        elif variable == 'false':
            return _Code('False', 'boolean', True, False)
        elif variable == 'true':
            return _Code('True', 'boolean', True, True)

        return _compile_variable(cx, variable)

    # Function
    if 'function' in expr:
        return _compile_call(cx, expr['function'], target)

    # Binary expression
    if 'binary' in expr:
        return _compile_fused(cx, expr, target) or _compile_binary(cx, expr['binary'], target)

    # Unary expression
    if 'unary' in expr:
        unary = expr['unary']
        unary_op = unary['op']
        if unary_op == '!':
            return _Code(f'(not {_compile_cond(cx, unary["expr"])})', 'boolean')
        value = _compile_operand(cx, unary['expr'])
        if unary_op == '-':
            if value.t in ('float', 'number') and value.lit is not None:
                return _compile_expr(cx, {'number': -value.lit})
            number_test = _expr_is_number(value)
            return _Code(f'(-{value.c})', value.t) if number_test is None else _Code(f'(-{value.c} if {number_test} else None)')
        return _Code(f'(~{value.c} if ƒtype({value.c}) is ƒint else ƒnot({value.c}))')

    # Expression group
    return _compile_expr(cx, expr['group'], target)


# Compile a variable value read
def _compile_variable(cx, variable):
    slot = cx.slots.get(variable) if cx.slots is not None else None
    if slot is None:
        return _Code(_compile_global_value(cx, variable))
    elif cx.defined & _slot_bit(slot):
        if variable in cx.counters:
            return _Code(slot, 'float', True, None, None, f'ƒi{slot[2:]}', cx.counters[variable])
        return _Code(slot, None, True)
    cx.unassigned.add(slot)
    return _Code(f'({slot} if {slot} is not ƒU else {_compile_global_value(cx, variable)})')


# Compile a non-literal constant value
def _compile_const(cx, value):
    cx.consts.append(value)
    return _Code(f'ƒC[{len(cx.consts) - 1}]', None, True)


# Compile a global variable's name - a name that is not a Python name is a globals dict item
def _compile_global_name(cx, name):
    if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', name) and not keyword.iskeyword(name) and name != '__debug__':
        cx.global_names.add(name)
        return name
    return f'ƒg[{ascii(name)}]'


# Compile a global variable value read
def _compile_global_value(cx, name):
    code = _compile_global_name(cx, name)
    return code if code == name else f'ƒg.get({ascii(name)})'


# The number-fusable binary operators and the comparison operators
_FUSED_OPS = ('+', '-', '*', '/', '%')
_COMPARE_OPS = ('<', '<=', '>', '>=', '==', '!=')


# Unwrap an expression's groups
def _expr_ungroup(expr):
    while 'group' in expr:
        expr = expr['group']
    return expr


# Is an expression number-fusable? A fused expression computes numbers with Python operators and tests once that the
# result is finite - if it is not, or if an operand is not a number, the expression is evaluated an operator at a
# time. "+" is fused only if an operand is a number expression (it is otherwise likely a string concatenation).
def _is_fusable(expr):
    expr = _expr_ungroup(expr)
    if 'binary' in expr:
        binary = expr['binary']
        if binary['op'] == '+':
            return _is_number_hint(binary['left']) or _is_number_hint(binary['right'])
        return binary['op'] in _FUSED_OPS
    return False


# Is an expression statically a number?
def _is_number_hint(expr):
    expr = _expr_ungroup(expr)
    return _rt_is_number(expr['number']) if 'number' in expr else _is_fusable(expr)


# Count an expression's fusable operators
def _fused_count(expr):
    expr = _expr_ungroup(expr)
    return 1 + _fused_count(expr['binary']['left']) + _fused_count(expr['binary']['right']) if _is_fusable(expr) else 0


# Compile a binary expression as a fused expression - returns None if it is not one
def _compile_fused(cx, expr, target):
    binary = expr['binary']
    bin_op = binary['op']
    is_compare = bin_op in _COMPARE_OPS
    if not (_is_fusable(binary['left']) or _is_fusable(binary['right'])) if is_compare else _fused_count(expr) < 2:
        return None

    # Compile the fused expression
    operands = []
    guards = []
    if is_compare:
        left_code = _compile_fused_finite(cx, binary['left'], operands, guards)
        right_code = _compile_fused_finite(cx, binary['right'], operands, guards)
        value_code = f'{left_code} {bin_op} {right_code}'
    else:
        value_code = _compile_fused_finite(cx, expr, operands, guards)

    # Compile the operator-at-a-time code
    operands.reverse()
    generic, generic_lines = _compile_block(cx, _compile_fused_generic, expr, operands)
    if 'False' in guards:
        cx.lines.extend(generic_lines)
        return generic
    target = target or _temp_alloc(cx)
    _append_if(cx, target, ' and '.join(guards), (value_code, []), (generic.c, generic_lines))
    return _Code(target, 'boolean' if is_compare else None, True)


# Compile a fused expression's operator-at-a-time code from its operands' compiled code
def _compile_fused_generic(cx, expr, operands, is_root=True):
    expr = _expr_ungroup(expr)
    if not is_root and not _is_fusable(expr):
        return operands.pop()
    binary = expr['binary']
    left = _code_operand(cx, _compile_fused_generic(cx, binary['left'], operands, False))
    right = _code_operand(cx, _compile_fused_generic(cx, binary['right'], operands, False))
    return _compile_operator(binary['op'], left, right)


# Compile a fusable expression whose value must be finite
def _compile_fused_finite(cx, expr, operands, guards):
    code = _compile_fused_expr(cx, expr, operands, guards, True)
    if not _is_fusable(expr):
        return code
    temp = _temp_alloc(cx)
    guards.append(f'({temp} := {code}) - {temp} == 0.0')
    return temp


# Compile a fusable expression - returns the Python number expression code, which is valid if the guards are true. If
# the code's value is finite then so was every intermediate value. An operator has at least one float operand (Python's
# integers do not overflow) - an operand may be an integer if the other operand is statically a float.
def _compile_fused_expr(cx, expr, operands, guards, allow_int):
    expr = _expr_ungroup(expr)
    if not _is_fusable(expr):
        # Operand
        operand = _compile_operand(cx, expr)
        operands.append(operand)
        guard = _expr_is_number(operand) if allow_int else _expr_is_float(operand)
        if guard is not None and guard not in guards:
            guards.append(guard)
        return operand.c

    # A non-finite right operand of "/", or either operand of "%", can compute a finite result
    binary = expr['binary']
    bin_op = binary['op']
    left_fn = _compile_fused_finite if bin_op == '%' and _is_fusable(binary['left']) else None
    right_fn = _compile_fused_finite if bin_op in ('/', '%') and _is_fusable(binary['right']) else None
    left_code = left_fn(cx, binary['left'], operands, guards) if left_fn is not None else \
        _compile_fused_expr(cx, binary['left'], operands, guards, _is_fused_float(binary['right']))
    right_code = right_fn(cx, binary['right'], operands, guards) if right_fn is not None else \
        _compile_fused_expr(cx, binary['right'], operands, guards, _is_fused_float(binary['left']))
    if bin_op in ('/', '%'):
        guards.append(f'{right_code} != 0.0')
    if bin_op == '%':
        guards.append(f'{left_code} - {left_code} == 0.0')
        return f'(ƒfmod({left_code}, {right_code}) + 0.0)'
    return f'({left_code} {bin_op} {right_code})'


# Is a fused expression's operand statically a float?
def _is_fused_float(expr):
    expr = _expr_ungroup(expr)
    return isinstance(expr['number'], float) if 'number' in expr else _is_fusable(expr)


# Compile an expression as a Python condition expression
def _compile_cond(cx, expr):
    if 'group' in expr:
        return _compile_cond(cx, expr['group'])
    elif 'unary' in expr and expr['unary']['op'] == '!':
        return f'(not {_compile_cond(cx, expr["unary"]["expr"])})'
    elif 'binary' in expr and expr['binary']['op'] in ('&&', '||'):
        is_and = expr['binary']['op'] == '&&'
        left_code = _compile_cond(cx, expr['binary']['left'])
        right_code, right_lines = _compile_block(cx, _compile_cond, expr['binary']['right'])
        if not right_lines:
            return f'({left_code} {"and" if is_and else "or"} {right_code})'
        temp = _temp_alloc(cx)
        cx.lines.append(f'{temp} = {left_code}')
        cx.lines.append(f'if {temp}:' if is_and else f'if not {temp}:')
        cx.lines.extend(f' {line}' for line in right_lines)
        cx.lines.append(f' {temp} = {right_code}')
        return temp
    return _code_cond(cx, _compile_expr(cx, expr))


# Get an expression's compiled code as a condition
def _code_cond(cx, code):
    if code.cc is not None:
        return code.cc
    elif code.t is not None and code.t != 'object':
        return code.i if code.i is not None and code.lit is None else code.c
    name = code.c
    test_code = code.c
    if not code.s:
        name = _temp_alloc(cx)
        test_code = f'({name} := {code.c})'
    return f'({test_code} or {name} is not None and ƒtype({name}) not in ƒfalsy and ƒtb({name}))'


# The helper functions of the arithmetic and bitwise operators
_OP_FUNCS = {
    '+': 'ƒadd', '-': 'ƒsub', '*': 'ƒmul', '/': 'ƒdiv', '%': 'ƒmod', '**': 'ƒpow',
    '&': 'ƒand', '|': 'ƒor', '^': 'ƒxor', '<<': 'ƒshl', '>>': 'ƒshr'
}


# Compile a binary expression
def _compile_binary(cx, binary, target):
    bin_op = binary['op']

    # Short-circuiting binary operators
    if bin_op in ('&&', '||'):
        left = _compile_expr(cx, binary['left'])
        right, right_lines = _compile_block(cx, _compile_expr, binary['right'], target or None)
        if left.t == 'boolean' and not right_lines:
            return _Code(f'({left.c} {"and" if bin_op == "&&" else "or"} {right.c})', 'boolean' if right.t == 'boolean' else None)
        left = _code_operand(cx, left)
        blocks = ((right, right_lines), (left, []))
        (true_code, true_lines), (false_code, false_lines) = blocks if bin_op == '&&' else blocks[::-1]
        return _compile_if(cx, target, _code_cond(cx, left), true_code, true_lines, false_code, false_lines)

    # Non-short-circuiting binary operators
    return _compile_operator(bin_op, _compile_operand(cx, binary['left']), _compile_operand(cx, binary['right']))


# Compile an "if" expression from its values' compiled code
def _compile_if(cx, target, cond_code, true_code, true_lines, false_code, false_lines):
    type_ = true_code.t if true_code.t == false_code.t else None
    if not true_lines and not false_lines:
        return _Code(f'({true_code.c} if {cond_code} else {false_code.c})', type_)
    target = target or _temp_alloc(cx)
    _append_if(cx, target, cond_code, (true_code.c, true_lines), (false_code.c, false_lines))
    return _Code(target, type_, True)


# Compile a non-short-circuiting binary operator from its operands' compiled code
def _compile_operator(bin_op, left, right):
    lc = left.c
    rc = right.c

    # Comparison operators - a counter variable is compared as an integer
    if bin_op in _COMPARE_OPS:
        is_counter = _is_counter(left) or _is_counter(right)
        if is_counter:
            lc = left.i or lc
            rc = right.i or rc
        if bin_op in ('==', '!='):
            return _Code(_compile_equal(left, right, lc, rc, bin_op), 'boolean')
        number_test = _conds(_expr_is_number(left, is_counter), _expr_is_number(right, is_counter))
        code = f'({lc} {bin_op} {rc})'
        compare_code = f'(ƒvc({lc}, {rc}) {bin_op} 0)'
        return _Code(_code_if(number_test, code, compare_code), 'boolean')

    # Arithmetic operators - an integer operand is computed by the operator's function, unless the other is certainly a float
    func_code = f'{_OP_FUNCS[bin_op]}({lc}, {rc})'
    if bin_op in _FUSED_OPS:
        if bin_op in ('+', '-') and _is_counter(left) and right.i is not None:
            # A counter variable plus or minus an integer literal is an integral float
            return _Code(f'({lc} {bin_op} {rc})', 'float', True, None, None, f'({left.i} {bin_op} {_code_integer(right)})',
                         left.p and right.p and bin_op == '+')
        if bin_op == '+' and 'string' in (left.t, right.t):
            return _Code(_code_if(_conds(_expr_is_string(left), _expr_is_string(right)), f'({lc} + {rc})', func_code), 'string')
        left_test = _expr_is_number(left) if right.t == 'float' else _expr_is_float(left)
        right_test = _expr_is_number(right) if left.t == 'float' else _expr_is_float(right)
        zero_test = None
        if bin_op == '/':
            zero_test = f'{rc} != 0.0'
        elif bin_op == '%':
            zero_test = f'{lc} >= 0.0 and {rc} > 0.0'
        number_test = _conds(left_test, right_test, zero_test, f'(ƒx := {lc} {bin_op} {rc}) - ƒx == 0.0')
        return _Code(_code_if(number_test, 'ƒx', func_code))
    elif bin_op == '**':
        return _Code(func_code)

    # Bitwise operators - "&", "|", "^", "<<", and ">>"
    integer_test = _conds(*(_expr_is_type(arg, None, 'ƒint') for arg in (left, right) if arg.i is None))
    return _Code(_code_if(integer_test, f'({_code_integer(left)} {bin_op} {_code_integer(right)})', func_code))


# Get the code for a test's value
def _code_if(test_code, true_code, false_code):
    if test_code is None:
        return true_code
    return f'({true_code} if {test_code} else {false_code})' if test_code != 'False' else false_code


# Is an operand a counter variable (or one plus or minus an integer)?
def _is_counter(arg):
    return arg.i is not None and arg.lit is None


# Get an operand's integer code
def _code_integer(arg):
    if arg.i is None:
        return arg.c
    return arg.i if arg.p or arg.lit is None else f'({arg.i})'


# Compile an equality comparison
def _compile_equal(left, right, lc, rc, bin_op):
    is_op = 'is' if bin_op == '==' else 'is not'

    # Values of different static types are not equal
    number_types = ('float', 'number')
    if left.t is not None and right.t is not None and left.t != right.t and not (left.t in number_types and right.t in number_types):
        return str(bin_op == '!=')

    # A comparison to a null or boolean literal is an identity comparison
    if left.t == 'null' or right.t == 'null' or isinstance(left.lit, bool) or isinstance(right.lit, bool):
        return f'({lc} {is_op} {rc})'

    # A comparison to a string or number literal is a Python comparison - except that Python's booleans are numbers
    if left.lit is not None or right.lit is not None:
        lit, other, other_code = (left.lit, right, rc) if left.lit is not None else (right.lit, left, lc)
        if isinstance(lit, str) or lit not in (0, 1) or other.t is not None:
            return f'({lc} {bin_op} {rc})'
        elif bin_op == '==':
            return f'({lc} == {rc} and {other_code} is not {bool(lit)})'
        return f'({lc} != {rc} or {other_code} is {bool(lit)})'
    if left.t == 'float' or right.t == 'float':
        return _code_if(_conds(_expr_is_number(left, True), _expr_is_number(right, True)), f'({lc} {bin_op} {rc})', str(bin_op == '!='))
    return f'({lc} {bin_op} {rc} if (ƒx := ƒtype({lc})) is ƒtype({rc}) and (ƒx is ƒstr or ƒx is ƒfloat) else ƒvc({lc}, {rc}) {bin_op} 0)'


# Compile a function call expression
def _compile_call(cx, func, target):
    func_name = func['name']
    arg_exprs = func.get('args')

    # "if" built-in function?
    if func_name == 'if':
        args_length = len(arg_exprs) if arg_exprs is not None else 0
        cond_code = _compile_cond(cx, arg_exprs[0]) if args_length >= 1 else 'False'
        null_block = (_Code('None', 'null', True), [])
        true_block = _compile_block(cx, _compile_expr, arg_exprs[1], target or None) if args_length >= 2 else null_block
        false_block = _compile_block(cx, _compile_expr, arg_exprs[2], target or None) if args_length >= 3 else null_block
        return _compile_if(cx, target, cond_code, *true_block, *false_block)

    # Local function variable?
    lines = cx.lines
    site_code = f'ƒc, ƒz, {cx.ix_statement}, {ascii(func_name)}'
    func_code = _compile_global_value(cx, func_name)
    slot = cx.slots.get(func_name) if cx.slots is not None else None
    if slot is not None or arg_exprs is None:
        args_code = f'[{", ".join([_compile_operand(cx, arg_expr).c for arg_expr in arg_exprs])}]' if arg_exprs is not None else 'None'
        value_code = _compile_variable(cx, func_name).c
        return _Code(f'ƒcall({site_code}, {args_code}, {value_code})')
    args = [_compile_operand(cx, arg_expr) for arg_expr in arg_exprs]
    args_code = f'[{", ".join(arg.c for arg in args)}]'

    # Library function? The call is passed the pending statement count, in case the function is not the library's when
    # the call executes.
    if _is_library_call(cx, func):
        template = _INTRINSIC_TEMPLATES.get(func_name)
        fast = template(args) if template is not None else None
        if fast is not None and fast['cond'] == 'False':
            fast = None
        pending_code = f', {cx.pending}' if cx.pending else ''
        if fast is None:
            return _Code(f'ƒlib({site_code}, {args_code}, {func_code}{pending_code})')

        # Intrinsic function - the library function call is the slow path. A counter variable that the fast path only uses
        # as an integer is only used as an integer.
        fast_code = f'{fast["cond"]} {fast["value"]} {fast.get("stmt")}'
        args_code = ', '.join(f'ƒfloat({arg.i})' if _is_counter(arg) and arg.c not in fast_code else arg.c for arg in args)
        call_code = f'ƒlib({site_code}, [{args_code}], {func_code}{pending_code})'
        test_code = _conds(f'{func_name} is ƒ{func_name}', fast['cond'])
        value_code = f'({fast["value"]} if {test_code} else {call_code})'
        if 'stmt' in fast:
            value = target if target is not None else _temp_alloc(cx)
            assign_code = f'{value} = ' if value else ''
            lines.append(f'if {test_code}:')
            lines.append(f' {fast["stmt"]}')
            if value:
                lines.append(f' {assign_code}{fast["value"]}')
            lines.append('else:')
            lines.append(f' {assign_code}{call_code}')
            return _Code(value or 'None', None, True)
        elif fast.get('throws'):
            value = target or _temp_alloc(cx)
            lines.append('try:')
            lines.append(f' {value} = {value_code}')
            lines.append('except ƒException:')
            lines.append(f' {value} = ƒerr({site_code})')
            return _Code(value, None, True)
        cond_code = f'({fast["value"]} if {test_code} else ƒtb({call_code}))' if fast.get('type') == 'boolean' else None
        return _Code(value_code, None, False, None, cond_code)

    # Script function? The function's current global value determines the call's form - undefined is assumed to be a
    # script function that is not yet defined
    func_value = cx.globals.get(func_name)
    if func_value is None or isinstance(func_value, ScriptFunction):
        function = func_value.state.function if func_value is not None else {'args': args}
        func_args = function.get('args') or ()
        arg_count = len(func_args)
        direct_args = [arg.c for arg in args[:arg_count]]
        direct_args.extend(['None'] * (arg_count - len(direct_args)))
        last_arg_array = bool(arg_count and function.get('lastArgArray'))
        if last_arg_array:
            direct_args[-1] = f'[{", ".join(arg.c for arg in args[arg_count - 1:])}]'
        value = target or _temp_alloc(cx)
        lines.append(f'ƒf = {func_code}')
        lines.append(f'if ƒtype(ƒf) is {_direct_class(arg_count, last_arg_array)}:')
        lines.append(' try:')
        lines.append(f'  {value} = ƒf.direct(ƒc{"".join(f", {arg}" for arg in direct_args)})')
        lines.append(' except ƒException:')
        lines.append(f'  {value} = ƒerr({site_code})')
        lines.append('else:')
        lines.append(f' {value} = ƒcall({site_code}, {args_code}, ƒf)')
        return _Code(value, None, True)

    # Other function
    return _Code(f'ƒcall({site_code}, {args_code}, {func_code})')
