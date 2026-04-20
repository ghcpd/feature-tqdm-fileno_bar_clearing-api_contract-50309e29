"""
Thin wrappers around common functions.

Subpackages contain potentially unstable extensions.
"""
import contextlib
import sys
from warnings import warn

from ..auto import tqdm as tqdm_auto
from ..std import TqdmDeprecationWarning, tqdm
from ..utils import ObjectWrapper

__author__ = {"github.com/": ["casperdcl"]}
__all__ = ['tenumerate', 'tzip', 'tmap', 'DummyTqdmFile', 'tqdm_redirect']


class DummyTqdmFile(ObjectWrapper):
    """Dummy file-like that will write to tqdm.

    Wraps a file object, buffering partial lines and forwarding complete
    lines via ``tqdm.write()`` to avoid overwriting progress bars.

    Attributes
    ----------
    write_count  : int
        Number of ``write()`` calls made.
    chars_written  : int
        Total characters/bytes passed to ``write()``.
    lines_flushed  : int
        Number of complete lines flushed to the underlying file.
    """

    def __init__(self, wrapped):
        super().__init__(wrapped)
        self._buf = []
        self._write_count = 0
        self._chars_written = 0
        self._lines_flushed = 0

    @property
    def write_count(self):
        return self._write_count

    @property
    def chars_written(self):
        return self._chars_written

    @property
    def lines_flushed(self):
        return self._lines_flushed

    def write(self, x, nolock=False):
        """Write ``x``, flushing all complete lines immediately.

        Handles multi-line input by processing every newline in a single
        call rather than deferring subsequent lines to later writes.

        Returns the number of characters/bytes in ``x``, matching the
        standard file-like ``write()`` contract.
        """
        self._write_count += 1
        self._chars_written += len(x)
        nl = b"\n" if isinstance(x, bytes) else "\n"
        blank = type(nl)()
        parts = x.split(nl)
        if len(parts) > 1:
            # Process every complete line (all elements except the last)
            for i, part in enumerate(parts[:-1]):
                if i == 0:
                    line = blank.join(self._buf + [part])
                    self._buf = []
                else:
                    line = part
                tqdm.write(line, end=nl,
                           file=self._wrapped, nolock=nolock)
                self._lines_flushed += 1
            # Buffer the remaining partial line after the last newline
            self._buf = [parts[-1]]
        else:
            self._buf.append(x)
        return len(x)

    def flush(self, nolock=False):
        """Flush the internal line buffer, writing pending content.

        Faithfully preserves the original content without adding extra
        newlines, ensuring redirected output matches byte-for-byte.
        """
        if self._buf:
            try:
                content = ''.join(self._buf)
                self._lines_flushed += content.count('\n')
                tqdm.write(content,
                           end='', file=self._wrapped, nolock=nolock)
            except (OSError, ValueError):
                pass
            self._buf = []

    def writelines(self, lines, nolock=False):
        """Write an iterable of strings/bytes."""
        for line in lines:
            self.write(line, nolock=nolock)

    def __del__(self):
        self.flush()


@contextlib.contextmanager
def tqdm_redirect(tqdm_class=tqdm, stdout=True, stderr=True, loggers=None):
    """Context manager redirecting console output to ``tqdm.write()``.

    Optionally also redirects Python ``logging`` handlers that write to
    the console, combining stdout/stderr redirect with logging redirect.

    Parameters
    ----------
    tqdm_class  : type, optional
        The tqdm class whose ``write`` method will be used [default: tqdm].
    stdout  : bool, optional
        Whether to redirect ``sys.stdout`` [default: True].
    stderr  : bool, optional
        Whether to redirect ``sys.stderr`` [default: True].
    loggers  : list of logging.Logger, optional
        If provided, console logging handlers on these loggers will be
        redirected through ``tqdm.write()``.  Requires ``tqdm.contrib.logging``.

    Yields
    ------
    orig_stdout  : the original ``sys.stdout`` before redirection.
    """
    orig_out, orig_err = sys.stdout, sys.stderr
    try:
        if stdout:
            sys.stdout = DummyTqdmFile(orig_out)
        if stderr:
            sys.stderr = DummyTqdmFile(orig_err)
        if loggers is not None:
            from .logging import logging_redirect_tqdm
            with logging_redirect_tqdm(loggers=loggers, tqdm_class=tqdm_class):
                yield orig_out
        else:
            yield orig_out
    except Exception as exc:
        raise exc
    finally:
        if stdout and isinstance(sys.stdout, DummyTqdmFile):
            sys.stdout.flush()
        if stderr and isinstance(sys.stderr, DummyTqdmFile):
            sys.stderr.flush()
        sys.stdout, sys.stderr = orig_out, orig_err


def builtin_iterable(func):
    """Returns `func`"""
    warn("This function has no effect, and will be removed in tqdm==5.0.0",
         TqdmDeprecationWarning, stacklevel=2)
    return func


def tenumerate(iterable, start=0, total=None, tqdm_class=tqdm_auto, **tqdm_kwargs):
    """
    Equivalent of `numpy.ndenumerate` or builtin `enumerate`.

    Parameters
    ----------
    tqdm_class  : [default: tqdm.auto.tqdm].
    """
    try:
        import numpy as np
    except ImportError:
        pass
    else:
        if isinstance(iterable, np.ndarray):
            return tqdm_class(np.ndenumerate(iterable), total=total or iterable.size,
                              **tqdm_kwargs)
    return enumerate(tqdm_class(iterable, total=total, **tqdm_kwargs), start)


def tzip(iter1, *iter2plus, **tqdm_kwargs):
    """
    Equivalent of builtin `zip`.

    Parameters
    ----------
    tqdm_class  : [default: tqdm.auto.tqdm].
    """
    kwargs = tqdm_kwargs.copy()
    tqdm_class = kwargs.pop("tqdm_class", tqdm_auto)
    yield from zip(tqdm_class(iter1, **kwargs), *iter2plus)


def tmap(function, *sequences, **tqdm_kwargs):
    """
    Equivalent of builtin `map`.

    Parameters
    ----------
    tqdm_class  : [default: tqdm.auto.tqdm].
    """
    for i in tzip(*sequences, **tqdm_kwargs):
        yield function(*i)
