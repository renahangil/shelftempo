"""Command arguments for PostgreSQL on the dedicated local Docker socket."""

CONTAINER = "shelftempo-serving"
DATABASE = "shelftempo_serving"
PSQL = [
    "docker",
    "exec",
    "-i",
    CONTAINER,
    "psql",
    "-X",
    "-qAt",
    "-v",
    "ON_ERROR_STOP=1",
    "-h",
    "/var/run/postgresql",
    "-U",
    DATABASE,
    "-d",
    DATABASE,
]


def variables(**values):
    """Pass values separately for psql's SQL-literal interpolation."""
    return [
        part for name, value in values.items() for part in ("-v", f"{name}={value}")
    ]
