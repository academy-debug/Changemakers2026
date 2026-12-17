from sqlalchemy import create_engine, inspect, text


def test_column_migrations_add_missing_columns_and_are_idempotent(monkeypatch):
    import app.database as database

    migration_engine = create_engine("sqlite:///:memory:")
    with migration_engine.begin() as conn:
        conn.execute(text("CREATE TABLE teams (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE learners (id INTEGER PRIMARY KEY)"))

    monkeypatch.setattr(database, "engine", migration_engine)
    database._migrate_add_columns()
    database._migrate_add_columns()

    learner_columns = {
        column["name"] for column in inspect(migration_engine).get_columns("learners")
    }
    assert {"rsvp_graduation", "rsvp_graduation_at"}.issubset(learner_columns)

    migration_engine.dispose()
