import sqlite3

from flask_migrate import upgrade

from app import create_app
from app.extensions import db


def test_migrations_create_every_model_table(tmp_path):
    db_file = tmp_path / "mig.db"
    app = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
                                 "UPLOAD_DIR": str(tmp_path / "u")})
    with app.app_context():
        upgrade(directory="migrations")
        expected = set(db.metadata.tables)
        db.engine.dispose()
    tables = {r[0] for r in sqlite3.connect(db_file).execute("select name from sqlite_master where type='table'")}
    assert expected <= tables and "alembic_version" in tables


def test_data_persists_across_app_instances(tmp_path):
    from app.models import Service
    uri = f"sqlite:///{(tmp_path / 'persist.db').as_posix()}"
    first = create_app("testing", {"SQLALCHEMY_DATABASE_URI": uri, "UPLOAD_DIR": str(tmp_path / "u")})
    with first.app_context():
        db.create_all()
        db.session.add(Service(title="Persisted", slug="persisted", summary="s", status="published"))
        db.session.commit()
        db.engine.dispose()
    second = create_app("testing", {"SQLALCHEMY_DATABASE_URI": uri, "UPLOAD_DIR": str(tmp_path / "u")})
    assert "Persisted" in second.test_client().get("/").get_data(as_text=True)
