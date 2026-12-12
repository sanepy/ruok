import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from ruok import catch, display_error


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


@display_error(show_propagation=False)
def main() -> None:
  user = get_user(Path(":memory:"), 1).q()
  print(user)


main()
