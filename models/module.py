from extensions import db

class Module(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)

    order_index = db.Column(db.Integer, default=0)

    course_id = db.Column(db.Integer, nullable=False)
