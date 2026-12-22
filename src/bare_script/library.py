# Licensed under the MIT License
# https://github.com/craigahobbs/bare-script-py/blob/main/LICENSE

"""
The BareScript library
"""

import datetime
import functools
import importlib
import json
import math
import random
import re
import sys

from .value import R_NUMBER_CLEANUP, ValueArgsError, value_args_model, value_args_validate, \
    value_boolean, value_compare, value_is, value_json, value_normalize_datetime, value_parse_datetime, \
    value_parse_integer, value_parse_number, value_round_number, value_string, value_type


#
# Array functions
#


# $function: arrayCopy
# $group: array
# $doc: Create a copy of an array
# $arg array: The array to copy
# $return: The array copy
def _array_copy(args, unused_options):
    array, = value_args_validate(_ARRAY_COPY_ARGS, args)
    return list(array)

_ARRAY_COPY_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'}
])


# $function: arrayDelete
# $group: array
# $doc: Delete an array element
# $arg array: The array
# $arg index: The index of the element to delete
def _array_delete(args, unused_options):
    array, index = value_args_validate(_ARRAY_DELETE_ARGS, args)
    if index >= len(array):
        raise ValueArgsError('index', index)

    del array[index]

_ARRAY_DELETE_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'index', 'type': 'number', 'integer': True, 'gte': 0}
])


# $function: arrayExtend
# $group: array
# $doc: Extend one array with another
# $arg array: The array to extend
# $arg array2: The array to extend with
# $return: The extended array
def _array_extend(args, unused_options):
    array, array2 = value_args_validate(_ARRAY_EXTEND_ARGS, args)
    array.extend(array2)
    return array

_ARRAY_EXTEND_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'array2', 'type': 'array'}
])


# $function: arrayFlat
# $group: array
# $doc: Flatten an array hierarchy
# $arg array: The array to flatten
# $arg [depth = 10]: The maximum depth of the array hierarchy
# $return: The flattened array
def _array_flat(args, unused_options):
    array, depth = value_args_validate(_ARRAY_FLAT_ARGS, args)
    return list(_array_flat_helper(array, 0, depth))

def _array_flat_helper(array, depth, max_depth):
    if max_depth < depth:
        yield array
        return

    for item in array:
        if isinstance(item, list):
            yield from _array_flat_helper(item, depth + 1, max_depth)
        else:
            yield item

_ARRAY_FLAT_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'depth', 'type': 'number', 'integer': True, 'default': 10}
])


# $function: arrayGet
# $group: array
# $doc: Get an array element
# $arg array: The array
# $arg index: The array element's index
# $return: The array element
def _array_get(args, unused_options):
    array, index = value_args_validate(_ARRAY_GET_ARGS, args)
    if index >= len(array):
        raise ValueArgsError('index', index)

    return array[index]

_ARRAY_GET_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'index', 'type': 'number', 'integer': True, 'gte': 0}
])


# $function: arrayIndexOf
# $group: array
# $doc: Find the index of a value in an array. For example:
# $doc:
# $doc: ```bare-script
# $doc: ixValue = arrayIndexOf([5, -3, 7], -3)
# $doc: # ixValue is 1
# $doc:
# $doc: function isNegative(value):
# $doc:     return value < 0
# $doc: endfunction
# $doc: ixNegative = arrayIndexOf([5, -3, 7], isNegative)
# $doc: # ixNegative is 1
# $doc: ```
# $arg array: The array
# $arg value: The value to find in the array, or a match function, f(value) -> bool
# $arg [index = 0]: The index at which to start the search
# $return: The first index of the value in the array; -1 if not found
def _array_index_of(args, options):
    array, value, index = value_args_validate(_ARRAY_INDEX_OF_ARGS, args, -1)

    # Value function?
    if value_type(value) == 'function':
        for ix in range(index, len(array)):
            if value_boolean(value([array[ix]], options)):
                return ix
    elif isinstance(value, str):
        # A string is equal only to a string, so the native search is the value comparison
        try:
            return array.index(value, index)
        except ValueError:
            pass
    else:
        for ix in range(index, len(array)):
            if value_compare(array[ix], value) == 0:
                return ix

    return -1

_ARRAY_INDEX_OF_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'value'},
    {'name': 'index', 'type': 'number', 'default': 0, 'integer': True, 'gte': 0}
])


# $function: arrayJoin
# $group: array
# $doc: Join an array with a separator string
# $arg array: The array
# $arg separator: The separator string
# $return: The joined string
def _array_join(args, unused_options):
    array, separator = value_args_validate(_ARRAY_JOIN_ARGS, args)

    # Strings join natively
    if all(isinstance(value, str) for value in array):
        return separator.join(array)
    return separator.join(value_string(value) for value in array)

_ARRAY_JOIN_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'separator', 'type': 'string'}
])


# $function: arrayLastIndexOf
# $group: array
# $doc: Find the last index of a value in an array
# $arg array: The array
# $arg value: The value to find in the array, or a match function, f(value) -> bool
# $arg [index]: The index at which to start the search. The default is the end of the array.
# $return: The last index of the value in the array; -1 if not found
def _array_last_index_of(args, options):
    array, value, index = value_args_validate(_ARRAY_LAST_INDEX_OF_ARGS, args, -1)
    if index is None or index >= len(array):
        index = len(array) - 1

    # Value function?
    if value_type(value) == 'function':
        for ix in range(index, -1, -1):
            if value_boolean(value([array[ix]], options)):
                return ix
    else:
        for ix in range(index, -1, -1):
            if value_compare(array[ix], value) == 0:
                return ix

    return -1

_ARRAY_LAST_INDEX_OF_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'value'},
    {'name': 'index', 'type': 'number', 'nullable': True, 'integer': True, 'gte': 0}
])


# $function: arrayLength
# $group: array
# $doc: Get the length of an array
# $arg array: The array
# $return: The array's length; zero if not an array
def _array_length(args, unused_options):
    array, = value_args_validate(_ARRAY_LENGTH_ARGS, args, 0)
    return len(array)

_ARRAY_LENGTH_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'}
])


# $function: arrayNew
# $group: array
# $doc: Create a new array
# $arg values...: The new array's values
# $return: The new array
def _array_new(args, unused_options):
    return args


# $function: arrayNewSize
# $group: array
# $doc: Create a new array of a specific size
# $arg [size = 0]: The new array's size
# $arg [value = 0]: The value with which to fill the new array
# $return: The new array
def _array_new_size(args, unused_options):
    size, value = value_args_validate(_ARRAY_NEW_SIZE_ARGS, args)
    return list(value for _ in range(size))

_ARRAY_NEW_SIZE_ARGS = value_args_model([
    {'name': 'size', 'type': 'number', 'default': 0, 'integer': True, 'gte': 0},
    {'name': 'value', 'default': 0}
])


# $function: arrayPop
# $group: array
# $doc: Remove the last element of the array and return it
# $arg array: The array
# $return: The last element of the array; null if the array is empty
def _array_pop(args, unused_options):
    array, = value_args_validate(_ARRAY_POP_ARGS, args)
    if len(array) == 0:
        raise ValueArgsError('array', array)

    return array.pop()

_ARRAY_POP_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'}
])


# $function: arrayPush
# $group: array
# $doc: Add one or more values to the end of the array
# $arg array: The array
# $arg values...: The values to add to the end of the array
# $return: The array
def _array_push(args, unused_options):
    array, values = value_args_validate(_ARRAY_PUSH_ARGS, args)
    array.extend(values)
    return array

_ARRAY_PUSH_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'values', 'lastArgArray': True}
])


# $function: arrayReverse
# $group: array
# $doc: Reverse an array in place
# $arg array: The array
# $return: The reversed array
def _array_reverse(args, unused_options):
    array, = value_args_validate(_ARRAY_REVERSE_ARGS, args)
    array.reverse()
    return array

_ARRAY_REVERSE_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'}
])


# $function: arraySet
# $group: array
# $doc: Set an array element value
# $arg array: The array
# $arg index: The index of the element to set
# $arg value: The value to set
# $return: The value
def _array_set(args, unused_options):
    array, index, value = value_args_validate(_ARRAY_SET_ARGS, args)
    if index >= len(array):
        raise ValueArgsError('index', index)

    array[index] = value
    return value

_ARRAY_SET_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'index', 'type': 'number', 'integer': True, 'gte': 0},
    {'name': 'value'}
])


# $function: arrayShift
# $group: array
# $doc: Remove the first element of the array and return it
# $arg array: The array
# $return: The first element of the array; null if the array is empty
def _array_shift(args, unused_options):
    array, = value_args_validate(_ARRAY_SHIFT_ARGS, args)
    if len(array) == 0:
        raise ValueArgsError('array', array)

    result = array[0]
    del array[0]
    return result

_ARRAY_SHIFT_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'}
])


# $function: arraySlice
# $group: array
# $doc: Copy a portion of an array. For example:
# $doc:
# $doc: ```bare-script
# $doc: numbers = [1, 2, 3, 4, 5]
# $doc: middle = arraySlice(numbers, 1, 3)
# $doc: # middle is [2, 3]
# $doc:
# $doc: rest = arraySlice(numbers, 2)
# $doc: # rest is [3, 4, 5]
# $doc: ```
# $arg array: The array
# $arg [start = 0]: The start index of the slice. Negative indexes are invalid.
# $arg [end]: The end index of the slice. The default is the end of the array.
# $return: The new array slice
def _array_slice(args, unused_options):
    array, start, end = value_args_validate(_ARRAY_SLICE_ARGS, args)
    if end is None:
        end = len(array)
    if start > len(array):
        raise ValueArgsError('start', start)
    if end > len(array):
        raise ValueArgsError('end', end)

    return array[start:end]

_ARRAY_SLICE_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'start', 'type': 'number', 'default': 0, 'integer': True, 'gte': 0},
    {'name': 'end', 'type': 'number', 'nullable': True, 'integer': True, 'gte': 0}
])


# $function: arraySort
# $group: array
# $doc: Sort an array in place. For example:
# $doc:
# $doc: ```bare-script
# $doc: numbers = [3, 1, 4]
# $doc: arraySort(numbers)
# $doc: # numbers is [1, 3, 4]
# $doc:
# $doc: function compareDesc(a, b):
# $doc:     return b - a
# $doc: endfunction
# $doc: arraySort(numbers, compareDesc)
# $doc: # numbers is [4, 3, 1]
# $doc: ```
# $arg array: The array
# $arg [compareFn = null]: The comparison function, f(a, b) -> number -
# $arg compareFn: negative if "a" sorts first, positive if "b" sorts first, zero if equal
# $return: The sorted array
def _array_sort(args, options):
    array, compare_fn = value_args_validate(_ARRAY_SORT_ARGS, args)
    if compare_fn is None:
        array.sort(key=functools.cmp_to_key(value_compare))
    else:
        array.sort(key=functools.cmp_to_key(lambda v1, v2: compare_fn([v1, v2], options)))
    return array

_ARRAY_SORT_ARGS = value_args_model([
    {'name': 'array', 'type': 'array'},
    {'name': 'compareFn', 'type': 'function', 'nullable': True}
])


#
# BareScript functions
#


# $function: barescriptEvaluateExpression
# $group: barescript
# $doc: Evaluate a [BareScript expression model](../model/#var.vName='Expression')
# $arg expr: The [BareScript expression model](../model/#var.vName='Expression')
# $arg [locals = null]: The local variables object
# $arg [builtins = true]: If true, include the [built-in expression functions](expression.html)
# $return: The expression result
def _barescript_evaluate_expression(args, options):
    # pylint: disable-next=global-statement
    global _EVALUATE_EXPRESSION
    expr, locals_, builtins = value_args_validate(_BARESCRIPT_EVALUATE_EXPRESSION_ARGS, args)

    # Import the package's runtime-selected evaluate_expression on first use - the library and runtime modules
    # form an import cycle, so it cannot be imported at module load
    if _EVALUATE_EXPRESSION is None:
        _EVALUATE_EXPRESSION = importlib.import_module('bare_script').evaluate_expression
    return _EVALUATE_EXPRESSION(expr, options, locals_, builtins)

_BARESCRIPT_EVALUATE_EXPRESSION_ARGS = value_args_model([
    {'name': 'expr', 'type': 'object'},
    {'name': 'locals', 'type': 'object', 'nullable': True},
    {'name': 'builtins', 'type': 'boolean', 'default': True}
])

_EVALUATE_EXPRESSION = None


#
# Datetime functions
#


# $function: datetimeDay
# $group: datetime
# $doc: Get the day of the month of a datetime
# $arg datetime: The datetime
# $return: The day of the month
def _datetime_day(args, unused_options):
    datetime_, = value_args_validate(_DATETIME_DAY_ARGS, args)
    return value_normalize_datetime(datetime_).day

_DATETIME_DAY_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'}
])


# $function: datetimeHour
# $group: datetime
# $doc: Get the hour of a datetime
# $arg datetime: The datetime
# $return: The hour
def _datetime_hour(args, unused_options):
    datetime_, = value_args_validate(_DATETIME_HOUR_ARGS, args)
    return value_normalize_datetime(datetime_).hour

_DATETIME_HOUR_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'}
])


# $function: datetimeISOFormat
# $group: datetime
# $doc: Format the datetime as an ISO date/time string. For example:
# $doc:
# $doc: ```bare-script
# $doc: d = datetimeNew(2026, 8, 6, 7, 30)
# $doc: date = datetimeISOFormat(d, true)
# $doc: # date is '2026-08-06'
# $doc: ```
# $arg datetime: The datetime
# $arg [isDate = false]: If true, format the datetime as an ISO date
# $return: The formatted datetime string
def _datetime_iso_format(args, unused_options):
    datetime_arg, is_date = value_args_validate(_DATETIMEISO_FORMAT_ARGS, args)

    datetime_ = value_normalize_datetime(datetime_arg)
    if is_date:
        return datetime.date(datetime_.year, datetime_.month, datetime_.day).isoformat()

    return value_string(datetime_)

_DATETIMEISO_FORMAT_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'},
    {'name': 'isDate', 'type': 'boolean', 'default': False}
])


# $function: datetimeISOParse
# $group: datetime
# $doc: Parse an ISO date/time string. For example:
# $doc:
# $doc: ```bare-script
# $doc: d = datetimeISOParse('2026-08-06T07:30:00Z')
# $doc: year = datetimeYear(d)
# $doc: ```
# $arg string: The ISO date/time string
# $return: The datetime, or null if parsing fails
def _datetime_iso_parse(args, unused_options):
    string, = value_args_validate(_DATETIMEISO_PARSE_ARGS, args)
    return value_parse_datetime(string)

_DATETIMEISO_PARSE_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


# $function: datetimeMillisecond
# $group: datetime
# $doc: Get the millisecond of a datetime
# $arg datetime: The datetime
# $return: The millisecond
def _datetime_millisecond(args, unused_options):
    datetime_, = value_args_validate(_DATETIME_MILLISECOND_ARGS, args)
    return int(value_round_number(value_normalize_datetime(datetime_).microsecond / 1000, 0))

_DATETIME_MILLISECOND_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'}
])


# $function: datetimeMinute
# $group: datetime
# $doc: Get the minute of a datetime
# $arg datetime: The datetime
# $return: The minute
def _datetime_minute(args, unused_options):
    datetime_, = value_args_validate(_DATETIME_MINUTE_ARGS, args)
    return value_normalize_datetime(datetime_).minute

_DATETIME_MINUTE_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'}
])


# $function: datetimeMonth
# $group: datetime
# $doc: Get the month (1-12) of a datetime
# $arg datetime: The datetime
# $return: The month
def _datetime_month(args, unused_options):
    datetime_, = value_args_validate(_DATETIME_MONTH_ARGS, args)
    return value_normalize_datetime(datetime_).month

_DATETIME_MONTH_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'}
])


# $function: datetimeNew
# $group: datetime
# $doc: Create a new datetime
# $arg year: The full year
# $arg month: The month (1-12)
# $arg day: The day of the month
# $arg [hour = 0]: The hour (0-23)
# $arg [minute = 0]: The minute
# $arg [second = 0]: The second
# $arg [millisecond = 0]: The millisecond
# $return: The new datetime
def _datetime_new(args, unused_options):
    year, month, day, hour, minute, second, millisecond = value_args_validate(_DATETIME_NEW_ARGS, args)

    # Roll the month into the year, then add the remaining components as a duration - out-of-range
    # components roll over as they do for the JavaScript Date constructor
    extra_years, month = divmod(month - 1, 12)
    return datetime.datetime(year + extra_years, month + 1, 1) + \
        datetime.timedelta(days=day - 1, hours=hour, minutes=minute, seconds=second, milliseconds=millisecond)

_DATETIME_NEW_ARGS = value_args_model([
    {'name': 'year', 'type': 'number', 'integer': True, 'gte': 100},
    {'name': 'month', 'type': 'number', 'integer': True},
    {'name': 'day', 'type': 'number', 'integer': True, 'gte': -10000, 'lte': 10000},
    {'name': 'hour', 'type': 'number', 'default': 0, 'integer': True},
    {'name': 'minute', 'type': 'number', 'default': 0, 'integer': True},
    {'name': 'second', 'type': 'number', 'default': 0, 'integer': True},
    {'name': 'millisecond', 'type': 'number', 'default': 0, 'integer': True}
])


# $function: datetimeNow
# $group: datetime
# $doc: Get the current datetime
# $return: The current datetime
def _datetime_now(unused_args, unused_options):
    return datetime.datetime.now()


# $function: datetimeSecond
# $group: datetime
# $doc: Get the second of a datetime
# $arg datetime: The datetime
# $return: The second
def _datetime_second(args, unused_options):
    datetime_, = value_args_validate(_DATETIME_SECOND_ARGS, args)
    return value_normalize_datetime(datetime_).second

_DATETIME_SECOND_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'}
])


# $function: datetimeToday
# $group: datetime
# $doc: Get today's date - the current datetime at midnight, local time
# $return: Today's datetime
def _datetime_today(unused_args, unused_options):
    today = datetime.date.today()
    return datetime.datetime(today.year, today.month, today.day)


# $function: datetimeYear
# $group: datetime
# $doc: Get the full year of a datetime
# $arg datetime: The datetime
# $return: The full year
def _datetime_year(args, unused_options):
    datetime_, = value_args_validate(_DATETIME_YEAR_ARGS, args)
    return value_normalize_datetime(datetime_).year

_DATETIME_YEAR_ARGS = value_args_model([
    {'name': 'datetime', 'type': 'datetime'}
])


#
# JSON functions
#


# $function: jsonParse
# $group: json
# $doc: Convert a JSON string to an object
# $arg string: The JSON string
# $return: The object
def _json_parse(args, unused_options):
    string, = value_args_validate(_JSON_PARSE_ARGS, args)
    return _JSON_DECODER.decode(string)

_JSON_PARSE_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


# A number past the double range is null, the value jsonStringify writes for a non-finite number,
# and the non-finite constants Python's decoder accepts - "NaN", "Infinity", "-Infinity" - are invalid
def _json_parse_float(text):
    value = float(text)
    return value if math.isfinite(value) else None

def _json_parse_int(text):
    value = int(text)
    return value if -sys.float_info.max <= value <= sys.float_info.max else None

def _json_parse_constant(text):
    raise ValueError(f'"{text}" is not valid JSON')


# The decoder, built once - json.loads builds one per call when it is given a hook
_JSON_DECODER = json.JSONDecoder(parse_float=_json_parse_float, parse_int=_json_parse_int, parse_constant=_json_parse_constant)


# $function: jsonStringify
# $group: json
# $doc: Convert an object to a JSON string. Object keys are serialized in sorted order. For example:
# $doc:
# $doc: ```bare-script
# $doc: json = jsonStringify({'b': 2, 'a': 1})
# $doc: # json is '{"a":1,"b":2}'
# $doc:
# $doc: pretty = jsonStringify({'a': 1}, 4)
# $doc: # pretty is '{\n    "a": 1\n}'
# $doc: ```
# $arg value: The object
# $arg [indent = null]: The indentation number
# $return: The JSON string
def _json_stringify(args, unused_options):
    value, indent = value_args_validate(_JSON_STRINGIFY_ARGS, args)
    return value_json(value, indent)

_JSON_STRINGIFY_ARGS = value_args_model([
    {'name': 'value'},
    {'name': 'indent', 'type': 'number', 'nullable': True, 'integer': True, 'gte': 1}
])


#
# Math functions
#


# $function: mathAbs
# $group: math
# $doc: Compute the absolute value of a number
# $arg x: The number
# $return: The absolute value of the number
def _math_abs(args, unused_options):
    x, = value_args_validate(_MATH_ABS_ARGS, args)
    return abs(x)

_MATH_ABS_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


# $function: mathAcos
# $group: math
# $doc: Compute the arccosine, in radians, of a number
# $arg x: The number, -1 to 1
# $return: The arccosine, in radians, of the number
def _math_acos(args, unused_options):
    x, = value_args_validate(_MATH_ACOS_ARGS, args)
    return math.acos(x)

_MATH_ACOS_ARGS = value_args_model([
    {'name': 'x', 'type': 'number', 'gte': -1, 'lte': 1}
])


# $function: mathAsin
# $group: math
# $doc: Compute the arcsine, in radians, of a number
# $arg x: The number, -1 to 1
# $return: The arcsine, in radians, of the number
def _math_asin(args, unused_options):
    x, = value_args_validate(_MATH_ASIN_ARGS, args)
    return math.asin(x)

_MATH_ASIN_ARGS = value_args_model([
    {'name': 'x', 'type': 'number', 'gte': -1, 'lte': 1}
])


# $function: mathAtan
# $group: math
# $doc: Compute the arctangent, in radians, of a number
# $arg x: The number
# $return: The arctangent, in radians, of the number
def _math_atan(args, unused_options):
    x, = value_args_validate(_MATH_ATAN_ARGS, args)
    return math.atan(x)

_MATH_ATAN_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


# $function: mathAtan2
# $group: math
# $doc: Compute the angle, in radians, between (0, 0) and a point
# $arg y: The Y-coordinate of the point
# $arg x: The X-coordinate of the point
# $return: The angle, in radians
def _math_atan2(args, unused_options):
    y, x = value_args_validate(_MATH_ATAN2_ARGS, args)
    return math.atan2(y, x)

_MATH_ATAN2_ARGS = value_args_model([
    {'name': 'y', 'type': 'number'},
    {'name': 'x', 'type': 'number'}
])


# $function: mathCeil
# $group: math
# $doc: Compute the ceiling of a number (round up to the next highest integer)
# $arg x: The number
# $return: The ceiling of the number
def _math_ceil(args, unused_options):
    x, = value_args_validate(_MATH_CEIL_ARGS, args)
    return math.ceil(x)

_MATH_CEIL_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


# $function: mathCos
# $group: math
# $doc: Compute the cosine of an angle, in radians
# $arg x: The angle, in radians
# $return: The cosine of the angle
def _math_cos(args, unused_options):
    x, = value_args_validate(_MATH_COS_ARGS, args)
    return math.cos(x)

_MATH_COS_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


# $function: mathE
# $group: math
# $doc: Return Euler's number
# $return: Euler's number
def _math_e(unused_args, unused_options):
    return math.e


# $function: mathFloor
# $group: math
# $doc: Compute the floor of a number (round down to the next lowest integer)
# $arg x: The number
# $return: The floor of the number
def _math_floor(args, unused_options):
    x, = value_args_validate(_MATH_FLOOR_ARGS, args)
    return math.floor(x)

_MATH_FLOOR_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


# $function: mathLn
# $group: math
# $doc: Compute the natural logarithm (base e) of a number
# $arg x: The number, greater than 0
# $return: The natural logarithm of the number
def _math_ln(args, unused_options):
    x, = value_args_validate(_MATH_LN_ARGS, args)
    return math.log(x)

_MATH_LN_ARGS = value_args_model([
    {'name': 'x', 'type': 'number', 'gt': 0}
])


# $function: mathLog
# $group: math
# $doc: Compute the logarithm of a number
# $arg x: The number, greater than 0
# $arg [base = 10]: The logarithm base, greater than 0 and not 1
# $return: The logarithm of the number
def _math_log(args, unused_options):
    x, base = value_args_validate(_MATH_LOG_ARGS, args)
    if base == 1:
        raise ValueArgsError('base', base)

    return math.log(x, base)

_MATH_LOG_ARGS = value_args_model([
    {'name': 'x', 'type': 'number', 'gt': 0},
    {'name': 'base', 'type': 'number', 'default': 10, 'gt': 0}
])


# $function: mathMax
# $group: math
# $doc: Compute the maximum value
# $arg values...: The values
# $return: The maximum value
def _math_max(values, unused_options):
    result = None
    is_first = True
    for value in values:
        if is_first:
            result = value
            is_first = False
        elif value_compare(value, result) > 0:
            result = value
    return result


# $function: mathMin
# $group: math
# $doc: Compute the minimum value
# $arg values...: The values
# $return: The minimum value
def _math_min(values, unused_options):
    result = None
    is_first = True
    for value in values:
        if is_first:
            result = value
            is_first = False
        elif value_compare(value, result) < 0:
            result = value
    return result


# $function: mathPi
# $group: math
# $doc: Return the number pi
# $return: The number pi
def _math_pi(unused_args, unused_options):
    return math.pi


# $function: mathRandom
# $group: math
# $doc: Compute a random number between 0 and 1, inclusive
# $return: A random number
def _math_random(unused_args, unused_options):
    return random.random()


# $function: mathRound
# $group: math
# $doc: Round a number to a certain number of decimal places
# $arg x: The number
# $arg [digits = 0]: The number of decimal digits to round to
# $return: The rounded number
def _math_round(args, unused_options):
    x, digits = value_args_validate(_MATH_ROUND_ARGS, args)
    return value_round_number(x, digits)

_MATH_ROUND_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'},
    {'name': 'digits', 'type': 'number', 'default': 0, 'integer': True, 'gte': 0}
])


# $function: mathSign
# $group: math
# $doc: Compute the sign of a number
# $arg x: The number
# $return: -1 for a negative number, 1 for a positive number, and 0 for zero
def _math_sign(args, unused_options):
    x, = value_args_validate(_MATH_SIGN_ARGS, args)
    return -1 if x < 0 else (0 if x == 0 else 1)

_MATH_SIGN_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


# $function: mathSin
# $group: math
# $doc: Compute the sine of an angle, in radians
# $arg x: The angle, in radians
# $return: The sine of the angle
def _math_sin(args, unused_options):
    x, = value_args_validate(_MATH_SIN_ARGS, args)
    return math.sin(x)

_MATH_SIN_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


# $function: mathSqrt
# $group: math
# $doc: Compute the square root of a number
# $arg x: The number, 0 or greater
# $return: The square root of the number
def _math_sqrt(args, unused_options):
    x, = value_args_validate(_MATH_SQRT_ARGS, args)
    return math.sqrt(x)

_MATH_SQRT_ARGS = value_args_model([
    {'name': 'x', 'type': 'number', 'gte': 0}
])


# $function: mathTan
# $group: math
# $doc: Compute the tangent of an angle, in radians
# $arg x: The angle, in radians
# $return: The tangent of the angle
def _math_tan(args, unused_options):
    x, = value_args_validate(_MATH_TAN_ARGS, args)
    return math.tan(x)

_MATH_TAN_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'}
])


#
# Number functions
#


# $function: numberParseFloat
# $group: number
# $doc: Parse a string as a floating point number
# $arg string: The string
# $return: The number
def _number_parse_float(args, unused_options):
    string, = value_args_validate(_NUMBER_PARSE_FLOAT_ARGS, args)
    return value_parse_number(string)

_NUMBER_PARSE_FLOAT_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


# $function: numberParseInt
# $group: number
# $doc: Parse a string as an integer
# $arg string: The string
# $arg [radix = 10]: The number base
# $return: The integer
def _number_parse_int(args, unused_options):
    string, radix = value_args_validate(_NUMBER_PARSE_INT_ARGS, args)
    return value_parse_integer(string, radix)

_NUMBER_PARSE_INT_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'radix', 'type': 'number', 'default': 10, 'integer': True, 'gte': 2, 'lte': 36}
])


# $function: numberToFixed
# $group: number
# $doc: Format a number using fixed-point notation
# $arg x: The number
# $arg [digits = 2]: The number of digits to appear after the decimal point
# $arg [trim = false]: If true, trim trailing zeroes and decimal point
# $return: The fixed-point notation string
def _number_to_fixed(args, unused_options):
    x, digits, trim = value_args_validate(_NUMBER_TO_FIXED_ARGS, args)
    rounded = value_round_number(x, digits)
    if rounded is None:
        return None
    result = f'{rounded:.{digits}f}'
    if trim:
        return R_NUMBER_CLEANUP.sub('', result)
    return result

_NUMBER_TO_FIXED_ARGS = value_args_model([
    {'name': 'x', 'type': 'number'},
    {'name': 'digits', 'type': 'number', 'default': 2, 'integer': True, 'gte': 0},
    {'name': 'trim', 'type': 'boolean', 'default': False}
])


# $function: numberToString
# $group: number
# $doc: Convert an integer to a string
# $arg x: The integer
# $arg [radix = 10]: The number base
# $return: The integer as a string of the given base
def _number_to_string(args, unused_options):
    x, radix = value_args_validate(_NUMBER_TO_STRING_ARGS, args)
    if not x:
        return '0'
    digits = []
    while x:
        digits.append(_NUMBER_TO_STRING_DIGITS[x % radix])
        x = x // radix
    digits.reverse()
    return ''.join(digits)

_NUMBER_TO_STRING_ARGS = value_args_model([
    {'name': 'x', 'type': 'number', 'integer': True, 'gte': 0},
    {'name': 'radix', 'type': 'number', 'default': 10, 'integer': True, 'gte': 2, 'lte': 36}
])

_NUMBER_TO_STRING_DIGITS = '0123456789abcdefghijklmnopqrstuvwxyz'


#
# Object functions
#


# $function: objectAssign
# $group: object
# $doc: Assign the keys/values of one object to another. For example:
# $doc:
# $doc: ```bare-script
# $doc: person = {'name': 'Alice'}
# $doc: objectAssign(person, {'age': 30})
# $doc: # person is {'age': 30, 'name': 'Alice'}
# $doc: ```
# $arg object: The object to assign to
# $arg object2: The object to assign
# $return: The updated object
def _object_assign(args, unused_options):
    object_, object2 = value_args_validate(_OBJECT_ASSIGN_ARGS, args)
    object_.update(object2)
    return object_

_OBJECT_ASSIGN_ARGS = value_args_model([
    {'name': 'object', 'type': 'object'},
    {'name': 'object2', 'type': 'object'}
])


# $function: objectCopy
# $group: object
# $doc: Create a copy of an object
# $arg object: The object to copy
# $return: The object copy
def _object_copy(args, unused_options):
    object_, = value_args_validate(_OBJECT_COPY_ARGS, args)
    return dict(object_)

_OBJECT_COPY_ARGS = value_args_model([
    {'name': 'object', 'type': 'object'}
])


# $function: objectDelete
# $group: object
# $doc: Delete an object key
# $arg object: The object
# $arg key: The key to delete
def _object_delete(args, unused_options):
    object_, key = value_args_validate(_OBJECT_DELETE_ARGS, args)
    if key in object_:
        del object_[key]

_OBJECT_DELETE_ARGS = value_args_model([
    {'name': 'object', 'type': 'object'},
    {'name': 'key', 'type': 'string'}
])


# $function: objectGet
# $group: object
# $doc: Get an object key's value
# $arg object: The object
# $arg key: The key
# $arg [defaultValue = null]: The default value
# $return: The value, or the default value if the key does not exist
def _object_get(args, unused_options):
    default_value_arg = args[2] if len(args) >= 3 else None
    object_, key, default_value = value_args_validate(_OBJECT_GET_ARGS, args, default_value_arg)
    return object_.get(key, default_value)

_OBJECT_GET_ARGS = value_args_model([
    {'name': 'object', 'type': 'object'},
    {'name': 'key', 'type': 'string'},
    {'name': 'defaultValue'}
])


# $function: objectHas
# $group: object
# $doc: Test if an object contains a key
# $arg object: The object
# $arg key: The key
# $return: true if the object contains the key, false otherwise
def _object_has(args, unused_options):
    object_, key = value_args_validate(_OBJECT_HAS_ARGS, args, False)
    return key in object_

_OBJECT_HAS_ARGS = value_args_model([
    {'name': 'object', 'type': 'object'},
    {'name': 'key', 'type': 'string'}
])


# $function: objectKeys
# $group: object
# $doc: Get an object's keys
# $arg object: The object
# $return: The array of keys
def _object_keys(args, unused_options):
    object_, = value_args_validate(_OBJECT_KEYS_ARGS, args)
    return list(object_.keys())

_OBJECT_KEYS_ARGS = value_args_model([
    {'name': 'object', 'type': 'object'}
])


# $function: objectNew
# $group: object
# $doc: Create a new object
# $arg keyValues...: The object's initial key and value pairs
# $return: The new object
def _object_new(args, unused_options):
    object_ = {}
    for ix in range(0, len(args), 2):
        key = args[ix]
        value = args[ix + 1] if ix + 1 < len(args) else None
        if not isinstance(key, str):
            raise ValueArgsError('keyValues', key)
        object_[key] = value
    return object_


# $function: objectSet
# $group: object
# $doc: Set an object key's value
# $arg object: The object
# $arg key: The key
# $arg value: The value to set
# $return: The value to set
def _object_set(args, unused_options):
    object_, key, value = value_args_validate(_OBJECT_SET_ARGS, args)
    object_[key] = value
    return value

_OBJECT_SET_ARGS = value_args_model([
    {'name': 'object', 'type': 'object'},
    {'name': 'key', 'type': 'string'},
    {'name': 'value'}
])


#
# Regex functions
#


# $function: regexEscape
# $group: regex
# $doc: Escape a string for use in a regular expression
# $arg string: The string to escape
# $return: The escaped string
def _regex_escape(args, unused_options):
    string, = value_args_validate(_REGEX_ESCAPE_ARGS, args)
    return re.escape(string)

_REGEX_ESCAPE_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


# $function: regexMatch
# $group: regex
# $doc: Find the first match of a regular expression in a string. For example:
# $doc:
# $doc: ```bare-script
# $doc: match = regexMatch(regexNew('(?<year>[0-9]{4})-[0-9]{2}'), '2026-08-06')
# $doc: year = objectGet(objectGet(match, 'groups'), 'year')
# $doc: # year is '2026'
# $doc: ```
# $arg regex: The regular expression
# $arg string: The string
# $return: The match object, or null if no matches are found.
# $return: The match object contains the following members:
# $return: - **index** - the zero-based index of the match in the input string
# $return: - **input** - the input string
# $return: - **groups** - the matched groups. The "0" key is the full match text. Ordered (non-named) groups use keys "1", "2", and so on.
def _regex_match(args, unused_options):
    regex, string = value_args_validate(_REGEX_MATCH_ARGS, args)
    match = regex.search(string)
    return _regex_match_groups(match) if match is not None else None

_REGEX_MATCH_ARGS = value_args_model([
    {'name': 'regex', 'type': 'regex'},
    {'name': 'string', 'type': 'string'}
])


# $function: regexMatchAll
# $group: regex
# $doc: Find all matches of regular expression in a string. For example:
# $doc:
# $doc: ```bare-script
# $doc: keys = []
# $doc: for match in regexMatchAll(regexNew('([a-z]+)=([0-9]+)'), 'a=1, b=22'):
# $doc:     arrayPush(keys, objectGet(objectGet(match, 'groups'), '1'))
# $doc: endfor
# $doc: # keys is ['a', 'b']
# $doc: ```
# $arg regex: The regular expression
# $arg string: The string
# $return: The array of match objects (see the [regexMatch](#var.vGroup='regex'&regexmatch) function)
def _regex_match_all(args, unused_options):
    regex, string = value_args_validate(_REGEX_MATCH_ALL_ARGS, args)
    return [_regex_match_groups(match) for match in regex.finditer(string)]

_REGEX_MATCH_ALL_ARGS = value_args_model([
    {'name': 'regex', 'type': 'regex'},
    {'name': 'string', 'type': 'string'}
])


# Helper function to create a match model from a match object
def _regex_match_groups(match):
    groups = {'0': match[0]}
    regex = match.re
    if regex.groups:
        for ix_group, group_text in enumerate(match.groups(), 1):
            groups[str(ix_group)] = group_text
        if regex.groupindex:
            groups.update(match.groupdict())
    return {
        'index': match.start(),
        'input': match.string,
        'groups': groups
    }


# $function: regexNew
# $group: regex
# $doc: Create a regular expression
# pylint: disable-next=line-too-long
# $arg pattern: The [regular expression pattern string](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Regular_expressions#writing_a_regular_expression_pattern)
# $arg [flags = null]: The regular expression flags. The string may contain the following characters:
# $arg flags: - **i** - case-insensitive search
# $arg flags: - **m** - multi-line search - "^" and "$" matches next to newline characters
# $arg flags: - **s** - "." matches newline characters
# $return: The regular expression or null if the pattern is invalid
def _regex_new(args, unused_options):
    pattern, flags = value_args_validate(_REGEX_NEW_ARGS, args)

    # Translate JavaScript named group syntax to Python
    pattern = _R_REGEX_NEW_NAMED.sub(r'(?P<\1>', pattern)

    # Translate JavaScript backreference syntax to Python
    pattern = _R_REGEX_NEW_BACKREF.sub(r'(?P=\1)', pattern)

    # Translate JavaScript's end-of-input "$" to Python's "\Z" - Python's "$" also matches before a trailing newline
    if flags is None or 'm' not in flags:
        pattern = _R_REGEX_NEW_END.sub(lambda match: '\\Z' if match.group(0) == '$' else match.group(0), pattern)

    # Compute the flags mask
    flags_mask = 0
    if flags is not None:
        for flag in flags:
            if flag == 'i':
                flags_mask = flags_mask | re.I
            elif flag == 'm':
                flags_mask = flags_mask | re.M
            elif flag == 's':
                flags_mask = flags_mask | re.S
            else:
                return None

    return re.compile(pattern, flags_mask)

_REGEX_NEW_ARGS = value_args_model([
    {'name': 'pattern', 'type': 'string'},
    {'name': 'flags', 'type': 'string', 'nullable': True}
])


_R_REGEX_NEW_NAMED = re.compile(r'\(\?<(\w+)>')
_R_REGEX_NEW_BACKREF = re.compile(r'\\k<(\w+)>')
_R_REGEX_NEW_END = re.compile(r'\\.|\[(?:\\.|[^\]\\])*\]|\$', re.S)


# $function: regexReplace
# $group: regex
# $doc: Replace regular expression matches with a string. For example:
# $doc:
# $doc: ```bare-script
# $doc: result = regexReplace(regexNew('(\\w+) (\\w+)'), 'John Smith', '$2, $1')
# $doc: # result is 'Smith, John'
# $doc: ```
# $arg regex: The replacement regular expression
# $arg string: The string
# $arg substr: The replacement string. Use "$1", "$2", ... to insert numbered match groups.
# $return: The updated string
def _regex_replace(args, unused_options):
    return _regex_replace_valid(*value_args_validate(_REGEX_REPLACE_ARGS, args))


# The regexReplace function for valid arguments
def _regex_replace_valid(regex, string, substr):
    # Escape Python escapes
    substr = substr.replace('\\', '\\\\')

    # Un-escape Javascript escapes
    substr = substr.replace('$$', '$')

    # Translate JavaScript replacers to Python replacers
    substr = _R_REGEX_REPLACE_INDEX.sub(r'\\\1', substr)
    substr = _R_REGEX_REPLACE_NAMED.sub(r'\\g<\1>', substr)

    return regex.sub(substr, string)

_REGEX_REPLACE_ARGS = value_args_model([
    {'name': 'regex', 'type': 'regex'},
    {'name': 'string', 'type': 'string'},
    {'name': 'substr', 'type': 'string'}
])


_R_REGEX_REPLACE_INDEX = re.compile(r'\$([0-9]+)')
_R_REGEX_REPLACE_NAMED = re.compile(r'\$<(?P<name>[^>]+)>')


# $function: regexSplit
# $group: regex
# $doc: Split a string with a regular expression. For example:
# $doc:
# $doc: ```bare-script
# $doc: parts = regexSplit(regexNew('\\s*,\\s*'), 'a, b ,c')
# $doc: # parts is ['a', 'b', 'c']
# $doc: ```
# $arg regex: The regular expression
# $arg string: The string
# $return: The array of split parts
def _regex_split(args, unused_options):
    regex, string = value_args_validate(_REGEX_SPLIT_ARGS, args)
    return regex.split(string)

_REGEX_SPLIT_ARGS = value_args_model([
    {'name': 'regex', 'type': 'regex'},
    {'name': 'string', 'type': 'string'}
])


#
# String functions
#


# $function: stringCharAt
# $group: string
# $doc: Get the character of a string at an index
# $arg string: The string
# $arg index: The index of the character
# $return: The character string
def _string_char_at(args, unused_options):
    string, index = value_args_validate(_STRING_CHAR_AT_ARGS, args)
    if index >= len(string):
        raise ValueArgsError('index', index)

    return string[index]

_STRING_CHAR_AT_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'index', 'type': 'number', 'integer': True, 'gte': 0}
])


# $function: stringCharCodeAt
# $group: string
# $doc: Get a string index's character code
# $arg string: The string
# $arg index: The character index
# $return: The character code
def _string_char_code_at(args, unused_options):
    string, index = value_args_validate(_STRING_CHAR_CODE_AT_ARGS, args)
    if index >= len(string):
        raise ValueArgsError('index', index)

    return ord(string[index])

_STRING_CHAR_CODE_AT_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'index', 'type': 'number', 'integer': True, 'gte': 0}
])


# $function: stringDecode
# $group: string
# $doc: Decode a UTF-8 byte value array to a string
# $arg bytes: The UTF-8 byte array
# $return: The string, or null if the byte array is not valid UTF-8
def _string_decode(args, unused_options):
    bytes_, = value_args_validate(_STRING_DECODE_ARGS, args)
    try:
        return bytes(int(byte) for byte in bytes_).decode('utf-8')
    except (TypeError, ValueError):
        return None

_STRING_DECODE_ARGS = value_args_model([
    {'name': 'bytes', 'type': 'array'}
])


# $function: stringEncode
# $group: string
# $doc: Encode a string as a UTF-8 byte value array
# $arg string: The string
# $return: The UTF-8 byte array
def _string_encode(args, unused_options):
    string, = value_args_validate(_STRING_ENCODE_ARGS, args)
    return list(string_encode_utf8(string))

_STRING_ENCODE_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


def string_encode_utf8(string):
    """
    Encode a string as UTF-8 bytes - unpaired surrogates are encoded as the replacement character, as
    JavaScript does

    :param str string: The string
    :returns: The UTF-8 bytes
    :rtype: bytes
    """

    try:
        return string.encode('utf-8')
    except UnicodeEncodeError:
        return string.encode('utf-16', 'surrogatepass').decode('utf-16', 'replace').encode('utf-8')


# $function: stringEndsWith
# $group: string
# $doc: Determine if a string ends with a search string
# $arg string: The string
# $arg search: The search string
# $return: true if the string ends with the search string, false otherwise
def _string_ends_with(args, unused_options):
    string, search = value_args_validate(_STRING_ENDS_WITH_ARGS, args)
    return string.endswith(search)

_STRING_ENDS_WITH_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'search', 'type': 'string'}
])


# $function: stringFromCharCode
# $group: string
# $doc: Create a string of characters from character codes
# $arg charCodes...: The character codes
# $return: The string of characters
def _string_from_char_code(char_codes, unused_options):
    for code in char_codes:
        if value_type(code) != 'number' or int(code) != code or code < 0:
            raise ValueArgsError('charCodes', code)

    return ''.join(chr(int(code)) for code in char_codes)


# $function: stringIndexOf
# $group: string
# $doc: Find the first index of a search string in a string
# $arg string: The string
# $arg search: The search string
# $arg [index = 0]: The index at which to start the search
# $return: The first index of the search string; -1 if not found
def _string_index_of(args, unused_options):
    string, search, index = value_args_validate(_STRING_INDEX_OF_ARGS, args, -1)
    if index > len(string):
        raise ValueArgsError('index', index, -1)

    return string.find(search, index)

_STRING_INDEX_OF_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'search', 'type': 'string'},
    {'name': 'index', 'type': 'number', 'default': 0, 'integer': True, 'gte': 0}
])


# $function: stringLastIndexOf
# $group: string
# $doc: Find the last index of a search string in a string
# $arg string: The string
# $arg search: The search string
# $arg [index]: The index at which to start the search. The default is the end of the string.
# $return: The last index of the search string; -1 if not found
def _string_last_index_of(args, unused_options):
    string, search, index = value_args_validate(_STRING_LAST_INDEX_OF_ARGS, args, -1)
    index = index if index is not None else len(string) - 1
    if index > len(string):
        raise ValueArgsError('index', index, -1)

    return string.rfind(search, 0, index + len(search))

_STRING_LAST_INDEX_OF_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'search', 'type': 'string'},
    {'name': 'index', 'type': 'number', 'nullable': True, 'integer': True, 'gte': 0}
])


# $function: stringLength
# $group: string
# $doc: Get the length of a string
# $arg string: The string
# $return: The string's length; zero if not a string
def _string_length(args, unused_options):
    string, = value_args_validate(_STRING_LENGTH_ARGS, args, 0)
    return len(string)

_STRING_LENGTH_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


# $function: stringLower
# $group: string
# $doc: Convert a string to lower-case
# $arg string: The string
# $return: The lower-case string
def _string_lower(args, unused_options):
    string, = value_args_validate(_STRING_LOWER_ARGS, args)
    return string.lower()

_STRING_LOWER_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


# $function: stringNew
# $group: string
# $doc: Create a new string from a value
# $arg value: The value
# $return: The new string
def _string_new(args, unused_options):
    value, = value_args_validate(_STRING_NEW_ARGS, args)
    return value_string(value)

_STRING_NEW_ARGS = value_args_model([
    {'name': 'value'}
])


# $function: stringRepeat
# $group: string
# $doc: Repeat a string
# $arg string: The string to repeat
# $arg count: The number of times to repeat the string
# $return: The repeated string
def _string_repeat(args, unused_options):
    string, count = value_args_validate(_STRING_REPEAT_ARGS, args)
    return string * count

_STRING_REPEAT_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'count', 'type': 'number', 'integer': True, 'gte': 0}
])


# $function: stringReplace
# $group: string
# $doc: Replace all instances of a string with another string. For example:
# $doc:
# $doc: ```bare-script
# $doc: result = stringReplace('a-a-a', '-', '+')
# $doc: # result is 'a+a+a'
# $doc: ```
# $arg string: The string to update
# $arg substr: The string to replace
# $arg newSubstr: The replacement string
# $return: The updated string
def _string_replace(args, unused_options):
    string, substr, new_substr = value_args_validate(_STRING_REPLACE_ARGS, args)
    return string.replace(substr, new_substr)

_STRING_REPLACE_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'substr', 'type': 'string'},
    {'name': 'newSubstr', 'type': 'string'}
])


# $function: stringSlice
# $group: string
# $doc: Copy a portion of a string
# $arg string: The string
# $arg start: The start index of the slice
# $arg [end]: The end index of the slice. The default is the end of the string.
# $return: The new string slice
def _string_slice(args, unused_options):
    string, start, end = value_args_validate(_STRING_SLICE_ARGS, args)
    end = end if end is not None else len(string)
    if start > len(string):
        raise ValueArgsError('start', start)
    if end > len(string):
        raise ValueArgsError('end', end)

    return string[start:end]

_STRING_SLICE_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'start', 'type': 'number', 'integer': True, 'gte': 0},
    {'name': 'end', 'type': 'number', 'nullable': True, 'integer': True, 'gte': 0}
])


# $function: stringSplit
# $group: string
# $doc: Split a string. For example:
# $doc:
# $doc: ```bare-script
# $doc: parts = stringSplit('a,b,c', ',')
# $doc: # parts is ['a', 'b', 'c']
# $doc: ```
# $arg string: The string to split
# $arg separator: The separator string
# $return: The array of split-out strings
def _string_split(args, unused_options):
    string, separator = value_args_validate(_STRING_SPLIT_ARGS, args)
    return list(string) if separator == '' else string.split(separator)

_STRING_SPLIT_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'separator', 'type': 'string'}
])


# $function: stringSplitLines
# $group: string
# $doc: Split a string at line boundaries
# $arg string: The string to split
# $return: The array of line strings
def _string_split_lines(args, unused_options):
    string, = value_args_validate(_STRING_SPLIT_LINES_ARGS, args)
    return _R_STRING_SPLIT_LINES.split(string)

_STRING_SPLIT_LINES_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])

_R_STRING_SPLIT_LINES = re.compile(r'\r?\n')


# $function: stringStartsWith
# $group: string
# $doc: Determine if a string starts with a search string
# $arg string: The string
# $arg search: The search string
# $return: true if the string starts with the search string, false otherwise
def _string_starts_with(args, unused_options):
    string, search = value_args_validate(_STRING_STARTS_WITH_ARGS, args)
    return string.startswith(search)

_STRING_STARTS_WITH_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'},
    {'name': 'search', 'type': 'string'}
])


# $function: stringTrim
# $group: string
# $doc: Trim the whitespace from the beginning and end of a string
# $arg string: The string
# $return: The trimmed string
def _string_trim(args, unused_options):
    string, = value_args_validate(_STRING_TRIM_ARGS, args)
    return string.strip()

_STRING_TRIM_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


# $function: stringUpper
# $group: string
# $doc: Convert a string to upper-case
# $arg string: The string
# $return: The upper-case string
def _string_upper(args, unused_options):
    string, = value_args_validate(_STRING_UPPER_ARGS, args)
    return string.upper()

_STRING_UPPER_ARGS = value_args_model([
    {'name': 'string', 'type': 'string'}
])


#
# System functions
#


# $function: systemBoolean
# $group: system
# $doc: Interpret a value as a boolean
# $arg value: The value
# $return: true or false
def _system_boolean(args, unused_options):
    value, = value_args_validate(_SYSTEM_BOOLEAN_ARGS, args)
    return value_boolean(value)

_SYSTEM_BOOLEAN_ARGS = value_args_model([
    {'name': 'value'}
])


# $function: systemCompare
# $group: system
# $doc: Compare two values
# $arg left: The left value
# $arg right: The right value
# $return: -1 if the left value is less than the right value, 0 if equal, and 1 if greater than
def _system_compare(args, unused_options):
    left, right = value_args_validate(_SYSTEM_COMPARE_ARGS, args)
    return value_compare(left, right)

_SYSTEM_COMPARE_ARGS = value_args_model([
    {'name': 'left'},
    {'name': 'right'}
])


# $function: systemFetch
# $group: system
# $async: true
# $doc: Retrieve a URL resource. Pass an array of URLs (or request models) to fetch in parallel
# $doc: and receive an array of responses. In the BareScript CLI, non-URL paths are read
# $doc: from (or, with a request body, written to) the local file system. For example:
# $doc:
# $doc: ```bare-script
# $doc: async function getLibraryCount(url):
# $doc:     return arrayLength(objectGet(jsonParse(systemFetch(url)), 'functions'))
# $doc: endfunction
# $doc: ```
# $doc:
# $doc: To send a request body or headers, pass a request model:
# $doc:
# $doc: ```bare-script
# $doc: async function saveJSON(url, value):
# $doc:     return systemFetch({'url': url, 'body': jsonStringify(value), 'headers': {'Content-Type': 'application/json'}})
# $doc: endfunction
# $doc: ```
# $arg url: The resource URL, request model, or array of URL and request model.
# $arg url: The request model is an object with the following members:
# $arg url: - **url** - the resource URL
# $arg url: - **method** - the optional HTTP request method, case-insensitive (default is GET, or POST if there's a body).
# $arg url:   GET and HEAD requests can't have a body.
# $arg url: - **body** - the optional request body string or byte value array
# $arg url: - **headers** - the optional request headers (an object of string values)
# $arg url: - **binary** - if true, the response is a byte value array (default is false)
# $return: The response string (or byte value array) or array of responses; null if an error occurred
def _system_fetch(args, options):
    url, = value_args_validate(_SYSTEM_FETCH_ARGS, args)

    # Options
    fetch_fn = options.get('fetchFn') if options is not None else None
    log_fn = options.get('logFn') if options is not None and options.get('debug') else None
    url_fn = options.get('urlFn') if options is not None else None

    # Validate the URL argument
    requests = []
    is_response_array = False
    url_type = value_type(url)
    if url_type == 'string':
        requests.append({'url': url})
    elif url_type == 'object':
        requests.append(_system_fetch_request_validate(url))
    elif url_type == 'array':
        is_response_array = True
        for url_item in url:
            if value_type(url_item) == 'string':
                requests.append({'url': url_item})
            else:
                requests.append(_system_fetch_request_validate(url_item))
    else:
        raise ValueArgsError('url', url)

    # Get each response
    responses = []
    for request in requests:
        request_fetch = dict(request)

        # The method is upper case
        method = request_fetch.get('method')
        if method is not None:
            request_fetch['method'] = method.upper()

        # Update the URL
        if url_fn is not None:
            request_fetch['url'] = url_fn(request_fetch['url'])

        # A byte value array body is sent as bytes
        body = request_fetch.get('body')
        if body is not None and value_type(body) == 'array':
            request_fetch['body'] = bytes(int(byte) for byte in body)

        # Fetch the URL - a binary request's response is bytes, returned as a byte value array
        response = None
        if fetch_fn is not None:
            try:
                response = fetch_fn(request_fetch)
                if request_fetch.get('binary', False):
                    response = list(response) if isinstance(response, bytes) else None
            except:
                pass
        responses.append(response)

        # Log failure
        if response is None and log_fn is not None:
            log_fn(f'BareScript: Function "systemFetch" failed for resource "{request_fetch["url"]}"')

    return responses if is_response_array else responses[0]

_SYSTEM_FETCH_ARGS = value_args_model([
    {'name': 'url'}
])


# Helper to validate a systemFetch request model
def _system_fetch_request_validate(request):
    request_url = request.get('url')
    method = request.get('method')
    body = request.get('body')
    headers = request.get('headers')
    binary = request.get('binary')
    if value_type(request_url) != 'string' or \
       (method is not None and value_type(method) != 'string') or \
       (body is not None and value_type(body) != 'string' and
        not (value_type(body) == 'array' and all(_system_fetch_is_byte(byte) for byte in body))) or \
       (body is not None and method is not None and method.upper() in ('GET', 'HEAD')) or \
       (headers is not None and (value_type(headers) != 'object' or
                                 any(value_type(header_value) != 'string' for header_value in headers.values()))) or \
       (binary is not None and value_type(binary) != 'boolean'):
        raise ValueArgsError('url', request)
    return request


# Helper to test if a value is a byte value (an integer 0 to 255)
def _system_fetch_is_byte(value):
    return value_type(value) == 'number' and 0 <= value <= 255 and value == int(value)


# $function: systemGlobalGet
# $group: system
# $doc: Get a global variable value
# $arg name: The global variable name
# $arg [defaultValue = null]: The default value
# $return: The global variable's value, or the default value if it does not exist
def _system_global_get(args, options):
    name, default_value = value_args_validate(_SYSTEM_GLOBAL_GET_ARGS, args)
    globals_ = options.get('globals') if options is not None else None
    return globals_.get(name, default_value) if globals_ is not None else default_value

_SYSTEM_GLOBAL_GET_ARGS = value_args_model([
    {'name': 'name', 'type': 'string'},
    {'name': 'defaultValue'}
])


# $function: systemGlobalSet
# $group: system
# $doc: Set a global variable value
# $arg name: The global variable name
# $arg value: The global variable's value
# $return: The global variable's value
def _system_global_set(args, options):
    name, value = value_args_validate(_SYSTEM_GLOBAL_SET_ARGS, args)
    globals_ = options.get('globals') if options is not None else None
    if globals_ is not None:
        globals_[name] = value
    return value

_SYSTEM_GLOBAL_SET_ARGS = value_args_model([
    {'name': 'name', 'type': 'string'},
    {'name': 'value'}
])


# $function: systemIs
# $group: system
# $doc: Test if one value is the same object as another
# $arg value1: The first value
# $arg value2: The second value
# $return: true if values are the same object, false otherwise
def _system_is(args, unused_options):
    value1, value2 = value_args_validate(_SYSTEM_IS_ARGS, args)
    return value_is(value1, value2)

_SYSTEM_IS_ARGS = value_args_model([
    {'name': 'value1'},
    {'name': 'value2'}
])


# $function: systemLog
# $group: system
# $doc: Log a message to the console
# $arg message: The log message
def _system_log(args, options):
    message, = value_args_validate(_SYSTEM_LOG_ARGS, args)
    log_fn = options.get('logFn') if options is not None else None
    if log_fn is not None:
        log_fn(value_string(message))

_SYSTEM_LOG_ARGS = value_args_model([
    {'name': 'message'}
])


# $function: systemLogDebug
# $group: system
# $doc: Log a message to the console, if in debug mode
# $arg message: The log message
def _system_log_debug(args, options):
    message, = value_args_validate(_SYSTEM_LOG_DEBUG_ARGS, args)
    log_fn = options.get('logFn') if options is not None else None
    if log_fn is not None and options.get('debug'):
        log_fn(value_string(message))

_SYSTEM_LOG_DEBUG_ARGS = value_args_model([
    {'name': 'message'}
])


# $function: systemPartial
# $group: system
# $doc: Return a new function which behaves like "func" called with "args".
# $doc: If additional arguments are passed to the returned function, they are appended to "args". For example:
# $doc:
# $doc: ```bare-script
# $doc: function addNumbers(a, b):
# $doc:     return a + b
# $doc: endfunction
# $doc:
# $doc: addTen = systemPartial(addNumbers, 10)
# $doc: result = addTen(5)
# $doc: # result is 15
# $doc: ```
# $arg func: The function
# $arg args...: The function arguments
# $return: The new function called with "args"
def _system_partial(args, unused_options):
    func, func_args = value_args_validate(_SYSTEM_PARTIAL_ARGS, args)
    if len(func_args) < 1:
        raise ValueArgsError('args', func_args)

    return lambda args_extra, options: func([*func_args, *args_extra], options)

_SYSTEM_PARTIAL_ARGS = value_args_model([
    {'name': 'func', 'type': 'function'},
    {'name': 'args', 'lastArgArray': True}
])


# $function: systemType
# $group: system
# $doc: Get a value's type string
# $arg value: The value
# $return: The type string of the value.
# $return: Valid values are: 'array', 'boolean', 'datetime', 'function', 'null', 'number', 'object', 'regex', 'string'.
def _system_type(args, unused_options):
    value, = value_args_validate(_SYSTEM_TYPE_ARGS, args)
    return value_type(value)

_SYSTEM_TYPE_ARGS = value_args_model([
    {'name': 'value'}
])


# The built-in script functions
SCRIPT_FUNCTIONS = {
    'arrayCopy': _array_copy,
    'arrayDelete': _array_delete,
    'arrayExtend': _array_extend,
    'arrayFlat': _array_flat,
    'arrayGet': _array_get,
    'arrayIndexOf': _array_index_of,
    'arrayJoin': _array_join,
    'arrayLastIndexOf': _array_last_index_of,
    'arrayLength': _array_length,
    'arrayNew': _array_new,
    'arrayNewSize': _array_new_size,
    'arrayPop': _array_pop,
    'arrayPush': _array_push,
    'arrayReverse': _array_reverse,
    'arraySet': _array_set,
    'arrayShift': _array_shift,
    'arraySlice': _array_slice,
    'arraySort': _array_sort,
    'barescriptEvaluateExpression': _barescript_evaluate_expression,
    'datetimeDay': _datetime_day,
    'datetimeHour': _datetime_hour,
    'datetimeISOFormat': _datetime_iso_format,
    'datetimeISOParse': _datetime_iso_parse,
    'datetimeMillisecond': _datetime_millisecond,
    'datetimeMinute': _datetime_minute,
    'datetimeMonth': _datetime_month,
    'datetimeNew': _datetime_new,
    'datetimeNow': _datetime_now,
    'datetimeSecond': _datetime_second,
    'datetimeToday': _datetime_today,
    'datetimeYear': _datetime_year,
    'jsonParse': _json_parse,
    'jsonStringify': _json_stringify,
    'mathAbs': _math_abs,
    'mathAcos': _math_acos,
    'mathAsin': _math_asin,
    'mathAtan': _math_atan,
    'mathAtan2': _math_atan2,
    'mathCeil': _math_ceil,
    'mathCos': _math_cos,
    'mathE': _math_e,
    'mathFloor': _math_floor,
    'mathLn': _math_ln,
    'mathLog': _math_log,
    'mathMax': _math_max,
    'mathMin': _math_min,
    'mathPi': _math_pi,
    'mathRandom': _math_random,
    'mathRound': _math_round,
    'mathSign': _math_sign,
    'mathSin': _math_sin,
    'mathSqrt': _math_sqrt,
    'mathTan': _math_tan,
    'numberParseInt': _number_parse_int,
    'numberParseFloat': _number_parse_float,
    'numberToFixed': _number_to_fixed,
    'numberToString': _number_to_string,
    'objectAssign': _object_assign,
    'objectCopy': _object_copy,
    'objectDelete': _object_delete,
    'objectGet': _object_get,
    'objectHas': _object_has,
    'objectKeys': _object_keys,
    'objectNew': _object_new,
    'objectSet': _object_set,
    'regexEscape': _regex_escape,
    'regexMatch': _regex_match,
    'regexMatchAll': _regex_match_all,
    'regexNew': _regex_new,
    'regexReplace': _regex_replace,
    'regexSplit': _regex_split,
    'stringCharAt': _string_char_at,
    'stringCharCodeAt': _string_char_code_at,
    'stringDecode': _string_decode,
    'stringEncode': _string_encode,
    'stringEndsWith': _string_ends_with,
    'stringFromCharCode': _string_from_char_code,
    'stringIndexOf': _string_index_of,
    'stringLastIndexOf': _string_last_index_of,
    'stringLength': _string_length,
    'stringLower': _string_lower,
    'stringNew': _string_new,
    'stringRepeat': _string_repeat,
    'stringReplace': _string_replace,
    'stringSlice': _string_slice,
    'stringSplit': _string_split,
    'stringSplitLines': _string_split_lines,
    'stringStartsWith': _string_starts_with,
    'stringTrim': _string_trim,
    'stringUpper': _string_upper,
    'systemBoolean': _system_boolean,
    'systemCompare': _system_compare,
    'systemFetch': _system_fetch,
    'systemGlobalGet': _system_global_get,
    'systemGlobalSet': _system_global_set,
    'systemIs': _system_is,
    'systemLog': _system_log,
    'systemLogDebug': _system_log_debug,
    'systemPartial': _system_partial,
    'systemType': _system_type,
}


# The built-in expression functions
EXPRESSION_FUNCTION_MAP = {
    'abs': 'mathAbs',
    'acos': 'mathAcos',
    'arrayNew': 'arrayNew',
    'asin': 'mathAsin',
    'atan': 'mathAtan',
    'atan2': 'mathAtan2',
    'ceil': 'mathCeil',
    'charCodeAt': 'stringCharCodeAt',
    'cos': 'mathCos',
    'date': 'datetimeNew',
    'day': 'datetimeDay',
    'endsWith': 'stringEndsWith',
    'indexOf': 'stringIndexOf',
    'fixed': 'numberToFixed',
    'floor': 'mathFloor',
    'fromCharCode': 'stringFromCharCode',
    'hour': 'datetimeHour',
    'lastIndexOf': 'stringLastIndexOf',
    'len': 'stringLength',
    'lower': 'stringLower',
    'ln': 'mathLn',
    'log': 'mathLog',
    'max': 'mathMax',
    'min': 'mathMin',
    'millisecond': 'datetimeMillisecond',
    'minute': 'datetimeMinute',
    'month': 'datetimeMonth',
    'now': 'datetimeNow',
    'objectNew': 'objectNew',
    'parseInt': 'numberParseInt',
    'parseFloat': 'numberParseFloat',
    'pi': 'mathPi',
    'rand': 'mathRandom',
    'replace': 'stringReplace',
    'rept': 'stringRepeat',
    'round': 'mathRound',
    'second': 'datetimeSecond',
    'sign': 'mathSign',
    'sin': 'mathSin',
    'slice': 'stringSlice',
    'sqrt': 'mathSqrt',
    'startsWith': 'stringStartsWith',
    'text': 'stringNew',
    'tan': 'mathTan',
    'today': 'datetimeToday',
    'trim': 'stringTrim',
    'upper': 'stringUpper',
    'year': 'datetimeYear'
}
EXPRESSION_FUNCTIONS = dict(
    (expr_fn_name, SCRIPT_FUNCTIONS[script_fn_name])
    for expr_fn_name, script_fn_name in EXPRESSION_FUNCTION_MAP.items()
)


# Library functions with an inline "intrinsic" fast path in the runtime call dispatch. Membership is by
# function-object identity, so any override (a user function, an options global, or an unittestMock
# systemGlobalSet) is a different object that misses the set and takes the normal call path. Kept small
# on purpose: membership is limited to the hottest functions by measured call count across the include
# tests and the perf suite.
# Defined here, next to SCRIPT_FUNCTIONS, mirroring the JavaScript implementation.
INTRINSICS = frozenset((
    SCRIPT_FUNCTIONS['arrayGet'],
    SCRIPT_FUNCTIONS['arrayLength'],
    SCRIPT_FUNCTIONS['arrayNew'],
    SCRIPT_FUNCTIONS['arrayPush'],
    SCRIPT_FUNCTIONS['arraySet'],
    SCRIPT_FUNCTIONS['mathSqrt'],
    SCRIPT_FUNCTIONS['objectGet'],
    SCRIPT_FUNCTIONS['objectHas'],
    SCRIPT_FUNCTIONS['objectKeys'],
    SCRIPT_FUNCTIONS['objectSet'],
    SCRIPT_FUNCTIONS['stringLength'],
    SCRIPT_FUNCTIONS['systemType'],
))
