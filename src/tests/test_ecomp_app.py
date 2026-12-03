"""Suíte de verificação e validação do Sistema Ecomp (Flask + SQLite).

Cobre os casos de uso ECU001-ECU007, incluindo fluxos alternativos e
pontos de extensão, via test_client do Flask. Execução:

    cd src && python3 -m unittest discover -s tests -v

Usa banco SQLite temporário; não toca no ecomp.db da aplicação.
"""
import os
import sys
import tempfile
import unittest
import io

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from models import db  # noqa: E402


class EcompTestCase(unittest.TestCase):
    """Fluxos principais e alternativos dos ECUs contra o app completo."""

    @classmethod
    def setUpClass(cls):
        fd, cls.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        cls.app = create_app(db_uri=f"sqlite:///{cls.db_path}")
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        os.remove(cls.db_path)

    def setUp(self):
        with self.app.app_context():
            db.drop_all()
            db.create_all()

    # helpers ----------------------------------------------------------------
    def flash_text(self, resp):
        import re
        return " | ".join(re.findall(r'class="flash [^"]*">([^<]+)<', resp.data.decode()))

    def criar_membro(self, nome, cpf, rg="1234567"):
        self.client.post("/membros/novo", data={
            "nome": nome, "cpf": cpf, "rg": rg,
            "email": f"{nome.lower()}@ecomp.com", "cargo": "Dev", "diretoria": "DP",
        }, follow_redirects=True)

    def criar_projeto(self, cliente_novo=None, cliente_id=None, **extra):
        data = {"data_inicio": "2026-01-10", "prazo_entrega": "2026-06-01",
                "descricao": "Projeto de teste"}
        if cliente_novo:
            data["novo_cliente_nome"] = cliente_novo
        if cliente_id:
            data["cliente_id"] = cliente_id
        data.update(extra)
        return self.client.post("/projetos/nova", data=data, follow_redirects=True)

    def id_do(self, model, filtro=None):
        with self.app.app_context():
            q = model.query
            if filtro:
                q = q.filter_by(**filtro)
            return q.first().id

    # ECU006 - membros --------------------------------------------------------
    def test_006_membro_com_rg_cadastrado(self):
        r = self.client.post("/membros/novo", data={
            "nome": "Ana", "cpf": "52998224725", "rg": "MG-12.345",
            "email": "ana@e.com", "cargo": "Dev", "diretoria": "DP",
        }, follow_redirects=True)
        self.assertIn("sucesso", self.flash_text(r))

    def test_006_membro_sem_rg_rejeitado(self):
        r = self.client.post("/membros/novo", data={
            "nome": "Ana", "cpf": "52998224725",
            "email": "ana@e.com", "cargo": "Dev", "diretoria": "DP",
        }, follow_redirects=True)
        self.assertIn("obrigat", self.flash_text(r).lower())

    def test_006_cpf_invalido_rejeitado(self):
        r = self.client.post("/membros/novo", data={
            "nome": "Ana", "cpf": "11111111111", "rg": "123",
            "email": "ana@e.com", "cargo": "Dev", "diretoria": "DP",
        }, follow_redirects=True)
        self.assertIn("CPF", self.flash_text(r))

    def test_006_campo_obrigatorio_faltante(self):
        r = self.client.post("/membros/novo", data={"nome": "Ana", "cpf": "52998224725"},
                             follow_redirects=True)
        self.assertIn("obrigat", self.flash_text(r).lower())

    # ECU001 - projeto ---------------------------------------------------------
    def test_001_projeto_com_cliente_novo_inline(self):
        r = self.criar_projeto(cliente_novo="ACME LTDA")
        self.assertIn("cadastrado", self.flash_text(r))
        with self.app.app_context():
            from models import Cliente, Projeto
            cliente = Cliente.query.filter_by(nome="ACME LTDA").first()
            self.assertIsNotNone(cliente)
            self.assertEqual(Projeto.query.first().cliente_id, cliente.id)

    def test_001_projeto_com_cliente_existente(self):
        self.criar_projeto(cliente_novo="ACME")
        cliente_id = self.id_do(__import__("models", fromlist=["Cliente"]).Cliente)
        r = self.criar_projeto(cliente_id=cliente_id)
        self.assertIn("cadastrado", self.flash_text(r))
        with self.app.app_context():
            from models import Projeto
            self.assertEqual(Projeto.query.count(), 2)

    def test_001_projeto_sem_cliente_rejeitado(self):
        r = self.criar_projeto()
        self.assertIn("cliente", self.flash_text(r).lower())

    def test_001_campo_obrigatorio_faltante(self):
        r = self.client.post("/projetos/nova",
                             data={"data_inicio": "2026-01-10"}, follow_redirects=True)
        self.assertIn("Informe", self.flash_text(r))

    def test_001_importar_contrato_depois(self):
        self.criar_projeto(cliente_novo="ACME")
        pid = self.id_do(__import__("models", fromlist=["Projeto"]).Projeto)
        from models import Projeto
        with self.app.app_context():
            self.assertIsNone(Projeto.query.get(pid).contrato_pdf)
        r = self.client.post(f"/projetos/{pid}/importar-contrato",
                             data={"contrato_pdf": (io.BytesIO(b"%PDF-fake"), "contrato.pdf")},
                             content_type="multipart/form-data", follow_redirects=True)
        self.assertIn("importado", self.flash_text(r))
        with self.app.app_context():
            self.assertIsNotNone(Projeto.query.get(pid).contrato_pdf)

    # ECU002 - etapas ----------------------------------------------------------
    def _projeto_id(self):
        self.criar_projeto(cliente_novo="ACME")
        return self.id_do(__import__("models", fromlist=["Projeto"]).Projeto)

    def test_002_etapa_cadastrada(self):
        pid = self._projeto_id()
        r = self.client.post(f"/projetos/{pid}/etapas",
                             data={"cronograma": "Sprint 1", "status": "planejada"},
                             follow_redirects=True)
        self.assertIn("cadastrada", self.flash_text(r))

    def test_002_status_invalido_rejeitado(self):
        pid = self._projeto_id()
        r = self.client.post(f"/projetos/{pid}/etapas",
                             data={"cronograma": "Sprint 1", "status": "qualquer"},
                             follow_redirects=True)
        self.assertIn("Status", self.flash_text(r))

    def test_002_atualizar_cronograma(self):
        pid = self._projeto_id()
        self.client.post(f"/projetos/{pid}/etapas",
                         data={"cronograma": "S1", "status": "planejada"})
        eid = self.id_do(__import__("models", fromlist=["Etapa"]).Etapa)
        r = self.client.post(f"/projetos/{pid}/etapas/{eid}/atualizar",
                             data={"cronograma": "S1 re-planejado", "status": "em andamento"},
                             follow_redirects=True)
        self.assertIn("atualizado", self.flash_text(r))

    # ECU003 - desenvolvedores --------------------------------------------------
    def _desenvolvedor_setup(self):
        self.criar_membro("Ana", "52998224725")
        self.criar_membro("Bob", "11144477735")
        pid = self._projeto_id()
        ana = self.id_do(__import__("models", fromlist=["Membro"]).Membro, {"nome": "Ana"})
        self.client.post(f"/projetos/{pid}/desenvolvedores",
                         data={"membro_id": ana, "papel": "Backend"})
        return pid, ana

    def test_003_desenvolvedor_adicionado(self):
        pid, ana = self._desenvolvedor_setup()
        with self.app.app_context():
            from models import Desenvolvedor
            self.assertEqual(Desenvolvedor.query.count(), 1)

    def test_003_desenvolvedor_duplicado_rejeitado(self):
        pid, ana = self._desenvolvedor_setup()
        r = self.client.post(f"/projetos/{pid}/desenvolvedores",
                             data={"membro_id": ana, "papel": "Frontend"},
                             follow_redirects=True)
        self.assertIn("vinculado", self.flash_text(r))

    def test_003_desenvolvedor_sem_membro_rejeitado(self):
        pid, _ = self._desenvolvedor_setup()
        r = self.client.post(f"/projetos/{pid}/desenvolvedores",
                             data={"membro_id": "", "papel": "Backend"},
                             follow_redirects=True)
        self.assertIn("desenvolvedor", self.flash_text(r).lower())

    def test_003_horas_no_projeto_pelo_desenvolvedor(self):
        pid, ana = self._desenvolvedor_setup()
        r = self.client.post(f"/projetos/{pid}/horas",
                             data={"membro_id": ana, "horas": "8.0"},
                             follow_redirects=True)
        self.assertIn("Horas registradas", self.flash_text(r))
        with self.app.app_context():
            from models import RegistroHoras
            reg = RegistroHoras.query.first()
            self.assertEqual(reg.projeto_id, pid)
            self.assertIsNone(reg.atividade_id)

    def test_003_horas_no_projeto_por_nao_desenvolvedor_rejeitadas(self):
        pid, _ = self._desenvolvedor_setup()
        bob = self.id_do(__import__("models", fromlist=["Membro"]).Membro, {"nome": "Bob"})
        r = self.client.post(f"/projetos/{pid}/horas",
                             data={"membro_id": bob, "horas": "5"},
                             follow_redirects=True)
        self.assertIn("desenvolvedor", self.flash_text(r).lower())

    # ECU004 - atividades --------------------------------------------------------
    def _atividade_setup(self):
        self.criar_membro("Ana", "52998224725")
        self.criar_membro("Bob", "11144477735")
        ana = self.id_do(__import__("models", fromlist=["Membro"]).Membro, {"nome": "Ana"})
        r = self.client.post("/atividades/nova", data={
            "nome": "Kickoff", "duracao": "2h", "local": "Sala 3",
            "objetivo": "Alinhar escopo", "resumo": "Reunião inicial",
            "periodo_inicio": "2026-01-15", "periodo_fim": "2026-01-16",
            "edital_comunicacao": "Edital 001/2026",
            "participantes": [str(ana)],
        }, follow_redirects=True)
        atv = self.id_do(__import__("models", fromlist=["Atividade"]).Atividade)
        return ana, atv, r

    def test_004_atividade_com_periodo_edital(self):
        _, atv, r = self._atividade_setup()
        self.assertIn("sucesso", self.flash_text(r))
        with self.app.app_context():
            from models import Atividade
            a = Atividade.query.get(atv)
            self.assertEqual(str(a.periodo_inicio), "2026-01-15")
            self.assertEqual(a.edital_comunicacao, "Edital 001/2026")

    def test_004_participante_inexistente_rejeitado_sem_cadastro_parcial(self):
        r = self.client.post("/atividades/nova", data={
            "nome": "Treinamento", "duracao": "3h", "local": "Lab",
            "objetivo": "Capacitar", "resumo": "ok", "participantes": ["9999"],
        }, follow_redirects=True)
        self.assertIn("inválido", self.flash_text(r).lower())
        with self.app.app_context():
            from models import Atividade
            self.assertEqual(Atividade.query.count(), 0)

    def test_004_campo_obrigatorio_faltante(self):
        r = self.client.post("/atividades/nova",
                             data={"nome": "X"}, follow_redirects=True)
        self.assertIn("obrigat", self.flash_text(r).lower())

    def test_004_horas_por_participante_ok(self):
        _, atv, _ = self._atividade_setup()
        ana = self.id_do(__import__("models", fromlist=["Membro"]).Membro, {"nome": "Ana"})
        r = self.client.post(f"/atividades/{atv}/horas",
                             data={"membro_id": ana, "horas": "4.5"},
                             follow_redirects=True)
        self.assertIn("sucesso", self.flash_text(r))

    def test_004_horas_por_nao_participante_rejeitadas(self):
        _, atv, _ = self._atividade_setup()
        bob = self.id_do(__import__("models", fromlist=["Membro"]).Membro, {"nome": "Bob"})
        r = self.client.post(f"/atividades/{atv}/horas",
                             data={"membro_id": bob, "horas": "4"},
                             follow_redirects=True)
        self.assertIn("participante", self.flash_text(r).lower())

    # ECU005 - itens fiscais -----------------------------------------------------
    def test_005_nota_e_recibo(self):
        pid = self._projeto_id()
        for tipo in ("nota", "recibo"):
            r = self.client.post("/fiscal/nova", data={
                "projeto_id": pid, "tipo": tipo, "data": "2026-02-01", "valor": "1500.00",
            }, follow_redirects=True)
            self.assertIn("sucesso", self.flash_text(r))

    def test_005_campo_obrigatorio_faltante(self):
        pid = self._projeto_id()
        r = self.client.post("/fiscal/nova", data={"projeto_id": pid, "tipo": "nota"},
                             follow_redirects=True)
        self.assertIn("obrigat", self.flash_text(r).lower())

    # ECU007 - relatórios ----------------------------------------------------------
    def test_007_relatorio_prestacao_contas_pdf(self):
        pid = self._projeto_id()
        self.client.post("/fiscal/nova", data={
            "projeto_id": pid, "tipo": "nota", "data": "2026-02-01", "valor": "1500"})
        r = self.client.post("/relatorios/gerar", data={
            "tipo": "prestacao_contas", "inicio": "2026-01-01", "fim": "2026-12-31",
        }, follow_redirects=True)
        body = r.data.decode()
        self.assertIn("1500", body)
        rid = self.id_do(__import__("models", fromlist=["Relatorio"]).Relatorio)
        with self.app.app_context():
            from models import Relatorio
            rel = Relatorio.query.get(rid)
            self.assertTrue(rel.caminho_pdf and os.path.exists(rel.caminho_pdf))
            self.assertGreater(os.path.getsize(rel.caminho_pdf), 0)
            self.assertTrue(open(rel.caminho_pdf, "rb").read().startswith(b"%PDF"))
        dl = self.client.get(f"/relatorios/{rid}/pdf")
        self.assertEqual(dl.status_code, 200)
        self.assertTrue(dl.data.startswith(b"%PDF"))

    def test_007_relatorio_atividades_com_horas(self):
        _, atv, _ = self._atividade_setup()
        ana = self.id_do(__import__("models", fromlist=["Membro"]).Membro, {"nome": "Ana"})
        self.client.post(f"/atividades/{atv}/horas", data={"membro_id": ana, "horas": "4.5"})
        r = self.client.post("/relatorios/gerar", data={
            "tipo": "atividades", "inicio": "2026-01-01", "fim": "2026-12-31",
        }, follow_redirects=True)
        self.assertIn("4.5", r.data.decode())


if __name__ == "__main__":
    unittest.main()
