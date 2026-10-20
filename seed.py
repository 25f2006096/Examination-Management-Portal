from app import app
from models import db,User

with app.app_context():
    if not User.query.filter_by(role="admin").first():
        admin = User(name="Admin", email="admin4569@gmail.com", role="admin")
        admin.set_password("admin4569")
        db.session.add(admin)
        db.session.commit()
        print('admin user created')