"""
Shared declarative base for every JobLens SQLAlchemy model.

Domain models live in the project root (models.py) and the auth
package imports this too — one metadata, one create_all() path.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
