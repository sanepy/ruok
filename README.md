<div align="center">

# ruok
## (Are You Ok?)

Use sane error handling in your Python projects.

With 0 transitive dependencies and ~600 lines of code.

</div>

### Why / Problem
1. Python's try/except is an anti-pattern. The only reasonable way to approach errors
   is using errors-as-values. Just like all next-generation languages (Rust, Zig,
   etc.).
2. Having said that, the solution cannot be too non-pythonic. The language allows you
   to do only so much with its syntax and onboarding new people to this approach should
   be effortless. There should be one clean way to do things, not a plethora of options
   ported from another language that was built on different foundations.

<div align="center">
<img src="docs/screenshots/out/hook.svg">
</div>

### Solution
A KISS, zero-dependency library that lets you write expressive code with the fewest
new characters needed. (It also happens to neatly remove nested indentation.)


### Simple example
<div align="center">
From:
</div>

```python
def get_user(db_path: Path, user_id: int) -> UserSchema | None:
  try:
    with closing(sqlite3.connect(db_path)) as con:
      row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return UserSchema(row) if row else None  # what happened?
  except Exception as e:
    return None  # what happened?

user: UserSchema | None = get_user(Path("app.db"), 1)
# Can the function raise?? Should I wrap it in try/except, what should I except,
# plain Exception? If it fails, I, the caller, should describe why it failed?
# That does not make sense.
# ...
if user is not None:
  user.do_stuff()
else:
  log("Something went wrong")  # what happened?
# Did I remember to check the output? I'm not forced to handle both cases. What does
# None represent? What do I present in the logs / to the user. Some message that I
# create in some if/else block that is unconnected to the original call site? The
# function that failed should tell me what failed.
```
<div align="center">
To (using results / errors-as-values):
</div>

```python
from ruok import RE, catch, is_ok

@catch
def get_user(db_path: Path, user_id: int) -> UserSchema:
  with closing(sqlite3.connect(db_path)) as con:
    row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
  if row is None:
    raise LookupError(f"no user with id {user_id}")
  return UserSchema(row)

r_user: RE[UserSchema] = get_user(Path("app.db"), 1) # Same as Res[UserSchema, Exception]

if is_ok(r_user):
  r_user.ok().do_stuff()  # a UserSchema.do_stuff()
else:
  log(r_user.err())  # an Exception with a traceback. The error can be easily inspected.
```

`RE[UserSchema]` is just an alias for `Res[UserSchema, Exception]` which makes it
more concise. You can put arbitrary data into a result (e.g., `Res[int, str]`), but
you should probably just stick with exceptions, so there is an alias for it. You lose
most of the error's structure and identity when you switch to strings. Custom error
values work too (e.g., `NamedTuple`).

And `Res[UserSchema, Exception]` is just an alias for `Ok[UserSchema] | Err[Exception]`.
```python
type Res[T, E] = Ok[T] | Err[E]
type RE[T] = Ok[T] | Err[Exception]
```

You can specify which exceptions you want to catch. The default is `Exception`.
```python
@catch(ValueError, KeyError)
```
The result in this case is narrowed to `Res[T, ValueError | KeyError]`, a subtype of
`Res[T, Exception]` / `RE[T]`.

This is already enough to deal with many error-handling Python issues.  
However, `@catch` alone does not compose. The example above would get a bit too
verbose when dealing with many chained functions.  
This is where `.q()` gets introduced:

### .q(), or the Python child of Rust's `.unwrap` and `?`
Unlike in Rust, there is no `unwrap`, which is useful for moving fast.  
Equivalently, unlike in Zig, there is no `catch unreachable` or `.?`, which are
similar.

Unlike in Rust (unfortunately), there is no `?` operator, which propagates the error
(Early return of the error from the current function).  
Equivalently, unlike in Zig, there is no `try`.

But we can actually get close, even though Python physically cannot support these.

`.q()` is named after the question mark operator `?`.

It gives you the `Ok` value back if the `Res` is an `Ok` variant. If it's an `Err`
variant, it raises `EarlyReturn`, packing the error value inside.

If there is no `@catch`, then it works like `.unwrap()`. However, since `EarlyReturn`
is a subclass of `Exception`, if there is a `@catch` decorator enclosing the
function, then it propagates the error, as close as we can get to Rust's `?`!
(Believe me, I tried. Python has no statically enforced exception signatures, so its
type system cannot verify that propagated errors match the enclosing function’s
result type. A lot of thought went into this.)

That makes it incredibly composable, because `@catch` is also used to deal with
"normal" errors / exceptions that arise.
```python
from ruok import RE, catch, is_ok

@catch
def get_user(db_path: Path, user_id: int) -> UserSchema:
  with closing(sqlite3.connect(db_path)) as con:
    row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
  if row is None:
    raise LookupError(f"no user with id {user_id}")
  return UserSchema(row)

@catch(ValueError)
def update_user_id_impure(initial_user_id: int) -> int:
  # Do something that can fail and raise ValueError
  return initial_user_id + 1

@catch
def turn_user_to_number_impure(user: UserSchema) -> int:
  # Do something that can fail
  return user.hopefully_force_to_say_a_number()

@catch
def lucky_number_pipeline(user_id: int) -> int:
  # ...
  updated_user_id: int = update_user_id_impure(user_id).q()  # <-
  user: UserSchema = get_user(Path("app.db"), updated_user_id).q()  # <-
  # ...
  return turn_user_to_number_impure(user).q()  # <-

def main(user_id: int) -> None:
  r_lucky_number: RE[int] = lucky_number_pipeline(user_id)

  if is_ok(r_lucky_number):
    print(f"Your lucky number is {r_lucky_number.ok()}")
  else:
    print(f"Problem and its location: {r_lucky_number.err()}")
```

Linearity, simplicity, no unnecessary indentation.  
Happy path is clearly visible.  
Error path is clearly visible.  
Railway Oriented Programming, happy, flourishing.  
Total predictability.

## The last step

What is left is neatly dealing with displaying those errors at the entry to your
program. You wouldn't want to actually write your `main` function like in the example
above. We need something similar to `.q()`, but it should take care of displaying the
error on top of catching it.

You just write:
```python
from ruok import display_error

@display_error
def main(user_id: int) -> None:
  print(f"Your lucky number is {lucky_number_pipeline(user_id).q()}")
```

It either prints:
<div align="center">

```txt
Your lucky number is 39
```
</div>

Or something like this, depending on the error:
<div align="center">
<img src="docs/screenshots/out/lucky_number_pipeline_fail.svg">
</div>

An example of a more elaborate error:
<div align="center">
<img src="docs/screenshots/out/more_elaborate_error.svg">
</div>
