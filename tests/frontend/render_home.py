"""Renders the seeded homepage to a file for the Node smoke test. Usage: python tests/frontend/render_home.py out.html"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.seed import seed_demo  # noqa: E402

tmp = tempfile.mkdtemp()
app = create_app("testing", {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp}/t.db", "UPLOAD_DIR": tmp})
with app.app_context():
    db.create_all()
    seed_demo()
Path(sys.argv[1]).write_text(app.test_client().get("/").get_data(as_text=True), encoding="utf-8")
