"""Fábrica da aplicação Flask do Sistema Ecomp."""
import os

from flask import Flask, render_template

from models import db

BLUEPRINTS = [
    ("blueprints.projetos", "bp", "/projetos"),
    ("blueprints.atividades", "bp", "/atividades"),
    ("blueprints.fiscal", "bp", "/fiscal"),
    ("blueprints.membros", "bp", "/membros"),
    ("blueprints.relatorios", "bp", "/relatorios"),
]


def create_app(db_uri=None):
    app = Flask(__name__)
    app.secret_key = "ecomp-ci1163-dev-key"
    base = os.path.dirname(os.path.abspath(__file__))
    app.config["SQLALCHEMY_DATABASE_URI"] = db_uri or ("sqlite:///" + os.path.join(base, "ecomp.db"))
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    for import_path, attr, url_prefix in BLUEPRINTS:
        module = __import__(import_path, fromlist=[attr])
        app.register_blueprint(getattr(module, attr), url_prefix=url_prefix)

    @app.route("/")
    def home():
        from models import (Atividade, ItemFiscal, Membro, Projeto, Relatorio)
        with app.app_context():
            painel = [
                ("Projetos", "/projetos/", "projetos com etapas e desenvolvedores",
                 Projeto.query.count()),
                ("Atividades", "/atividades/", "atividades com participantes e horas",
                 Atividade.query.count()),
                ("Notas e Recibos", "/fiscal/", "itens fiscais vinculados a projetos",
                 ItemFiscal.query.count()),
                ("Membros", "/membros/", "membros da Ecomp (Ecomper)",
                 Membro.query.count()),
                ("Relatórios", "/relatorios/", "atividades e prestação de contas",
                 Relatorio.query.count()),
            ]
        return render_template("home.html", painel=painel)

    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    create_app().run(debug=True)
