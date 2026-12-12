import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from ruok import catch, display_error

os.environ["COLUMNS"] = "90"


@dataclass
class UserSchema:
  id: int
  lucky_number: int


@catch
def get_user(db_path: Path, user_id: int) -> UserSchema:
  with closing(sqlite3.connect(db_path)) as con:
    row = con.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
  if row is None:
    raise LookupError(f"no user with id {user_id}")
  return UserSchema(row[0], row[1])


@catch
def update_user_id_impure(initial_user_id: int) -> int:
  return initial_user_id + 1


@catch
def turn_user_to_number_impure(user: UserSchema) -> int:
  return user.lucky_number


@catch
def lucky_number_pipeline(user_id: int) -> int:
  updated_user_id: int = update_user_id_impure(user_id).q()
  user: UserSchema = get_user(Path(":memory:"), updated_user_id).q()
  return turn_user_to_number_impure(user).q()


@display_error
def main(user_id: int) -> None:
  print(f"Your lucky number is {lucky_number_pipeline(user_id).q()}")


main(38)
