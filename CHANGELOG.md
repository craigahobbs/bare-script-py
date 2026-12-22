# Changelog

## 5.3.2 (2026-12-21)

- [7ec7ca2](https://github.com/craigahobbs/bare-script-py/commit/7ec7ca2) - remove the C runtime extension - the package is pure Python and installs without a C compiler; scripts that used the extension run slower than they did with it, by 1.2 to 8 times on the performance tests

- [0eecb64](https://github.com/craigahobbs/bare-script-py/commit/0eecb64) - compile script functions to Python - 3 to 25 times faster; the compile option turns it off; fix calls to a library function aliased to another library function's name

## 5.3.1 (2026-12-21)

- [de73b5b](https://github.com/craigahobbs/bare-script-py/commit/de73b5b) - fix the C runtime's intrinsic fast path reading past its registers - a call with zero arguments has no argument DATA words, so it read the next instruction's fields as argument registers

- [aea0872](https://github.com/craigahobbs/bare-script-py/commit/aea0872) - the library intro's debug mode link is the markdown-up README's \(the application's page is now its landing page\)

- [9bcd625](https://github.com/craigahobbs/bare-script-py/commit/9bcd625) - the skill's makefile runs on Linux, macOS, and Windows - its venv's Scripts directory with the Windows Python, and no screenshots target that rasterizes with a browser

- [39db5ac](https://github.com/craigahobbs/bare-script-py/commit/39db5ac) - the Creator's landing page says its projects are Responsibly Maintained

- [3762041](https://github.com/craigahobbs/bare-script-py/commit/3762041) - the Creator's projects follow Responsible Maintenance; the skill runs the optimization and simplification loops after a meaningful change; the project follows Responsible Maintenance - the README's badge and CLAUDE.md's section; CLAUDE.md reads the build skill for dependencies, optimizing, simplifying, and releases too; the README no longer says how the project was started

## 5.3.0 (2026-11-25)

- [ec028bd](https://github.com/craigahobbs/bare-script-py/commit/ec028bd) - add markdownUp.bare voice functions - voiceSpeak, voiceSetText, voiceState, voiceClose, voiceSay, voiceLoad, and voiceReady - and their unittestMock.bare mocks \(mirror of bare-script\)

## 5.2.3 (2026-11-18)

- [e1c3282](https://github.com/craigahobbs/bare-script-py/commit/e1c3282) - optimize data.bare, dataTable.bare, diff.bare, hash.bare, and markdownString.bare \(mirror of bare-script\)

- [32990c7](https://github.com/craigahobbs/bare-script-py/commit/32990c7) - arrayIndexOf - search for a string value natively

- [15b1b37](https://github.com/craigahobbs/bare-script-py/commit/15b1b37) - language reference - document the CLI exit status, line-based statements, function argument and return rules, include paths, and statement limits; add the BareScript Creator link \(mirror of bare-script\)

- [7803bbd](https://github.com/craigahobbs/bare-script-py/commit/7803bbd) - BareScript Creator - generated Makefiles take OLLAMA="model" to run Claude Code with an Ollama model, or GROK=1 to run Grok Build \(mirror of bare-script\)

- [3e1de8c](https://github.com/craigahobbs/bare-script-py/commit/3e1de8c) - bare-script skill - don't rely on incidental data row or object key order \(mirror of bare-script\)

## 5.2.1 (2026-10-10)

- [ba3a0d3](https://github.com/craigahobbs/bare-script-py/commit/ba3a0d3) - dataLineChart.bare - assign the color field colors in legend order by default, so the dash patterns go to the lines at the bottom of the legend \(mirror of bare-script\)

- [7a92b9c](https://github.com/craigahobbs/bare-script-py/commit/7a92b9c) - BareScript Creator - say BareScript in the Frontend and Full-Stack Application descriptions \(mirror of bare-script\)

- [5c80918](https://github.com/craigahobbs/bare-script-py/commit/5c80918) - BareScript Creator - show the project types as a table with unbreakable link titles \(mirror of bare-script\)

## 5.2.0 (2026-10-09)

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - add wsgi.py - host a BareScript application function as a WSGI application \(wsgi_application, wsgi_load_source, and wsgi_load_statics\)

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - add the wsgi.bare include library - schema-validated JSON API WSGI applications, with static files and API documentation \(wsgiAPIDoc.bare\)

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - add the Full-Stack Application and Backend Application BareScript Creator project types

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - add hash.bare - SHA-256 hashes, HMAC-SHA256 message authentication codes, constant-time comparison, and hexadecimal formatting

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - add the systemFetch request "method" member - the CLI's local file fetch reads with GET, writes with POST or PUT, and deletes with DELETE

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - a Schema Markdown date member also accepts a datetime string at midnight in its own timezone

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - barescript-mode.el 1.0, and make test-emacs \(run by make commit\) tests it

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - regexNew's "$" matches only at the end of input, as in JavaScript - not also before a trailing newline

- [0978488](https://github.com/craigahobbs/bare-script-py/commit/0978488) - fetch_http accepts any 2xx response and rejects a non-URL, and stringEncode encodes an unpaired surrogate as the replacement character

## 5.1.17 (2026-10-04)

- [3fc465a](https://github.com/craigahobbs/bare-script-py/commit/3fc465a) - add barescriptLintUnboundGlobals - compute a script or expression model's unbound global variables \(mirror of bare-script\)

## 5.1.16 (2026-10-02)

- [ab8d97d](https://github.com/craigahobbs/bare-script-py/commit/ab8d97d) - library documentation improvements - function signatures, optional argument syntax, shorter intros, and more examples \(mirror of bare-script\)

- [42c404d](https://github.com/craigahobbs/bare-script-py/commit/42c404d) - rename "BareScript Creator" to "The BareScript Creator" \(mirror of bare-script\)

- [f19aa34](https://github.com/craigahobbs/bare-script-py/commit/f19aa34) - fix datetime stringification on Windows, and fail unittestDeepEqual when JSON serialization fails

## 5.1.15 (2026-10-01)

- [696f7c4](https://github.com/craigahobbs/bare-script-py/commit/696f7c4) - re-port runtime_c.c as a register bytecode VM, 1.3x to 7.9x faster - parse and lint on the C runtime, and reject a non-finite number as an integer argument

## 5.1.14 (2026-09-30)

- [adfd8d4](https://github.com/craigahobbs/bare-script-py/commit/adfd8d4) - binary data, the base64, gzip, and tar includes, and the BareScript Creator

## 5.1.13 (2026-09-14)

- [fa842a0](https://github.com/craigahobbs/bare-script-py/commit/fa842a0) - sync the include library from bare-script

- [bc18ce7](https://github.com/craigahobbs/bare-script-py/commit/bc18ce7) - dataLineChart - an eight color categorical palette

- [5de3537](https://github.com/craigahobbs/bare-script-py/commit/5de3537) - draw.bare - measure text with per-character font metrics

- [3b837f2](https://github.com/craigahobbs/bare-script-py/commit/3b837f2) - dataLineChart - axis padding, and annotation labels that match their axis

## 5.1.12 (2026-09-12)

- [109fc68](https://github.com/craigahobbs/bare-script-py/commit/109fc68) - document that an automatic axis spans its data

- [d676a48](https://github.com/craigahobbs/bare-script-py/commit/d676a48) - sync the include library from bare-script

## 5.1.11 (2026-09-12)

- [89a0c4a](https://github.com/craigahobbs/bare-script-py/commit/89a0c4a) - rework dataLineChart axes, and draw the chart through draw.bare

- [aa7d123](https://github.com/craigahobbs/bare-script-py/commit/aa7d123) - optimize the markdown element and syntax-highlight passes

- [228865b](https://github.com/craigahobbs/bare-script-py/commit/228865b) - optimize the markdown parser - markdownParse is 3.0% faster

- [8d0a82b](https://github.com/craigahobbs/bare-script-py/commit/8d0a82b) - return null instead of inf, nan, or an int past the double range - mathRound, numberToFixed, numberParseInt, jsonParse numbers and the NaN and Infinity constants - bound mathAcos and mathAsin to -1 to 1, and make a number literal past the double range a parse error \(mirror of bare-script\)

## 5.1.9 (2026-09-04)

- [425640a](https://github.com/craigahobbs/bare-script-py/commit/425640a) - embed the include library models with gzip and base64 instead of dictionary compression \(mirror of bare-script\)

## 5.1.8 (2026-09-04)

- [b80d916](https://github.com/craigahobbs/bare-script-py/commit/b80d916) - simplify datetimeNew rollover and the datetime string format

- [762c23b](https://github.com/craigahobbs/bare-script-py/commit/762c23b) - share the include-tracking and include-lint helpers, sync the include library simplifications, and test the systemType intrinsic

- [5406d38](https://github.com/craigahobbs/bare-script-py/commit/5406d38) - default the CLI scripts list with argparse set_defaults

- [8024f99](https://github.com/craigahobbs/bare-script-py/commit/8024f99) - arrayJoin fast path, systemType intrinsic, intrinsic chain order, and match-groups loop \(mirror of bare-script\)

- [adfaf60](https://github.com/craigahobbs/bare-script-py/commit/adfaf60) - compute the QR code mask penalty with row/column strings and chunked bit arithmetic \(sync from bare-script\)

- [b166c01](https://github.com/craigahobbs/bare-script-py/commit/b166c01) - runtime and library micro-optimizations - string equality fast path, objectNew key check \(mirror of bare-script\)

- [0cd6d49](https://github.com/craigahobbs/bare-script-py/commit/0cd6d49) - normalize argument models once so the validator reads members directly \(mirror of bare-script\)

- [a35c4f9](https://github.com/craigahobbs/bare-script-py/commit/a35c4f9) - share the fetch implementation between fetch_read_only and fetch_read_write \(mirror of bare-script\)

- [4934e64](https://github.com/craigahobbs/bare-script-py/commit/4934e64) - simplify the parser's function label depth tracking and the line chart axis computation \(sync from bare-script\)

- [9f7d2f7](https://github.com/craigahobbs/bare-script-py/commit/9f7d2f7) - select the C or pure-Python runtime in one place

- [001081f](https://github.com/craigahobbs/bare-script-py/commit/001081f) - simplify the include library - shared helpers and merged branches \(sync from bare-script\)

- [21e53af](https://github.com/craigahobbs/bare-script-py/commit/21e53af) - split the execute-script prologue and script-function locals into helpers \(mirror of bare-script\)

- [480ca41](https://github.com/craigahobbs/bare-script-py/commit/480ca41) - generate the integer-parse radix regex table

- [9676266](https://github.com/craigahobbs/bare-script-py/commit/9676266) - share the system-include bootstrap between the parser and linter and unwrap parse results in one place

## 5.1.7 (2026-09-04)

- [f7e5dd5](https://github.com/craigahobbs/bare-script-py/commit/f7e5dd5) - fix parser/lint lazy-initialization race and free-threaded C runtime shared-array crash, add threading tests and thread-safety docs

## 5.1.6 (2026-08-31)

- [3ff81ce](https://github.com/craigahobbs/bare-script-py/commit/3ff81ce) - add markdownToString and fix markdown parser escape handling

## 5.1.5 (2026-08-31)

- [aead939](https://github.com/craigahobbs/bare-script-py/commit/aead939) - improve include-model dictionary compression

## 5.1.3 (2026-08-06)

- [0c89b28](https://github.com/craigahobbs/bare-script-py/commit/0c89b28) - improve documentation \(language reference semantics, library doc examples, $async marking, llms.txt\)

## 5.1.2 (2026-08-06)

- [35aca8c](https://github.com/craigahobbs/bare-script-py/commit/35aca8c) - migrate package metadata from setup.cfg to pyproject.toml

## 5.1.1 (2026-08-06)

- [a12d536](https://github.com/craigahobbs/bare-script-py/commit/a12d536) - fix broken documentation links \(debug-mode hashes, Types vURL='', stale README links\)

- [c0ebacd](https://github.com/craigahobbs/bare-script-py/commit/c0ebacd) - fix stale library documentation links \(vGroup group names\)

## 5.1.0 (2026-08-04)

- [a36ec59](https://github.com/craigahobbs/bare-script-py/commit/a36ec59) - self-host the parser - port parser, model, and lint to include libraries and embed all includes as compressed parser-compiled JSON script models

  Breaking change - renamed `parse_script` to `barescript_parse_script`.

## 5.0.5 (2026-08-02)

- [fb4cd51](https://github.com/craigahobbs/bare-script-py/commit/fb4cd51) - accept Python base-type subclass values \(isinstance type checks\)

## 5.0.4 (2026-07-31)

- [0fe1d41](https://github.com/craigahobbs/bare-script-py/commit/0fe1d41) - add missing include stub arguments - schema_parse types/filename/validate, schema_validate member_fqn

## 5.0.3 (2026-07-30)

- [9a2f2c8](https://github.com/craigahobbs/bare-script-py/commit/9a2f2c8) - add unittest report summary section with coverage percentage

- [faad135](https://github.com/craigahobbs/bare-script-py/commit/faad135) - fix and cleanup barescript includes

- [0619f5e](https://github.com/craigahobbs/bare-script-py/commit/0619f5e) - cleanup barescript includes

## 5.0.1 (2026-07-29)

- [974e2f6](https://github.com/craigahobbs/bare-script-py/commit/974e2f6) - fix datetimeISOParse hour-24 handling for Python 3.13

## 5.0.0 (2026-07-29)

- [26a0c06](https://github.com/craigahobbs/bare-script-py/commit/26a0c06) - port schema-markdown to the include library, embed the include library source, and optimize the runtime

## 4.2.12 (2026-07-13

- [b3340f6](https://github.com/craigahobbs/bare-script-py/commit/b3340f6) - schema-markdown 1.3

## 4.2.11 (2026-07-13)

- [6da714a](https://github.com/craigahobbs/bare-script-py/commit/6da714a) - tighten schema-markdown dependency

## 4.2.10 (2026-06-29)

- [029979c](https://github.com/craigahobbs/bare-script-py/commit/029979c) - fix while-continue hang

## 4.2.9 (2026-06-29)

- [17893ff](https://github.com/craigahobbs/bare-script-py/commit/17893ff) - fix arrayIndexOf and arrayLastIndexOf empty array behavior, fix function expression parsing issue, and update skill

- [b0df079](https://github.com/craigahobbs/bare-script-py/commit/b0df079) - update documentation for elementModelRender library function

## 4.2.8 (2026-06-22)

- [8c4be75](https://github.com/craigahobbs/bare-script-py/commit/8c4be75) - implement function intrinsics for ~6% make test-include perf gain

## 4.2.7 (2026-06-12)

- [0a18883](https://github.com/craigahobbs/bare-script-py/commit/0a18883) - update baredoc application to separate builtin and include functions

## 4.2.6 (2026-06-10)

- [34e14f3](https://github.com/craigahobbs/bare-script-py/commit/34e14f3) - Re-port runtime_c.c using claude-fable-5 for 2x performance improvement. Added free-threaded Python support.

## 4.2.5 (2026-06-09)

- [42fa6b5](https://github.com/craigahobbs/bare-script-py/commit/42fa6b5) - fix numberToString\(0\)

## 4.2.4 (2026-06-09)

- [2242b46](https://github.com/craigahobbs/bare-script-py/commit/2242b46) - convert integer library arguments to int

## 4.2.3 (2026-06-09)

- [d3bf579](https://github.com/craigahobbs/bare-script-py/commit/d3bf579) - improve dataTableMarkdown to more-fully implement data table options

## 4.2.2 (2026-06-04)

- [38bc6fb](https://github.com/craigahobbs/bare-script-py/commit/38bc6fb) - eliminate dataSort debug logging for field-only sort orders

## 4.2.1 (2026-05-27)

- [a309f98](https://github.com/craigahobbs/bare-script-py/commit/a309f98) - add markdownUp.bare windowKeyState and windowPlaySound functions

## 4.2.0 (2026-05-26)

- [ab8b2c9](https://github.com/craigahobbs/bare-script-py/commit/ab8b2c9) - use css light-dark function in markdown.css, improve printing

## 4.1.11 (2026-05-23)

- [ace0dd1](https://github.com/craigahobbs/bare-script-py/commit/ace0dd1) - fix markdown.css issues, fix doc links

## 4.1.9 (2026-05-22)

- [0edf49d](https://github.com/craigahobbs/bare-script-py/commit/0edf49d) - markdown.css fixes and improvements

## 4.1.8 (2026-05-22)

- [2b7e7c7](https://github.com/craigahobbs/bare-script-py/commit/2b7e7c7) - improve markdownElements code block copy link

- [3ae4039](https://github.com/craigahobbs/bare-script-py/commit/3ae4039) - markdown.css - use pure white/black for print

- [f4f0b50](https://github.com/craigahobbs/bare-script-py/commit/f4f0b50) - markdown.css fixes and improvements

## 4.1.5 (2026-05-21)

- [b04bb75](https://github.com/craigahobbs/bare-script-py/commit/b04bb75) - optimize markdownElements.bare and markdownParser.bare

## 4.1.4 (2026-05-20)

- [5d83122](https://github.com/craigahobbs/bare-script-py/commit/5d83122) - optimize data.bare, dataLineChart.bare, dataTable.bare, and qrcode.bare

- [b1021bd](https://github.com/craigahobbs/bare-script-py/commit/b1021bd) - optimize qrcode.bare

## 4.1.3 (2026-05-15)

- [a715a5f](https://github.com/craigahobbs/bare-script-py/commit/a715a5f) - optimize parser.py for ~20% performance improvement

## 4.1.2 (2026-05-15)

- [c452e94](https://github.com/craigahobbs/bare-script-py/commit/c452e94) - minor runtime optimizations

## 4.1.1 (2026-05-14)

- [97f80bf](https://github.com/craigahobbs/bare-script-py/commit/97f80bf) - run make runtime-optimize for 20% performance improvement

## 4.1.0 (2026-05-13)

- [2881c7d](https://github.com/craigahobbs/bare-script-py/commit/2881c7d) - add C runtime for 3-8x perf improvement

- [f7741a2](https://github.com/craigahobbs/bare-script-py/commit/f7741a2) - move default_max_statements to runtime

## 4.0.3 (2026-04-25)

- [34087ef](https://github.com/craigahobbs/bare-script-py/commit/34087ef) - dataLineChart.bare uses documentFontSize if available

- [4d4536a](https://github.com/craigahobbs/bare-script-py/commit/4d4536a) - simplify value_boolean

- [fce8886](https://github.com/craigahobbs/bare-script-py/commit/fce8886) - simplify value_boolean

## 4.0.2 (2026-04-24)

- [5936abe](https://github.com/craigahobbs/bare-script-py/commit/5936abe) - define dataLineChart option fontSize in pixels

## 4.0.1 (2026-04-23)

- [c41098e](https://github.com/craigahobbs/bare-script-py/commit/c41098e) - update baredocCLI docs

- [29e15a8](https://github.com/craigahobbs/bare-script-py/commit/29e15a8) - fix fetchSystem on windows

## 4.0.0 (2026-04-23)

- [8adb6d3](https://github.com/craigahobbs/bare-script-py/commit/8adb6d3)

  BareScript 4.0 migrates built-in functions to the BareScript include library in an effort to further
  reduce the effort of porting the BareScript runtime. This breaks backwards compatibility, but in
  most cases is fixed with the addition of one or more system includes.

  - migrate builtin data functions to data.bare

  - migrate MarkdownUp builtin dataLineChart to dataLineChart.bare

  - migrate MarkdownUp builtin dataTable to dataTable.bare

  - migrate MarkdownUp draw functions to draw.bare

  - migrate MarkdownUp markdown functions to markdown.bare

  - add markdownParser.bare and markdownElements.bare

  - add bare -l argument to render MarkdownUp applications as HTML

## 3.8.23 (2026-04-07)

- [4dcbe8c](https://github.com/craigahobbs/bare-script-py/commit/4dcbe8c) - revert prior change to barescriptEvaluateExpression

## 3.8.22 (2026-04-04)

- [850e6bf](https://github.com/craigahobbs/bare-script-py/commit/850e6bf) - fix regexNew backref fixup

## 3.8.21 (2026-04-03)

- [4e847f0](https://github.com/craigahobbs/bare-script-py/commit/4e847f0) - improve barescriptEvaluateExpression, fix regex backref syntax

## 3.8.20 (2026-03-18)

- [b7d889f](https://github.com/craigahobbs/bare-script-py/commit/b7d889f) - update doc comment

- [3c686d8](https://github.com/craigahobbs/bare-script-py/commit/3c686d8) - add the barescriptParseExpression and barescriptEvaluateExpression functions

## 3.8.19 (2026-03-17)

- [4c568eb](https://github.com/craigahobbs/bare-script-py/commit/4c568eb) - add stringSplitLines library function

- [1c08c9c](https://github.com/craigahobbs/bare-script-py/commit/1c08c9c) - use stringCharAt where applicable

## 3.8.18 (2026-01-26)

- [8199f75](https://github.com/craigahobbs/bare-script-py/commit/8199f75) - add mathE function

- [0424908](https://github.com/craigahobbs/bare-script-py/commit/0424908) - markdownUp.bare - update windowClipboard write documentation

## 3.8.17 (2026-01-08)

- [9fe60f1](https://github.com/craigahobbs/bare-script-py/commit/9fe60f1) - add elementModel.bare, qrcodeElements

- [e0b9998](https://github.com/craigahobbs/bare-script-py/commit/e0b9998) - improve qrcode.bare

- [4231f51](https://github.com/craigahobbs/bare-script-py/commit/4231f51) - improve qrcodeMatrix

## 3.8.16 (2025-12-18)

- [c395d30](https://github.com/craigahobbs/bare-script-py/commit/c395d30) - add qrcode.bare

## 3.8.15 (2025-12-15)

- [2cebd86](https://github.com/craigahobbs/bare-script-py/commit/2cebd86) - add arrayReverse, numberToString, stringEncode, and stringDecode library functions

## 3.8.14 (2025-12-13)

- [c486076](https://github.com/craigahobbs/bare-script-py/commit/c486076) - fix stringSplit with empty separator

- [3e7f1a4](https://github.com/craigahobbs/bare-script-py/commit/3e7f1a4) - improve number parsing test

## 3.8.13 (2025-12-02)

- [e88d3d4](https://github.com/craigahobbs/bare-script-py/commit/e88d3d4) - diff.bare improvements

## 3.8.12 (2025-12-01)

- [5200ca8](https://github.com/craigahobbs/bare-script-py/commit/5200ca8) - ArgumentParser color=False

## 3.8.11 (2025-11-24)

- [92177aa](https://github.com/craigahobbs/bare-script-py/commit/92177aa) - improve baredoc.bare single-page load performance

## 3.8.10 (2025-11-21)

- [5762982](https://github.com/craigahobbs/bare-script-py/commit/5762982) - markdownUp.bare: remove schemaElements, add markdownElements

## 3.8.9 (2025-11-19)

- [e007533](https://github.com/craigahobbs/bare-script-py/commit/e007533) - simplify schemaDocMain, combine schemaDocApp.bare with schemaDoc.bare

## 3.8.8 (2025-11-19)

- [820f0f8](https://github.com/craigahobbs/bare-script-py/commit/820f0f8) - add schemaDoc.bare and schemaDocApp.bare

- [797445b](https://github.com/craigahobbs/bare-script-py/commit/797445b) - add tests for if/jump with non-boolean expression

## 3.8.6 (2025-11-14)

- [ae70305](https://github.com/craigahobbs/bare-script-py/commit/ae70305) - improve dataTableMarkdown field value newline handling

## 3.8.5 (2025-11-06)

- [9d08691](https://github.com/craigahobbs/bare-script-py/commit/9d08691) - fix include library linter warnings

## 3.8.4 (2025-11-06)

- [e757476](https://github.com/craigahobbs/bare-script-py/commit/e757476) - add missing include in args.bare

## 3.8.3 (2025-11-06)

- [5cfa4e4](https://github.com/craigahobbs/bare-script-py/commit/5cfa4e4) - improve include debug linting

## 3.8.2 (2025-11-05)

- [da991bb](https://github.com/craigahobbs/bare-script-py/commit/da991bb) - improved include library integration

## 3.8.1 (2025-10-30)

- [6b6f658](https://github.com/craigahobbs/bare-script-py/commit/6b6f658) - add arrayFlat depth argument

## 3.8.0 (2025-10-29)

- [625ee65](https://github.com/craigahobbs/bare-script-py/commit/625ee65) - add bare -x argument \(static analysis with unknown global check\)

## 3.7.6 (2025-10-23)

- [ec7d2ae](https://github.com/craigahobbs/bare-script-py/commit/ec7d2ae) - fix static analysis error messages

- [39e979a](https://github.com/craigahobbs/bare-script-py/commit/39e979a) - use string escapes

## 3.7.5 (2025-10-22)

- [d26c876](https://github.com/craigahobbs/bare-script-py/commit/d26c876) - update include library

## 3.7.4 (2025-10-21)

- [c1a5f99](https://github.com/craigahobbs/bare-script-py/commit/c1a5f99) - remove unecessary None check

- [93a9ac6](https://github.com/craigahobbs/bare-script-py/commit/93a9ac6) - improved static analysis warning messages

## 3.7.3 (2025-10-21)

- [8c09a8c](https://github.com/craigahobbs/bare-script-py/commit/8c09a8c) - improved static analysis warning messages

- [5fdb61b](https://github.com/craigahobbs/bare-script-py/commit/5fdb61b) - improve parser error messages

## 3.7.2 (2025-10-20)

- [973484e](https://github.com/craigahobbs/bare-script-py/commit/973484e) - use barescript object syntax

- [1a8f833](https://github.com/craigahobbs/bare-script-py/commit/1a8f833) - update include library

## 3.7.1 (2025-10-18)

- [3ee7931](https://github.com/craigahobbs/bare-script-py/commit/3ee7931) - fix string escape issue

## 3.7.0 (2025-10-18)

- [7358c64](https://github.com/craigahobbs/bare-script-py/commit/7358c64) - JSON object syntax, array syntax, and string escapes

- [d5b8932](https://github.com/craigahobbs/bare-script-py/commit/d5b8932) - add arrayFlat library function

- [4bff61c](https://github.com/craigahobbs/bare-script-py/commit/4bff61c) - minor runtime coverage optimization

## 3.6.0 (2025-10-15)

- [17013b3](https://github.com/craigahobbs/bare-script-py/commit/17013b3) - add coverage support

## 3.5.5 (2025-09-26)

- [e15620b](https://github.com/craigahobbs/bare-script-py/commit/e15620b) - fix numberParseInt issue

## 3.5.4 (2025-09-25)

- [69c8d50](https://github.com/craigahobbs/bare-script-py/commit/69c8d50) - fix blank return statement end-of-line comments

## 3.5.3 (2025-09-25)

- [260c1bc](https://github.com/craigahobbs/bare-script-py/commit/260c1bc) - allow end-of-line comments

## 3.5.2 (2025-09-25)

- [9ff49b5](https://github.com/craigahobbs/bare-script-py/commit/9ff49b5) - update include library \(pager.bare keyboard commands\)

## 3.5.1 (2025-09-24)

- [c4fa94e](https://github.com/craigahobbs/bare-script-py/commit/c4fa94e) - update include library

## 3.5.0 (2025-09-24)

- [b32ee00](https://github.com/craigahobbs/bare-script-py/commit/b32ee00) - sync with bare-script-js

- [cd2f4d6](https://github.com/craigahobbs/bare-script-py/commit/cd2f4d6) - add bitwise operators, add hex numeric literals, fix bugs

## 3.4.0 (2025-08-21)

- [87bf278](https://github.com/craigahobbs/bare-script-py/commit/87bf278) - use urllib3 connection pool in builtin fetch functions

## 3.3.3 (2025-06-01)

- [1c1071a](https://github.com/craigahobbs/bare-script-py/commit/1c1071a) - eliminate include library .mds files

## 3.3.2 (2025-05-09)

- [a4b27dc](https://github.com/craigahobbs/bare-script-py/commit/a4b27dc) - add Python 3.14

## 3.3.1 (2025-04-30)

- [fffd45e](https://github.com/craigahobbs/bare-script-py/commit/fffd45e) - simplify native function calls

## 3.3.0 (2025-03-31)

- [c0a1c85](https://github.com/craigahobbs/bare-script-py/commit/c0a1c85) - eliminate use of .mds

## 3.2.1 (2025-03-31)

- [b0d0ed4](https://github.com/craigahobbs/bare-script-py/commit/b0d0ed4) - update markdown-up include

- [2b18a9a](https://github.com/craigahobbs/bare-script-py/commit/2b18a9a) - remove setup.cfg license classifier

## 3.2.0 (2025-03-20)

- [b31f4d9](https://github.com/craigahobbs/bare-script-py/commit/b31f4d9) - JSON-serialize function values

- [3ace90b](https://github.com/craigahobbs/bare-script-py/commit/3ace90b) - deep compare for object values

## 3.1.1 (2025-03-03)

- [2da0ae8](https://github.com/craigahobbs/bare-script-py/commit/2da0ae8) - fix system bare CLI system includes on Windows

## 3.1.0 (2025-02-25)

- [8448018](https://github.com/craigahobbs/bare-script-py/commit/8448018) - include MarkdownUp include library in package and add -m argument

## 3.0.16 (2024-11-08)

- [c882e9e](https://github.com/craigahobbs/bare-script-py/commit/c882e9e) - update schema-markdown usage

## 3.0.15 (2024-11-02)

- [ddfbe0d](https://github.com/craigahobbs/bare-script-py/commit/ddfbe0d) - add arrayDelete function

## 3.0.14 (2024-10-02)

- [249cb0b](https://github.com/craigahobbs/bare-script-py/commit/249cb0b) - add Python 3.13, remove Python 3.8 \(end-of-life\)

- [65c9759](https://github.com/craigahobbs/bare-script-py/commit/65c9759) - update markdown-up stub

## 3.0.13 (2024-09-23)

- [8d409b4](https://github.com/craigahobbs/bare-script-py/commit/8d409b4) - - eliminate `extra` argument from urlEncode and urlEncodeComponent - fail function calls with too many arguments

## 3.0.12 (2024-09-21)

- [44d3074](https://github.com/craigahobbs/bare-script-py/commit/44d3074) - fix urlEncode and urlEncodeComponent for plus character

## 3.0.11 (2024-05-02)

- [022773a](https://github.com/craigahobbs/bare-script-py/commit/022773a) - all library urls are now absolute since they can be included elsewhere

## 3.0.10 (2024-04-03)

- [86aa06d](https://github.com/craigahobbs/bare-script-py/commit/86aa06d) - convert docs to markdown

## 3.0.9 (2024-04-02)

- [cfa4488](https://github.com/craigahobbs/bare-script-py/commit/cfa4488) - fix lint_script issue

## 3.0.8 (2024-03-30)

- [20e6954](https://github.com/craigahobbs/bare-script-py/commit/20e6954) - improved library function argument validation

## 3.0.7 (2024-03-19)

- [0efb82d](https://github.com/craigahobbs/bare-script-py/commit/0efb82d) - fix datetimeNew for extra float days

## 3.0.6 (2024-03-19)

- [27224a8](https://github.com/craigahobbs/bare-script-py/commit/27224a8) - handle datetime.date objects since they can be created by schema validation

## 3.0.5 (2024-03-15)

- [bd28818](https://github.com/craigahobbs/bare-script-py/commit/bd28818) - add bare cli no-scripts test

## 3.0.4 (2024-03-14)

- [df85155](https://github.com/craigahobbs/bare-script-py/commit/df85155) - add dataValidate csv argument

## 3.0.3 (2024-03-14)

- [a8fe883](https://github.com/craigahobbs/bare-script-py/commit/a8fe883) - datetime improvements

## 3.0.2 (2024-03-13)

- [9fbc216](https://github.com/craigahobbs/bare-script-py/commit/9fbc216) - fix bad f-string

## 3.0.1 (2024-03-12)

- [fb4dc11](https://github.com/craigahobbs/bare-script-py/commit/fb4dc11) - datetime iso format now uses local timezone

## 3.0.0 (2024-03-11)

- [8e1b3eb](https://github.com/craigahobbs/bare-script-py/commit/8e1b3eb) - bare-script for Python initial release
