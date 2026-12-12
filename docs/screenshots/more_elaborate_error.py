import sqlite3

from ruok import display_error


class UserServiceError(Exception):
  """Raised when the user service cannot fulfil a request."""


def run_query(db_path: str) -> list[tuple[int, int]]:
  con = sqlite3.connect(db_path)
  return con.execute("SELECT * FROM users").fetchall()


def find_admins(db_path: str) -> list[tuple[int, int]]:
  try:
    return run_query(db_path)
  except sqlite3.Error as exc:
    raise UserServiceError("Could not load admin users") from exc


@display_error
def main() -> None:
  print(find_admins(":memory:"))


main()
