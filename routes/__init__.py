"""Blueprint registration."""


def register_blueprints(app):
    from . import allocation, dashboard, exams, masters, portal, students

    for module in (dashboard, masters, students, exams, allocation, portal):
        app.register_blueprint(module.bp)
