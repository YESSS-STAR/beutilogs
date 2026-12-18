"""Report failures at synchronous, coroutine, and generator boundaries."""

import functools
import inspect

from .api import report


def watch(func):
    """Report an exception raised by a callable and re-raise it unchanged."""
    if inspect.iscoroutinefunction(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as exc:
                report(exc)
                raise
    elif inspect.isgeneratorfunction(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return (yield from func(*args, **kwargs))
            except Exception as exc:
                report(exc)
                raise
    elif inspect.isasyncgenfunction(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            generator = func(*args, **kwargs)
            try:
                value = await generator.__anext__()
                while True:
                    try:
                        sent = yield value
                    except GeneratorExit:
                        await generator.aclose()
                        raise
                    except BaseException as injected:
                        value = await generator.athrow(type(injected), injected, injected.__traceback__)
                    else:
                        value = await generator.asend(sent)
            except StopAsyncIteration:
                return
            except Exception as exc:
                report(exc)
                raise
    else:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                report(exc)
                raise
    return wrapper
