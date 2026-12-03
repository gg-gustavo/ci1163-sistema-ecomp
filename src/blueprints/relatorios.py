"""Blueprint do módulo RELATÓRIOS (ECU007, operação 10)."""
import json
import os
from datetime import datetime

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   send_file, url_for)
from fpdf import FPDF

from models import Atividade, ItemFiscal, RegistroHoras, Relatorio, db

bp = Blueprint("relatorios", __name__)

TIPOS_VALIDOS = ("atividades", "prestacao_contas")


def _parse_data(valor):
    if not valor:
        return None
    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except ValueError:
        return None


def _montar_atividades(inicio, fim):
    registros = RegistroHoras.query.all()
    if inicio or fim:
        filtrados = []
        for registro in registros:
            data = registro.registrado_em.date() if registro.registrado_em else None
            if data is None:
                continue
            if inicio and data < inicio:
                continue
            if fim and data > fim:
                continue
            filtrados.append(registro)
        registros = filtrados

    horas_por_membro = {}
    horas_por_atividade = {}
    for registro in registros:
        nome = registro.membro.nome if registro.membro else " - "
        horas_por_membro[nome] = horas_por_membro.get(nome, 0) + (registro.horas or 0)
        horas_por_atividade[registro.atividade_id] = (
            horas_por_atividade.get(registro.atividade_id, 0) + (registro.horas or 0)
        )

    if inicio or fim:
        ids = set(horas_por_atividade)
        atividades = Atividade.query.filter(Atividade.id.in_(ids)).all() if ids else []
    else:
        atividades = Atividade.query.order_by(Atividade.nome).all()

    atividades.sort(key=lambda a: a.nome)
    return {
        "atividades": atividades,
        "horas_por_atividade": horas_por_atividade,
        "horas_por_membro": sorted(horas_por_membro.items()),
        "total_horas": sum(horas_por_membro.values()),
    }


def _montar_prestacao(inicio, fim):
    itens = ItemFiscal.query.order_by(ItemFiscal.data).all()
    if inicio:
        itens = [i for i in itens if i.data and i.data >= inicio]
    if fim:
        itens = [i for i in itens if i.data and i.data <= fim]

    grupos = {}
    for item in itens:
        grupo = grupos.setdefault(
            item.projeto_id,
            {
                "projeto": item.projeto,
                "itens": [],
                "total_notas": 0.0,
                "total_recibos": 0.0,
                "total": 0.0,
            },
        )
        grupo["itens"].append(item)
        valor = item.valor or 0
        grupo["total"] += valor
        if item.tipo == "nota":
            grupo["total_notas"] += valor
        elif item.tipo == "recibo":
            grupo["total_recibos"] += valor

    por_projeto = sorted(grupos.values(), key=lambda g: g["projeto"].id if g["projeto"] else 0)
    return {
        "por_projeto": por_projeto,
        "total_geral": sum(g["total"] for g in por_projeto),
    }


def _gerar_contexto(tipo, inicio, fim):
    contexto = {
        "tipo": tipo,
        "inicio": inicio,
        "fim": fim,
        "atividades_ctx": None,
        "prestacao_ctx": None,
    }
    if tipo == "atividades":
        contexto["atividades_ctx"] = _montar_atividades(inicio, fim)
    else:
        contexto["prestacao_ctx"] = _montar_prestacao(inicio, fim)
    return contexto


# ---------------------------------------------------------------------------
# Geração de PDF real (ECU007 / Contrato 10: "Disponibilizar relatório em PDF")
# ---------------------------------------------------------------------------

def _pasta_pdf():
    """Pasta src/relatorios_pdf, criada sob demanda."""
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pasta = os.path.join(base, "relatorios_pdf")
    os.makedirs(pasta, exist_ok=True)
    return pasta


def _localizar_fonte_unicode():
    """Procura uma TTF com suporte a acentos para o PDF."""
    candidatos_preferidos = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for caminho in candidatos_preferidos:
        if os.path.isfile(caminho):
            return caminho

    for raiz in ("/usr/share/fonts", "/usr/local/share/fonts"):
        if not os.path.isdir(raiz):
            continue
        for dirpath, _dirnames, filenames in os.walk(raiz):
            for nome in filenames:
                if not nome.lower().endswith(".ttf"):
                    continue
                if "dejavusans" in nome.lower() or "notosans-regular" in nome.lower():
                    return os.path.join(dirpath, nome)
    return None


def _gerar_pdf(relatorio, contexto):
    """Gera o PDF do conteúdo exibido e devolve o caminho absoluto do arquivo."""
    pasta = _pasta_pdf()
    caminho = os.path.join(pasta, f"relatorio-{relatorio.id}.pdf")

    tipo = contexto["tipo"]
    inicio = contexto["inicio"]
    fim = contexto["fim"]

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    fonte = _localizar_fonte_unicode()
    usou_unicode = bool(fonte)
    if usou_unicode:
        pdf.add_font("DejaVu", "", fonte)
        familia = "DejaVu"
    else:
        familia = "Helvetica"

    def texto(valor):
        valor = "" if valor is None else str(valor)
        if usou_unicode:
            return valor
        return valor.encode("latin-1", "replace").decode("latin-1")

    def escrever(valor, tamanho=11, estilo="", altura=7):
        # A fonte Unicode é registrada apenas no estilo regular; para ela
        # ignoramos negrito para evitar "Undefined font".
        estilo_efetivo = estilo if not usou_unicode else ""
        pdf.set_font(familia, estilo_efetivo, tamanho)
        pdf.multi_cell(0, altura, texto(valor), new_x="LMARGIN", new_y="NEXT")

    escrever(f"Relatório #{relatorio.id} - "
             f"{'Atividades' if tipo == 'atividades' else 'Prestação de contas'}",
             tamanho=15, estilo="B", altura=9)
    pdf.ln(2)
    escrever("Gerado em: " + (relatorio.gerado_em.strftime("%d/%m/%Y %H:%M")
                              if relatorio.gerado_em else "-"))
    if inicio or fim:
        periodo = (inicio.strftime("%d/%m/%Y") if inicio else "início aberto")
        periodo += " a " + (fim.strftime("%d/%m/%Y") if fim else "fim aberto")
    else:
        periodo = "todos os registros"
    escrever("Período: " + periodo)
    pdf.ln(3)

    if tipo == "atividades":
        ctx = contexto["atividades_ctx"]
        escrever("Atividades no período", tamanho=13, estilo="B", altura=8)
        if ctx["atividades"]:
            for atividade in ctx["atividades"]:
                horas = ctx["horas_por_atividade"].get(atividade.id, 0)
                escrever(f"- {atividade.nome} | Local: {atividade.local or '-'} | "
                         f"Participantes: {len(atividade.participantes)} | "
                         f"Horas: {horas:.2f}")
        else:
            escrever("Nenhuma atividade no período selecionado.")
        pdf.ln(3)
        escrever("Horas por membro", tamanho=13, estilo="B", altura=8)
        if ctx["horas_por_membro"]:
            for nome, horas in ctx["horas_por_membro"]:
                escrever(f"- {nome}: {horas:.2f} h")
            escrever(f"Total geral: {ctx['total_horas']:.2f} h", estilo="B")
        else:
            escrever("Nenhuma hora registrada no período selecionado.")
    else:
        ctx = contexto["prestacao_ctx"]
        escrever("Itens fiscais por projeto", tamanho=13, estilo="B", altura=8)
        if ctx["por_projeto"]:
            for grupo in ctx["por_projeto"]:
                projeto = grupo["projeto"]
                rotulo = (f"#{projeto.id} - {projeto.descricao or 'sem descrição'}"
                          if projeto else "sem projeto")
                qtd_notas = sum(1 for i in grupo["itens"] if i.tipo == "nota")
                qtd_recibos = sum(1 for i in grupo["itens"] if i.tipo == "recibo")
                escrever(f"- {rotulo} | Notas: {qtd_notas} "
                         f"(R$ {grupo['total_notas']:.2f}) | Recibos: {qtd_recibos} "
                         f"(R$ {grupo['total_recibos']:.2f}) | "
                         f"Total: R$ {grupo['total']:.2f}")
            escrever(f"Total geral: R$ {ctx['total_geral']:.2f}", estilo="B")
        else:
            escrever("Nenhum item fiscal no período selecionado.")

    pdf.output(caminho)
    return caminho


@bp.route("/")
def index():
    relatorios = Relatorio.query.order_by(Relatorio.gerado_em.desc()).all()
    return render_template("relatorios/index.html", relatorios=relatorios)


@bp.route("/gerar", methods=["POST"])
def gerar():
    tipo = request.form.get("tipo", "").strip()
    inicio_raw = request.form.get("data_inicio", "").strip()
    fim_raw = request.form.get("data_fim", "").strip()
    inicio = _parse_data(inicio_raw)
    fim = _parse_data(fim_raw)

    if tipo not in TIPOS_VALIDOS:
        flash("Selecione um tipo de relatório válido.", "error")
        return redirect(url_for("relatorios.index"))

    if inicio_raw and inicio is None:
        flash("Data de início inválida.", "error")
        return redirect(url_for("relatorios.index"))

    if fim_raw and fim is None:
        flash("Data de fim inválida.", "error")
        return redirect(url_for("relatorios.index"))

    if inicio and fim and inicio > fim:
        flash("A data de início deve ser anterior à data de fim.", "error")
        return redirect(url_for("relatorios.index"))

    filtros = {"data_inicio": inicio_raw, "data_fim": fim_raw}
    relatorio = Relatorio(tipo=tipo, filtros_json=json.dumps(filtros))
    db.session.add(relatorio)
    db.session.commit()

    contexto = _gerar_contexto(tipo, inicio, fim)

    relatorio.caminho_pdf = _gerar_pdf(relatorio, contexto)
    db.session.commit()

    return render_template("relatorios/resultado.html", relatorio=relatorio, **contexto)


@bp.route("/<int:relatorio_id>")
def visualizar(relatorio_id):
    relatorio = Relatorio.query.get_or_404(relatorio_id)
    try:
        filtros = json.loads(relatorio.filtros_json or "{}")
    except ValueError:
        filtros = {}

    inicio = _parse_data(filtros.get("data_inicio"))
    fim = _parse_data(filtros.get("data_fim"))
    contexto = _gerar_contexto(relatorio.tipo, inicio, fim)
    return render_template("relatorios/resultado.html", relatorio=relatorio, **contexto)


@bp.route("/<int:relatorio_id>/pdf")
def pdf(relatorio_id):
    relatorio = Relatorio.query.get_or_404(relatorio_id)
    caminho = relatorio.caminho_pdf
    if not caminho or not os.path.isfile(caminho):
        abort(404)
    return send_file(
        caminho,
        mimetype="application/pdf",
        as_attachment=False,
        download_name=f"relatorio-{relatorio.id}.pdf",
    )
