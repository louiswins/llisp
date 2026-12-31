from pathlib import Path
from dataclasses import dataclass
from typing import Optional
from collections.abc import Iterator
import re
import subprocess
import sys

# TODO: add the ability to specify which tests to run on the commandline
TESTCASE_PATH = Path(__file__).parent / 'testcases'
DEFAULT_EXECUTABLE_PATH = Path(__file__).parent.parent / 'x64/Debug/llisp.exe'
llisp_exe = DEFAULT_EXECUTABLE_PATH

NAME_WIDTH = 60

REQUIREMENTS_PATTERN = re.compile('; expect: (.*)')

@dataclass
class Testcase:
    name: str
    category: Optional[str]
    file: Path
    expects: list[str]

def find_requirements(srcfile: Path) -> list[str]:
    source = srcfile.read_text()
    return REQUIREMENTS_PATTERN.findall(source)

def find_tests() -> Iterator[Testcase]:
    for t in TESTCASE_PATH.glob('**/*.llisp'):
        rel = t.relative_to(TESTCASE_PATH)
        parts = rel.parts
        category: Optional[str] = None
        if len(parts) > 1:
            category = '/'.join(parts[:-1])
        yield Testcase(t.stem, category, t, find_requirements(t))


def run_test(test: Testcase) -> list[str]:
    res = subprocess.run([llisp_exe, test.file], capture_output=True, text=True)
    failures: list[str] = []
    if res.returncode != 0:
        failures.append(f'Exited with {res.returncode}')
    if res.stderr:
        failures.append(f'Wrote to stderr:\n{res.stderr}')
    lines = res.stdout.splitlines()
    for i, line in enumerate(lines):
        if i >= len(test.expects):
            failures.append(f'Too much output: expected {len(test.expects)} lines, saw {len(lines)}')
            break
        if line != test.expects[i]:
            failures.append(f'Wrong output on line {i+1}:\nExpected: "{test.expects[i]}"\nSaw: "{line}"')
    if len(lines) < len(test.expects):
        failures.append(f'Too little output: expected {len(test.expects)} lines, saw {len(lines)}')

    return failures

if __name__ == '__main__':
    if len(sys.argv) > 1:
        llisp_exe = Path(sys.argv[1])

    if not llisp_exe.is_file():
        print(f'Executable {llisp_exe} is not a valid file.', file=sys.stderr)
        sys.exit(1)
    if not TESTCASE_PATH.is_dir():
        print(f'Could not find test cases in {TESTCASE_PATH}.', file=sys.stderr)
        sys.exit(1)

    tests: dict[Optional[str], dict[str, Testcase]] = {}
    for test in find_tests():
        if test.category not in tests:
            tests[test.category] = {}
        tests[test.category][test.name] = test

    num_failures = 0
    num_tests = 0
    for category, cases in tests.items():
        indent = ''
        if category is None:
            category = '<root tests>'
        print(f'{category}:')
        for name, case in cases.items():
            num_tests += 1
            if len(name) > NAME_WIDTH:
                name = name[:NAME_WIDTH - 3] + '...'
            name += ':'
            # +1 for the colon
            print(f'    {name.ljust(NAME_WIDTH + 1)} ', end='')
            sys.stdout.flush()

            failures = run_test(case)

            if not failures:
                print('PASSED')
            else:
                print('FAILED')
                num_failures += 1
                for fail in failures:
                    fl = fail.splitlines()
                    print('      - ' + fl[0])
                    for l in fl[1:]:
                        print('        ' + l)

        print()

    if num_failures:
        print(f'{num_tests-num_failures}/{num_tests} tests passed.')
        print(f'{num_failures} failures.')
        sys.exit(1)
    else:
        print(f'All tests passed ({num_tests}/{num_tests}).')
