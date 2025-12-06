"""
Conftest for unit tests.

SQLAlchemy 2.0.20 is incompatible with Python 3.14 due to internal
class-definition changes. We mock it at the sys.modules level so that
app/__init__.py can be imported without error. All real database
interactions in the metrics tests are covered by MagicMock sessions.
"""
import sys
from unittest.mock import MagicMock


def _mock_sqlalchemy():
    """Inject SQLAlchemy mocks before app modules are imported."""
    if "sqlalchemy" in sys.modules and not isinstance(sys.modules["sqlalchemy"], MagicMock):
        # Already loaded real sqlalchemy — skip
        return

    # Make text() return the input SQL string so that session.execute
    # call_args contain the literal SQL (important for view-name assertions).
    def _text_passthrough(sql, *args, **kwargs):
        return sql

    sa_mock = MagicMock()
    sa_mock.text = _text_passthrough

    orm_mock = MagicMock()
    orm_mock.Session = object
    orm_mock.scoped_session = MagicMock(return_value=MagicMock())
    orm_mock.sessionmaker = MagicMock(return_value=MagicMock())

    sys.modules.setdefault("sqlalchemy", sa_mock)
    sys.modules.setdefault("sqlalchemy.orm", orm_mock)
    sys.modules.setdefault("sqlalchemy.engine", MagicMock())
    sys.modules.setdefault("sqlalchemy.exc", MagicMock())
    sys.modules.setdefault("sqlalchemy.sql", MagicMock())
    sys.modules.setdefault("sqlalchemy.pool", MagicMock())
    # Keep the top-level mock consistent
    sa_mock.orm = orm_mock
    sa_mock.create_engine = MagicMock(return_value=MagicMock())


_mock_sqlalchemy()
