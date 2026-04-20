"""Redirecting writing

If using a library that can print messages to the console, editing the library
by  replacing `print()` with `tqdm.write()` may not be desirable.
In that case, redirecting `sys.stdout` to `tqdm.write()` is an option.

To redirect `sys.stdout`, create a file-like class that will write
any input string to `tqdm.write()`, and supply the arguments
`file=sys.stdout, dynamic_ncols=True`.

A reusable context manager is available as ``tqdm.contrib.tqdm_redirect``.
It can also optionally redirect Python logging via the ``loggers`` parameter.
Write statistics (call count, bytes, lines) are tracked on the wrapper.

Multi-line writes are processed immediately — every complete line is flushed
via ``tqdm.write()`` in the same call, avoiding deferred output that could
interleave with the progress bar.

``tqdm.write()`` now avoids emitting a duplicate line ending when the
message already ends with the requested terminator.

Bar clearing during writes is destination-aware: progress bars are only
cleared when the write target and the bar share the same underlying file
descriptor, reducing unnecessary flicker in piped or redirected
environments.
"""
import logging
import sys
from time import sleep

from tqdm import tqdm
from tqdm.contrib import DummyTqdmFile, tqdm_redirect

LOG = logging.getLogger(__name__)


def some_fun(i):
    """Emit lines that include the iteration index."""
    words = "Fee, fi, fo,".split()
    print(f"{words[i]} (step {i})")


# Redirect stdout and stderr to tqdm.write() using the contrib utility.
# Multi-line output is handled line-by-line so the progress bar stays clean.
# Because bar clearing is destination-aware, bars on a different stream
# won't flicker when writing to a piped/redirected stdout.
with tqdm_redirect() as orig_stdout:
    # Keep a reference to the wrapper for statistics reporting
    wrapper = sys.stdout
    # tqdm needs the original stdout
    # and dynamic_ncols=True to autodetect console width
    for i in tqdm(range(3), file=orig_stdout, dynamic_ncols=True):
        some_fun(i)
        # Demonstrate that multi-line writes are processed immediately
        if i == 1:
            print("--- multi-line ---\nsecond line\nthird line")
        sleep(.5)

# Report write statistics gathered during the redirect session
if isinstance(wrapper, DummyTqdmFile):
    print(f"Redirect stats: {wrapper.write_count} writes, "
          f"{wrapper.chars_written} chars, "
          f"{wrapper.lines_flushed} lines flushed")

# Example with logging integration (uncomment to try):
# logging.basicConfig(level=logging.INFO)
# with tqdm_redirect(loggers=[logging.root]) as orig_stdout:
#     for i in tqdm(range(3), file=orig_stdout, dynamic_ncols=True):
#         LOG.info("Processing item %d", i)
#         sleep(.5)

# After the `with`, printing is restored
print("Done!")
