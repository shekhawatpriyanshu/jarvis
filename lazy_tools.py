import importlib
from functools import wraps
from typing import Callable, Dict

_TOOL_CACHE: Dict[str, Callable] = {}

def lazy_import(path: str) -> Callable:
    """
    path format: 'module.submodule:function_name'
    """

    def wrapper(*args, **kwargs):
        if path not in _TOOL_CACHE:
            module_name, func_name = path.split(":")
            module = importlib.import_module(module_name)
            fn = getattr(module, func_name)
            _TOOL_CACHE[path] = fn

        return _TOOL_CACHE[path](*args, **kwargs)

    return wrapper


def lazy_tool(path: str):
    """
    Decorator for LiveKit tools
    """
    def decorator():
        fn = lazy_import(path)

        @wraps(fn)
        async def async_wrapper(*args, **kwargs):
            import asyncio
            return await asyncio.to_thread(fn, *args, **kwargs)

        return async_wrapper

    return decorator