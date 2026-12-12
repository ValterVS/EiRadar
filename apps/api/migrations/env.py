from alembic import context
from sqlalchemy import create_engine, pool

import eiradar.evidence.models  # noqa: F401 — register evidence metadata
from eiradar.accounts.models import Base
from eiradar.config import settings

url = str(settings().database_url)
if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
