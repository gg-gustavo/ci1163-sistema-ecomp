"""Popula o banco do Sistema Ecomp com dados de demonstração (diretorias reais).

Apaga todas as instâncias existentes e cria dados coerentes para a
apresentação. Execução:

    cd src && python3 seed.py
"""
import datetime
import os
import sys

from app import create_app, db
from models import (Atividade, Cliente, Desenvolvedor, Etapa, ItemFiscal,
                    Membro, Participante, Projeto, RegistroHoras, Relatorio)

DIRETORIAS = ["Presidência", "Negócios", "Projetos", "Qualidade",
              "Desenvolvimento Humano", "Administração Financeira", "Comunicação"]

MEMBROS = [
    # nome, cargo, diretoria
    ("Gustavo Gabriel Ripka", "Diretor de Projetos", "Projetos"),
    ("Pedro Henrique Gurski", "Desenvolvedor", "Projetos"),
    ("Ulisses Curvello Ferreira", "Gerente de Negócios", "Negócios"),
    ("Arthur Barreto Godoi", "Analista Administrativo-Financeiro", "Administração Financeira"),
    ("Gabriel Shigueo", "Coordenador de Atividades", "Desenvolvimento Humano"),
    ("Marina Almeida Costa", "Presidente", "Presidência"),
    ("Rodrigo Mendes Farias", "Analista de Qualidade", "Qualidade"),
    ("Camila Ferreira Souza", "Analista de Comunicação", "Comunicação"),
    ("Thiago Rodrigues Lima", "Desenvolvedor", "Projetos"),
    ("Beatriz Nogueira Ramos", "Assistente de Negócios", "Negócios"),
]

CLIENTES = [
    ("Alfa Comércio de Máquinas LTDA", "contato@alfa.com.br", "12.345.678/0001-90",
     "(41) 3355-1010", "Sr. Ricardo Nunes"),
    ("Beta Serviços Educacionais S.A.", "financeiro@beta.org.br", "23.456.789/0001-01",
     "(41) 3244-2020", "Dra. Helena Prado"),
    ("Gama Tecnologia LTDA", "projetos@gama.com.br", "34.567.890/0001-12",
     "(41) 3133-3030", "Sr. Paulo Vieira"),
]

PROJETOS = [
    ("Portal Institucional", "Desenvolvimento do novo portal da Ecomp", "2026-01-10",
     "2026-06-01", True),
    ("Sistema de Controle de Atividades", "Automação do registro de atividades internas",
     "2026-02-01", "2026-08-15", True),
    ("Pesquisa de Satisfação", "Diagnóstico de satisfação dos membros da Ecomp",
     "2026-03-05", "2026-05-30", False),
]

ATIVIDADES = [
    ("Assembleia Geral de Abertura", "1º semestre letivo", "Auditório da Ecomp",
     "Aprovar o plano de atividades do semestre", "Assembleia de abertura com quórum total.",
     ("2026-02-05", "2026-02-05"), "Edital Ecomp 001/2026"),
    ("Reunião de Planejamento de Projetos", "1 reunião mensal", "Sala de Projetos",
     "Distribuir desenvolvedores nos projetos do semestre",
     "Cronograma aprovado pelas diretorias envolvidas.", ("2026-02-12", "2026-02-12"),
     "Edital Ecomp 002/2026"),
    ("Treinamento de Integração", "8h em dois dias", "Laboratório 3",
     "Capacitar novos membros no fluxo de trabalho da Ecomp",
     "Treinamento com avaliação positiva dos participantes.", ("2026-02-18", "2026-02-19"),
     "Edital Ecomp 003/2026"),
]


def cpf_valido(digitos9):
    cpf = [int(d) for d in digitos9]
    d1 = (sum((10 - i) * v for i, v in enumerate(cpf)) * 10) % 11 % 10
    d2 = (sum((11 - i) * v for i, v in enumerate(cpf[:10])) * 10) % 11 % 10
    return f"{digitos9}{d1}{d2:02d}"[:11]


def data(s):
    return datetime.date.fromisoformat(s) if s else None


def contrato_pdf(caminho, projeto, cliente):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", "B", 14)
    pdf.multi_cell(0, 10, "CONTRATO DE PRESTAÇÃO DE SERVIÇOS",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", size=11)
    for linha in (f"Contratada: Ecomp - Empresa Júnior (CI1163)",
                  f"Contratante: {cliente.nome}",
                  f"Objeto: {projeto.descricao}",
                  f"Prazo: {projeto.data_inicio} a {projeto.prazo_entrega}"):
        pdf.multi_cell(0, 8, linha, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.multi_cell(0, 8, "O presente contrato formaliza a execução dos serviços acima "
                         "descritos, conforme cronograma e valores acordados entre as partes.",
                   new_x="LMARGIN", new_y="NEXT")
    pdf.output(caminho)


def main():
    base = os.path.dirname(os.path.abspath(__file__))
    app = create_app(db_uri="sqlite:///" + os.path.join(base, "ecomp.db"))
    with app.app_context():
        for model in (RegistroHoras, Participante, Desenvolvedor, Etapa, ItemFiscal,
                      Atividade, Projeto, Cliente, Membro, Relatorio):
            model.query.delete()
        db.session.commit()

        membros = []
        for i, (nome, cargo, diretoria) in enumerate(MEMBROS):
            m = Membro(nome=nome, cpf=cpf_valido(f"27549{i:03d}"), rg=f"1.{i:03d}.{i:04d}",
                       email=f"{nome.split()[0].lower()}@ecomp.ufpr.br", cargo=cargo,
                       diretoria=diretoria)
            db.session.add(m)
            membros.append(m)

        clientes = [Cliente(nome=n, email=e, cpf_cnpj=c, telefone=t, contato=c2)
                    for n, e, c, t, c2 in CLIENTES]
        db.session.add_all(clientes)
        db.session.commit()

        projetos = []
        for (nome, descricao, inicio, prazo, com_contrato), cliente in zip(PROJETOS, clientes):
            p = Projeto(cliente=cliente, data_inicio=data(inicio), prazo_entrega=data(prazo),
                        descricao=descricao)
            db.session.add(p)
            db.session.commit()
            if com_contrato:
                caminho = os.path.join(base, "uploads",
                                       f"contrato-{p.id}-{nome.split()[0].lower()}.pdf")
                os.makedirs(os.path.dirname(caminho), exist_ok=True)
                contrato_pdf(caminho, p, cliente)
                p.contrato_pdf = os.path.basename(caminho)
            projetos.append(p)

        cronogramas = [
            [("Fase 1: levantamento de requisitos", "concluída"),
             ("Fase 2: desenvolvimento", "em andamento"),
             ("Fase 3: entrega e homologação", "planejada")],
            [("Módulo 1: cadastro de atividades", "concluída"),
             ("Módulo 2: relatórios", "em andamento")],
            [("Planejamento da pesquisa", "em andamento")],
        ]
        for p, etapas in zip(projetos, cronogramas):
            for cronograma, status in etapas:
                db.session.add(Etapa(projeto=p, cronograma=cronograma, status=status))

        equipe = {m.nome: m for m in membros}
        vinculos = [
            (projetos[0], [(equipe["Gustavo Gabriel Ripka"], "Gerente"),
                           (equipe["Pedro Henrique Gurski"], "Desenvolvedor"),
                           (equipe["Thiago Rodrigues Lima"], "Desenvolvedor"),
                           (equipe["Rodrigo Mendes Farias"], "Qualidade")]),
            (projetos[1], [(equipe["Pedro Henrique Gurski"], "Desenvolvedor"),
                           (equipe["Thiago Rodrigues Lima"], "Desenvolvedor")]),
            (projetos[2], [(equipe["Ulisses Curvello Ferreira"], "Analista"),
                           (equipe["Beatriz Nogueira Ramos"], "Pesquisadora")]),
        ]
        for p, devs in vinculos:
            for membro, papel in devs:
                db.session.add(Desenvolvedor(membro=membro, projeto=p, papel=papel))
        db.session.commit()

        horas_projeto = [
            (projetos[0], equipe["Pedro Henrique Gurski"], 42.0),
            (projetos[0], equipe["Thiago Rodrigues Lima"], 35.5),
            (projetos[0], equipe["Rodrigo Mendes Farias"], 12.0),
            (projetos[1], equipe["Pedro Henrique Gurski"], 28.0),
            (projetos[1], equipe["Thiago Rodrigues Lima"], 24.5),
            (projetos[2], equipe["Beatriz Nogueira Ramos"], 16.0),
        ]
        for p, membro, h in horas_projeto:
            db.session.add(RegistroHoras(projeto_id=p.id, membro=membro, horas=h))

        g = equipe["Gabriel Shigueo"]
        atvs = []
        for (nome, duracao, local, objetivo, resumo, periodo, edital), participado in zip(
                ATIVIDADES, ([0, 1, 4, 5, 6, 7, 8, 9], [0, 1, 2, 4, 5, 8],
                             [1, 3, 4, 6, 8, 9])):
            a = Atividade(nome=nome, duracao=duracao, local=local, objetivo=objetivo,
                          resumo=resumo, periodo_inicio=data(periodo[0]),
                          periodo_fim=data(periodo[1]), edital_comunicacao=edital)
            db.session.add(a)
            db.session.commit()
            for i in participado:
                db.session.add(Participante(atividade=a, membro=membros[i]))
            atvs.append(a)

        horas_atividade = [(atvs[0], membros[0], 2.0), (atvs[0], membros[1], 2.0),
                           (atvs[1], membros[0], 3.0), (atvs[1], membros[4], 3.0),
                           (atvs[2], membros[1], 8.0), (atvs[2], membros[3], 8.0)]
        for a, membro, h in horas_atividade:
            db.session.add(RegistroHoras(atividade=a, membro=membro, horas=h))

        fiscais = [
            (projetos[0], "nota", "2026-01-15", 3500.00),
            (projetos[0], "recibo", "2026-02-20", 1200.50),
            (projetos[1], "nota", "2026-02-10", 5200.00),
            (projetos[1], "recibo", "2026-03-01", 890.90),
            (projetos[2], "recibo", "2026-03-10", 430.00),
        ]
        for p, tipo, d, v in fiscais:
            db.session.add(ItemFiscal(projeto=p, tipo=tipo, data=data(d), valor=v))
        db.session.commit()
        print("Banco populado:",
              Membro.query.count(), "membros;",
              Projeto.query.count(), "projetos;",
              Atividade.query.count(), "atividades;",
              ItemFiscal.query.count(), "itens fiscais;")

    # Relatórios gerados pela própria aplicação (com PDF)
    client = app.test_client()
    for tipo in ("atividades", "prestacao_contas"):
        r = client.post("/relatorios/gerar", data={
            "tipo": tipo, "inicio": "2026-01-01", "fim": "2026-12-31"},
            follow_redirects=True)
        assert r.status_code == 200, tipo
    with app.app_context():
        print("Relatórios gerados:",
              [rel.tipo for rel in Relatorio.query.all()])


if __name__ == "__main__":
    sys.exit(main())
