from extensions import db

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    lesson_id = db.Column(db.Integer, nullable=False)

    title = db.Column(db.String(200))
    description = db.Column(db.Text)

    is_required = db.Column(db.Boolean, default=True)
