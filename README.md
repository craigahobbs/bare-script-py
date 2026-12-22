# bare-script

[![PyPI - Status](https://img.shields.io/pypi/status/bare-script)](https://pypi.org/project/bare-script/)
[![PyPI](https://img.shields.io/pypi/v/bare-script)](https://pypi.org/project/bare-script/)
[![GitHub](https://img.shields.io/github/license/craigahobbs/bare-script-py)](https://github.com/craigahobbs/bare-script-py/blob/main/LICENSE)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/bare-script)](https://pypi.org/project/bare-script/)
[![Responsible Maintenance](https://craigahobbs.github.io/responsible-maintenance/badge.svg)](https://craigahobbs.github.io/responsible-maintenance/)

[BareScript](https://craigahobbs.github.io/bare-script-py/language/)
is a simple, lightweight, and portable programming language. Its Pythonic syntax is influenced by
JavaScript, C, and the Unix Shell. BareScript also has a library of built-in functions for common
programming operations. BareScript can be embedded within applications or used as a stand-alone
programming language using the command-line interface.

There are two implementations of BareScript:
[BareScript for Python](https://github.com/craigahobbs/bare-script-py#readme)
(this package) and
[BareScript for JavaScript](https://github.com/craigahobbs/bare-script#readme).
Both implementations have 100% unit test coverage with identical unit test suites, so you can be
confident that BareScript will execute the same regardless of the underlying runtime environment.


## Links

- [The BareScript Language](https://craigahobbs.github.io/bare-script-py/language/)
- [The BareScript Library](https://craigahobbs.github.io/bare-script-py/library/)
- [The BareScript Creator](https://craigahobbs.github.io/bare-script-py/creator/)
- [API Documentation](https://craigahobbs.github.io/bare-script-py/)
- [Source code](https://github.com/craigahobbs/bare-script-py)


## Installation

Install the bare-script package with pip — it includes the `bare` command-line interface:

```
pip install bare-script
```


## Executing BareScript Scripts

To execute a BareScript script, parse the script using the
[barescript_parse_script](https://craigahobbs.github.io/bare-script-py/scripts.html#barescript-parse-script)
function. Then execute the script using the
[execute_script](https://craigahobbs.github.io/bare-script-py/scripts.html#execute-script)
function. For example:

```python
from bare_script import barescript_parse_script, execute_script

# Parse the script
script = barescript_parse_script('''\
# Double a number
function double(n):
    return n * 2
endfunction

return N + ' times 2 is ' + double(N)
''')

# Execute the script
globals = {'N': 10}
print(execute_script(script, {'globals': globals}))
```

This outputs:

```
10 times 2 is 20
```


### Compiled Execution

The pure-Python runtime compiles script functions (and top-level loops) that have executed enough
statements to Python functions. The results are the same either way. The [C runtime](#c-runtime)
does not compile script functions.

To interpret a script, set the
[compile option](https://craigahobbs.github.io/bare-script-py/options.html#executescriptoptions)
to `False`. For example:

```python
execute_script(script, {'globals': globals, 'compile': False})
```

To interpret every script, set the `BARESCRIPT_COMPILE` environment variable to `off`.

A script model must not be modified after it is first executed, since its functions may already be
compiled. Likewise, set any library function overrides in the globals before executing the script.


## The BareScript Library

[The BareScript Library](https://craigahobbs.github.io/bare-script-py/library/)
documents the built-in functions available to every script and the include libraries loaded with
the [include statement](https://craigahobbs.github.io/bare-script-py/language/#include-statements).
Built-in functions cover mathematical operations, object and array manipulation, regular
expressions, HTTP fetch, and more. Angle-bracket includes (`include <markdown.bare>`) load libraries
bundled with the runtime. Quoted includes (`include 'util.bare'`) load a local file or URL.

The following example uses the built-in
[systemFetch](https://craigahobbs.github.io/bare-script-py/library/#var.vGroup='system'&systemfetch),
[objectGet](https://craigahobbs.github.io/bare-script-py/library/#var.vGroup='object'&objectget), and
[arrayLength](https://craigahobbs.github.io/bare-script-py/library/#var.vGroup='array'&arraylength)
functions:

```python
from bare_script import barescript_parse_script, execute_script, fetch_http

# Parse the script
script = barescript_parse_script('''\
# Fetch the BareScript builtin library documentation JSON
docs = jsonParse(systemFetch('https://craigahobbs.github.io/bare-script-py/library/library-builtin.json'))

# Return the number of builtin functions
return 'The BareScript Library has ' + arrayLength(objectGet(docs, 'functions')) + ' builtin functions'
''')

# Execute the script
print(execute_script(script, {'fetchFn': fetch_http}))
```

This outputs:

```
The BareScript Library has 100 builtin functions
```

Include libraries are loaded before use:

```python
from bare_script import barescript_parse_script, execute_script

# Parse the script
script = barescript_parse_script('''\
include <markdownParser.bare>
include <markdown.bare>

markdown = markdownParse('# Hello, Markdown!')
return markdownTitle(markdown)
''')

# Execute the script
print(execute_script(script))
```

This outputs:

```
Hello, Markdown!
```

Quoted includes and
[systemFetch](https://craigahobbs.github.io/bare-script-py/library/#var.vGroup='system'&systemfetch)
calls with a non-URL path need a filesystem-aware fetch function. Pass
[fetch_read_only](https://craigahobbs.github.io/bare-script-py/options.html#bare_script.fetch_read_only)
or
[fetch_read_write](https://craigahobbs.github.io/bare-script-py/options.html#bare_script.fetch_read_write):

```python
from bare_script import barescript_parse_script, execute_script, fetch_read_write

script = barescript_parse_script("include 'util.bare'")
execute_script(script, {'fetchFn': fetch_read_write})
```


### Stub Functions

Include library functions are also callable directly from Python using the native stub functions
exported by the
[include module](https://craigahobbs.github.io/bare-script-py/include.html) — for example,
[data_aggregate](https://craigahobbs.github.io/bare-script-py/include.html#data-aggregate),
[markdown_parse](https://craigahobbs.github.io/bare-script-py/include.html#markdown-parse),
[qrcode_matrix](https://craigahobbs.github.io/bare-script-py/include.html#qrcode-matrix),
[schema_parse](https://craigahobbs.github.io/bare-script-py/include.html#schema-parse),
[schema_validate](https://craigahobbs.github.io/bare-script-py/include.html#schema-validate), and
[url_encode](https://craigahobbs.github.io/bare-script-py/include.html#url-encode).
Each stub function executes its corresponding include library function using the BareScript
runtime. For example:

```python
from bare_script.include import markdown_parse, markdown_title

# Parse the Markdown text
markdown = markdown_parse('''\
# Hello, Markdown!

This is some text.
''')

# Print the Markdown title
print(markdown_title(markdown))
```

This outputs:

```
Hello, Markdown!
```


## Evaluating BareScript Expressions

To evaluate a
[BareScript expression](https://craigahobbs.github.io/bare-script-py/language/#expressions),
parse the expression using the
[barescript_parse_expression](https://craigahobbs.github.io/bare-script-py/expressions.html#barescript-parse-expression)
function. Then evaluate the expression using the
[evaluate_expression](https://craigahobbs.github.io/bare-script-py/expressions.html#evaluate-expression)
function.

Expression evaluation includes the
[BareScript Expression Library](https://craigahobbs.github.io/bare-script-py/library/expression.html),
a set of built-in, spreadsheet-like functions.

For example:

```python
from bare_script import barescript_parse_expression, evaluate_expression

# Parse the expression
expr = barescript_parse_expression('2 * max(a, b, c)')

# Evaluate the expression
variables = {'a': 1, 'b': 2, 'c': 3}
print(evaluate_expression(expr, None, variables))
```

This outputs:

```
6
```


## The BareScript Command-Line Interface (CLI)

You can run BareScript from the command line using the BareScript CLI, "bare". BareScript script
files use the ".bare" file extension.

```
bare script.bare                      # run a script
bare -c 'systemLog("Hello, World!")'  # execute inline code
bare -v N 10 script.bare              # set the global N to 10
bare -d script.bare                   # debug mode
bare -m app.bare                      # MarkdownUp text output
bare -l app.bare                      # MarkdownUp HTML output
bare -s script.bare                   # parse and lint only
bare -x script.bare                   # lint with execution
```

**Note:** In the BareScript CLI, include statements and the
[systemFetch](https://craigahobbs.github.io/bare-script-py/library/#var.vGroup='system'&systemfetch)
function read non-URL paths from the local file system.
[systemFetch](https://craigahobbs.github.io/bare-script-py/library/#var.vGroup='system'&systemfetch)
calls with a non-URL path and a request body write the body to the path.


## MarkdownUp, a Markdown Viewer with BareScript

[MarkdownUp](https://craigahobbs.github.io/markdown-up/) is a Markdown Viewer that executes
BareScript embedded within Markdown documents. The MarkdownUp runtime contains functions for
dynamically rendering Markdown text, drawing SVG images, etc. For example:

~~~
# Markdown Application

This is a Markdown document with embedded BareScript:

```markdown-script
markdownPrint('Hello, Markdown!')
```
~~~

To run a MarkdownUp script (`.bare`) from this package, use `bare -m` (Markdown text) or `bare -l`
(HTML). To view a MarkdownUp document (`.md` with `markdown-script` blocks), install the
[markdown-up](https://github.com/craigahobbs/markdown-up-py#readme) viewer or open the file in the
[MarkdownUp web app](https://craigahobbs.github.io/markdown-up/).


## The BareScript Creator

[The BareScript Creator](https://craigahobbs.github.io/bare-script-py/creator/) generates a ready-to-build
BareScript project from a specification you write. Choose a project type (a MarkdownUp frontend
application, to start), fill in its form, and download the project as a `.tar.gz` archive with a
Makefile, a unit test suite, and the bare-script skill. In the project directory, `make run` has
[Claude Code](https://claude.com/product/claude-code#featureTerminal), in your terminal, write the
code and its tests from your specification, then serves the application in your browser. The
creator keeps a history of your projects so you can refine a specification and create it again.


## C Runtime

The package ships with an optional CPython C extension, `runtime_c`, that mirrors the pure-Python
runtime for faster script execution. The compiled extension is used automatically when available;
set the environment variable `BARESCRIPT_RUNTIME_PY=1` to force the pure-Python runtime.

The extension supports CPython 3.10 and later on both the default (GIL) and free-threaded Python
builds. Benchmarks comparing the C runtime, the pure-Python runtime, and native Python are on the
[BareScript (C) Performance](https://craigahobbs.github.io/bare-script-c/perf/).


## Thread Safety

Both runtimes may be used from multiple threads, including on the free-threaded (no-GIL) Python
builds. Script models and a `globals` dict may be shared across threads once populated - for example,
execute a script that defines functions once, then call those functions concurrently. Each
concurrently executing thread must pass its own `options` dict to `execute_script`, since the runtime
records the running `statementCount` there. The parser, linter, and include library stubs initialize
lazily and are safe to call from any thread. As in Python, unsynchronized concurrent mutation of a
shared array or object from several threads has unspecified results but never crashes the runtime.


## Performance

The C, JavaScript, and Python implementations share two benchmark suites: `make perf` (the include
library, compared with native Python via
[schema-markdown](https://pypi.org/project/schema-markdown/)) and `make perfx` (applications ported
to six languages). Results live on the
[BareScript (C) Performance](https://craigahobbs.github.io/bare-script-c/perf/).

```sh
make perf
make perf PERF_MERGE=   # this implementation only
```


## Using BareScript with an AI Assistant

This repository ships a
[`SKILL.md`](https://github.com/craigahobbs/bare-script-py/blob/main/SKILL.md)
file that teaches an AI coding assistant how to write idiomatic BareScript — language syntax, the
built-in and include libraries, the MarkdownUp application pattern, and the unit-test conventions.
It is plain Markdown and applies to either BareScript implementation. Assistants that discover
`SKILL.md` at the repository root can use it without copying.

For [Claude Code](https://claude.com/claude-code) and other tools that follow the
[Agent Skills](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview)
convention, install it as a project or user skill:

```
mkdir -p .claude/skills/bare-script
cp SKILL.md .claude/skills/bare-script/SKILL.md
```

Use `~/.claude/skills/bare-script/SKILL.md` instead to make it available across all projects. For
other assistants, include the file's contents in your system prompt or rules file.

Once installed, prompt the assistant with a task like:

```
claude "Build a MarkdownUp application that plays tic-tac-toe against the user, with a reset button and a running win/loss/draw tally rendered as a bar chart. Save it as ticTacToe.md"
```

To run the resulting MarkdownUp application locally, install the
[markdown-up](https://github.com/craigahobbs/markdown-up-py#readme) viewer and point it at the Markdown file:

```
pip install markdown-up
markdown-up ticTacToe.md
```

The BareScript documentation is also published as plain Markdown, which can be fetched directly
into an assistant's context alongside `SKILL.md`:

- [The BareScript Language](https://craigahobbs.github.io/bare-script-py/language/README.md)
- [The BareScript Library](https://craigahobbs.github.io/bare-script-py/library/barescript-library.md)
- [The BareScript Library Models](https://craigahobbs.github.io/bare-script-py/library/barescript-library-model.md)
- [The BareScript Expression Library](https://craigahobbs.github.io/bare-script-py/library/barescript-expression-library.md)
- [The BareScript Runtime Model](https://craigahobbs.github.io/bare-script-py/model/barescript-model.md)

`SKILL.md` itself is published at <https://craigahobbs.github.io/bare-script-py/SKILL.md>, and
<https://craigahobbs.github.io/bare-script-py/llms.txt> indexes all of the fetchable documentation.


## Development

This package is developed using [python-build](https://github.com/craigahobbs/python-build#readme).
