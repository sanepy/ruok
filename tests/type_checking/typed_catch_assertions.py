"""Static assertions for typed `@catch` decorator."""

from collections.abc import Coroutine
from typing import Any, assert_type

from ruok import RE, Err, Ok, Res, catch


@catch(ValueError)
def f_sync() -> str:
  return ""


@catch(ValueError)
async def f_async() -> str:
  return ""


@catch(ValueError, KeyError)
def f_multi() -> str:
  return ""


@catch
def f_bare() -> str:
  return ""


@catch()
def f_empty() -> str:
  return ""


_ = assert_type(f_bare(), Ok[str] | Err[Exception])
_ = assert_type(f_empty(), Ok[str] | Err[Exception])
_re: RE[str] = f_sync()

_ = assert_type(f_sync(), Ok[str] | Err[ValueError])
_ = assert_type(f_multi(), Ok[str] | Err[ValueError | KeyError])
_ = assert_type(f_async(), Coroutine[Any, Any, Ok[str] | Err[ValueError]])
_res_val_err: Res[str, ValueError] = f_sync()
