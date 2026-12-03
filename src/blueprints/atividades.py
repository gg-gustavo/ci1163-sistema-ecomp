"""Blueprint do módulo ATIVIDADES (ECU004, operações 6 e 7)."""
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for

from models import Atividade, Membro, Participante, RegistroHoras, db

bp = Blueprint("atividades", __name__)

CAMPOS_OBRIGATORIOS = ["nome", "duracao", "local", "objetivo", "resumo"]
CAMPOS_OPCIONAIS = ["periodo_inicio", "periodo_fim", "edital_comunicacao"]


def _parse_data(valor):
    """Converte 'AAAA-MM-DD' em date; retorna None se vazio ou inválido."""
    if not valor:
        return None
    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except ValueError:
        return None


@bp.route("/")
def index():
    atividades = Atividade.query.order_by(Atividade.nome).all()
    return render_template("atividades/index.html", atividades=atividades)


@bp.route("/nova", methods=["GET", "POST"])
def nova():
    membros = Membro.query.order_by(Membro.nome).all()

    if request.method == "POST":
        dados = {campo: request.form.get(campo, "").strip() for campo in CAMPOS_OBRIGATORIOS}
        opcionais = {campo: request.form.get(campo, "").strip() for campo in CAMPOS_OPCIONAIS}
        dados.update(opcionais)
        participantes_ids = request.form.getlist("participantes")

        faltando = [campo for campo in CAMPOS_OBRIGATORIOS if not dados[campo]]
        if faltando:
            flash("Preencha todos os campos obrigatórios.", "error")
            return render_template(
                "atividades/form.html",
                membros=membros,
                dados=dados,
                participantes_ids=participantes_ids,
            )

        periodo_inicio = _parse_data(opcionais["periodo_inicio"])
        periodo_fim = _parse_data(opcionais["periodo_fim"])
        if opcionais["periodo_inicio"] and periodo_inicio is None:
            flash("Data de início do período inválida.", "error")
            return render_template(
                "atividades/form.html",
                membros=membros,
                dados=dados,
                participantes_ids=participantes_ids,
            )
        if opcionais["periodo_fim"] and periodo_fim is None:
            flash("Data de fim do período inválida.", "error")
            return render_template(
                "atividades/form.html",
                membros=membros,
                dados=dados,
                participantes_ids=participantes_ids,
            )
        if periodo_inicio and periodo_fim and periodo_inicio > periodo_fim:
            flash("O início do período deve ser anterior ao fim.", "error")
            return render_template(
                "atividades/form.html",
                membros=membros,
                dados=dados,
                participantes_ids=participantes_ids,
            )

        # Valida TODOS os participantes: nenhum id inexistente é descartado em silêncio.
        membros_validos = {str(m.id): m for m in membros}
        invalidos = [pid for pid in participantes_ids if pid not in membros_validos]
        if invalidos:
            rotulos = ", ".join(f"id {pid}" for pid in invalidos)
            flash(f"Participante(s) inválido(s): {rotulos}", "error")
            return render_template(
                "atividades/form.html",
                membros=membros,
                dados=dados,
                participantes_ids=participantes_ids,
            )

        atividade = Atividade(
            nome=dados["nome"],
            duracao=dados["duracao"],
            local=dados["local"],
            objetivo=dados["objetivo"],
            resumo=dados["resumo"],
            periodo_inicio=periodo_inicio,
            periodo_fim=periodo_fim,
            edital_comunicacao=opcionais["edital_comunicacao"] or None,
        )
        for pid in participantes_ids:
            atividade.participantes.append(Participante(membro=membros_validos[pid]))

        db.session.add(atividade)
        db.session.commit()
        flash("Atividade cadastrada com sucesso.", "success")
        return redirect(url_for("atividades.detalhe", atividade_id=atividade.id))

    return render_template("atividades/form.html", membros=membros, dados={}, participantes_ids=[])


@bp.route("/<int:atividade_id>")
def detalhe(atividade_id):
    atividade = Atividade.query.get_or_404(atividade_id)
    membros = Membro.query.order_by(Membro.nome).all()
    return render_template("atividades/detalhe.html", atividade=atividade, membros=membros)


@bp.route("/<int:atividade_id>/horas", methods=["POST"])
def registrar_horas(atividade_id):
    atividade = Atividade.query.get_or_404(atividade_id)

    membro_id = request.form.get("membro_id", "").strip()
    horas_raw = request.form.get("horas", "").strip().replace(",", ".")

    membro = Membro.query.get(membro_id) if membro_id.isdigit() else None
    try:
        horas = float(horas_raw)
    except ValueError:
        horas = None

    if not membro:
        flash("Selecione um membro cadastrado.", "error")
        return redirect(url_for("atividades.detalhe", atividade_id=atividade.id))

    # ECU004 (ponto de extensão): horas atribuídas ao membro que realizou a
    # tarefa, que deve ser participante da atividade (Contrato 07 / Interação 07).
    participa = any(p.membro_id == membro.id for p in atividade.participantes)
    if not participa:
        flash("O membro selecionado não é participante desta atividade.", "error")
        return redirect(url_for("atividades.detalhe", atividade_id=atividade.id))

    if horas is None or horas <= 0:
        flash("Informe uma quantidade de horas válida (maior que zero).", "error")
        return redirect(url_for("atividades.detalhe", atividade_id=atividade.id))

    db.session.add(
        RegistroHoras(atividade_id=atividade.id, membro_id=membro.id, horas=horas)
    )
    db.session.commit()
    flash("Horas registradas com sucesso.", "success")
    return redirect(url_for("atividades.detalhe", atividade_id=atividade.id))
