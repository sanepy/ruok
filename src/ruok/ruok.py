import inspect
import sys
from collections.abc import Callable, Coroutine
from functools import wraps
from types import TracebackType
from typing import (
  Any,
  Never,
  Protocol,
  TypeIs,
  cast,
  final,
  overload,
  override,
)

from ruok._error_displayer import error_displayer


@final
class Ok[T]:
  """A value that indicates success, storing arbitrary data for the return value."""

  __slots__ = ("_value",)
  __match_args__ = ("_value",)

  def __init__(self, value: T) -> None:
    self._value = value

  @override
  def __repr__(self) -> str:
    return f"Ok({self._value!r})"

  @override
  def __eq__(self, other: object) -> bool:
    return isinstance(other, Ok) and self._value == other._value

  def ok(self) -> T:
    return self._value

  def q(self) -> T:
    return self._value


@final
class Err[E]:
  """A value that indicates failure, storing arbitrary data for the error."""

  __slots__ = ("_value",)
  __match_args__ = ("_value",)

  def __init__(self, value: E) -> None:
    self._value = value

  @override
  def __repr__(self) -> str:
    return f"Err({self._value!r})"

  @override
  def __eq__(self, other: object) -> bool:
    return isinstance(other, Err) and self._value == other._value

  def err(self) -> E:
    return self._value

  def q(self) -> Never:
    err = self.err()
    if isinstance(err, BaseException) and not isinstance(err, Exception):
      raise err
    raise EarlyReturn(err) from (err if isinstance(err, Exception) else None)


type Res[T, E] = Ok[T] | Err[E]
type RE[T] = Ok[T] | Err[Exception]


def is_ok[T, E](result: Res[T, E]) -> TypeIs[Ok[T]]:
  return isinstance(result, Ok)


def is_err[T, E](result: Res[T, E]) -> TypeIs[Err[E]]:
  return isinstance(result, Err)


class EarlyReturn(Exception):
  pass


class _CatchProtocol[E: Exception](Protocol):
  @overload
  def __call__[**P, T](  # pyright: ignore[reportOverlappingOverload]
    self,
    f: Callable[P, Coroutine[Any, Any, T]],
  ) -> Callable[P, Coroutine[Any, Any, Res[T, E]]]: ...

  @overload
  def __call__[**P, T](
    self,
    f: Callable[P, T],
  ) -> Callable[P, Res[T, E]]: ...

  def __call__(
    self,
    f: Callable[..., object],
  ) -> Callable[..., object]: ...


@overload
def catch() -> _CatchProtocol[Exception]: ...


@overload
def catch[E: Exception](
  *exceptions: type[E],
) -> _CatchProtocol[E]: ...


@overload
def catch[**P, T](  # pyright: ignore[reportOverlappingOverload]
  f: Callable[P, Coroutine[Any, Any, T]],
  /,
) -> Callable[P, Coroutine[Any, Any, RE[T]]]: ...


@overload
def catch[**P, T](f: Callable[P, T], /) -> Callable[P, RE[T]]: ...


def catch(*exceptions_or_func: object) -> object:
  """Decorator that makes a callable return a value-or-exception result.

  The result is `Ok(value)` on success and `Err(exc)` when a caught
  exception is raised. Used bare (`@catch`), it catches `Exception` and
  the result is `RE[T]`, that is `Res[T, Exception]`. With specific
  exception types (`@catch(ValueError, KeyError)`), only those are caught
  and the result is `Res[T, ValueError | KeyError]`; anything else
  propagates.

  Args:
    exceptions: Exception types to catch. Defaults to `Exception`.

  Returns:
    A decorator capable of wrapping both sync and async callables.
  """
  bare_catch_s_func: Callable[..., object] | None = None

  match exceptions_or_func:
    case (f,) if callable(f) and not (
      isinstance(f, type) and issubclass(f, BaseException)
    ):
      excs: tuple[type[Exception], ...] = (Exception,)
      # Cast needed because non-exception classes are typed as type[Unknown]
      bare_catch_s_func = cast("Callable[..., object]", f)
    case _:
      excs = cast("tuple[type[Exception], ...]", exceptions_or_func) or (Exception,)

  def _decorator(f: Callable[..., object]) -> Callable[..., object]:
    if inspect.iscoroutinefunction(f):

      @wraps(f)
      async def async_wrapper(*args: object, **kwargs: object) -> RE[object]:
        try:
          return Ok(await cast("Coroutine[Any, Any, object]", f(*args, **kwargs)))
        except excs as exc:
          return Err(exc)

      return async_wrapper

    @wraps(f)
    def sync_wrapper(*args: object, **kwargs: object) -> RE[object]:
      try:
        return Ok(f(*args, **kwargs))
      except excs as exc:
        return Err(exc)

    return sync_wrapper

  if bare_catch_s_func is not None:
    return _decorator(bare_catch_s_func)

  # Cast needed because iscoroutinefunction dispatch is runtime
  return cast("_CatchProtocol[Exception]", _decorator)


class _DisplayErrorProtocol(Protocol):
  def __call__[**P, T](
    self,
    f: Callable[P, T],
  ) -> Callable[P, T]: ...


@overload
def display_error[**P, T](
  f: Callable[P, T],
  /,
) -> Callable[P, T]: ...


@overload
def display_error(
  *,
  handler: Callable[[Exception], None] | None = None,
  displayer: Callable[[Exception], None] | None = None,
  strip_early_returns: bool = True,
  show_propagation: bool = True,
  raw_raise: bool = False,
  catch_keyboard_interrupt: bool = True,
  color: bool | None = None,
  border: bool = True,
) -> _DisplayErrorProtocol: ...


def display_error(
  f: Callable[..., object] | None = None,
  /,
  *,
  handler: Callable[[Exception], None] | None = None,
  displayer: Callable[[Exception], None] | None = None,
  strip_early_returns: bool = True,
  show_propagation: bool = True,
  raw_raise: bool = False,
  catch_keyboard_interrupt: bool = True,
  color: bool | None = None,
  border: bool = True,
) -> object:
  """Decorator that renders exceptions.

  Intended to wrap the program's top-level entry point (e.g., `main()`)

  Args:
    handler: Callback for side effects (e.g., logging or telemetry).
    displayer: Renderer to override the built-in ANSI terminal output.
    strip_early_returns: Traverses the exception chain and
      strips `EarlyReturn` exceptions.
    show_propagation: Renders an additional footer trace detailing
      each frame where an `EarlyReturn` was propagated.
    raw_raise: Disables exception interception and lets errors propagate normally.
    catch_keyboard_interrupt: When `True` (default), catches `KeyboardInterrupt`,
      renders a minimal panel, and exits with code `130` (128 + SIGINT). When
      `False`, the interrupt propagates untouched.
    color: Force-enables (`True`) or disables (`False`) ANSI color output. When
      `None`, auto-detects support via TTY checks and `NO_COLOR`/`FORCE_COLOR`
      environment variables.
    border: Renders the output inside an ANSI border panel. When `False`,
      prints the content lines bare.

  Returns:
    A decorator capable of wrapping both sync and async callables.
  """

  def _handle_exception(exc: Exception) -> None:
    if strip_early_returns:

      def _strip_early_returns(
        exc: Exception,
      ) -> tuple[Exception, list[TracebackType]]:
        seen: set[int] = set()
        hops: list[TracebackType] = []

        while isinstance(exc, EarlyReturn) and id(exc) not in seen:
          seen.add(id(exc))
          if exc.__traceback__ is not None:
            hops.append(exc.__traceback__)
          # .q() links layers through __cause__, hand-raised wraps through the payload.
          if exc.__cause__ is not None:
            # Cast needed because __cause__ is typed BaseException | None,
            # but only Exception payloads can be chained via Err(...).q().
            exc = cast("Exception", exc.__cause__)
          elif exc.args and isinstance(exc.args[0], Exception):
            exc = exc.args[0]
          else:
            break

        return exc, hops

      cleaned, hops = _strip_early_returns(exc)
    else:
      cleaned, hops = exc, ()

    if handler is not None:
      try:
        handler(cleaned)
      except Exception as handler_exc:
        handler_exc.__suppress_context__ = True
        _ = sys.stderr.write("Custom handler raised an exception:\n")
        error_displayer(handler_exc, color=color, border=border)
        _ = sys.stderr.write("Original exception:\n")

    if displayer is not None:
      try:
        displayer(cleaned)
      except Exception as displayer_exc:
        displayer_exc.__suppress_context__ = True
        _ = sys.stderr.write("Custom displayer raised an exception:\n")
        error_displayer(displayer_exc, color=color, border=border)
        _ = sys.stderr.write("Original exception:\n")
        error_displayer(
          cleaned,
          hops,
          color=color,
          show_propagation=show_propagation,
          border=border,
        )
    else:
      error_displayer(
        cleaned,
        hops,
        color=color,
        show_propagation=show_propagation,
        border=border,
      )

  def _handle_keyboard_interrupt() -> None:
    # The tty echoes ^C on SIGINT; start the panel on a fresh line.
    if sys.stderr.isatty():
      _ = sys.stderr.write("\n")
    error_displayer(KeyboardInterrupt(), color=color, border=border)

  def _decorator(
    f: Callable[..., object],
  ) -> Callable[..., object]:
    if raw_raise:
      return f

    if inspect.iscoroutinefunction(f):

      @wraps(f)
      async def async_wrapper(*args: object, **kwargs: object) -> object:
        try:
          return await cast("Coroutine[Any, Any, object]", f(*args, **kwargs))
        except KeyboardInterrupt:
          if catch_keyboard_interrupt:
            _handle_keyboard_interrupt()
            sys.exit(130)
          raise
        except Exception as exc:
          _handle_exception(exc)
          sys.exit(1)

      return async_wrapper

    @wraps(f)
    def sync_wrapper(*args: object, **kwargs: object) -> object:
      try:
        return f(*args, **kwargs)
      except KeyboardInterrupt:
        if catch_keyboard_interrupt:
          _handle_keyboard_interrupt()
          sys.exit(130)
        raise
      except Exception as exc:
        _handle_exception(exc)
        sys.exit(1)

    return sync_wrapper

  if f is not None:
    return _decorator(f)

  return cast("_DisplayErrorProtocol", _decorator)
