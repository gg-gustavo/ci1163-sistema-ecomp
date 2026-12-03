#!/usr/bin/env python3
"""Gera relatorio/main.tex (Overleaf) a partir dos .md fontes do projeto."""
import os
import re
import shutil

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(REPO, "docs")
REN = os.path.join(REPO, "diagramas-render")
FIG = os.path.join(REPO, "relatorio", "figuras")

GRRS = ("GRR20203935 GRR20224759 GRR20223829 GRR20224377 GRR20221261")


INLINE_BULLET = re.compile(r"^-\s+")


def inline(s):
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\\textbf{\1}", s)
    s = re.sub(r"`([^`]+)`", r"\\texttt{\1}", s)
    return s


def esc(s):
    s = s.replace("\\", "\\textbackslash{}")
    for ch, rep in [("$", r"\$"), ("%", r"\%"), ("&", r"\&"), ("#", r"\#"),
                    ("_", r"\_"), ("{", r"\{"), ("}", r"\}"), ("~", r"\textasciitilde{}"),
                    ("^", r"\textasciicircum{}")]:
        s = s.replace(ch, rep)
    s = s.replace("→", r"$\rightarrow$").replace("←", r"$\leftarrow$").replace("×", r"$\times$")
    return s


def md_tex(text, shift=0):
    """Converte markdown simples -> LaTeX. shift move níveis de título p/ baixo."""
    lines = text.splitlines()
    out = []
    i = 0
    cmd = {1: "section", 2: "subsection", 3: "subsubsection"}
    while i < len(lines):
        raw = lines[i].rstrip()
        # título (detectar ANTES do escape)
        m = re.match(r"^(#{1,3})\s+(.*)$", raw)
        if m:
            lvl = min(len(m.group(1)) + shift, 4)
            t = inline(esc(m.group(2)))
            out.append(f"\\{cmd.get(lvl, 'subsubsection*')}" +
                       ("*" if lvl >= 4 else "") + f"{{{t}}}")
            i += 1
            continue
        # bloco de tabela
        if raw.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            rows = []
            for b in block:
                cells = [c.strip() for c in b.strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    continue
                rows.append(cells)
            if not rows:
                continue
            ncols = max(len(r) for r in rows)
            colspec = "|l" * ncols + "|"
            out.append(r"\begin{small}\noindent\resizebox{\textwidth}{!}{%")
            out.append(f"\\begin{{tabular}}{{{colspec}}}\\hline")
            for ri, r in enumerate(rows):
                cells = [inline(esc(c)) for c in r] + [""] * (ncols - len(r))
                if ri == 0:
                    cells = [f"\\textbf{{{c}}}" for c in cells]
                out.append(" & ".join(cells) + r" \\ \hline")
            out.append("\\end{tabular}}\\end{small}")
            continue
        # bloco de lista
        if INLINE_BULLET.match(raw):
            out.append("\\begin{itemize}")
            while i < len(lines) and INLINE_BULLET.match(lines[i].rstrip()):
                out.append("  \\item " + inline(esc(INLINE_BULLET.sub("", lines[i].rstrip()))))
                i += 1
            out.append("\\end{itemize}")
            continue
        if raw.strip() == "":
            out.append("")
            i += 1
            continue
        out.append(inline(esc(raw)))
        i += 1
    return "\n".join(out)


def figure(path, caption, maxwidth=r"0.92\textwidth"):
    return (f"\\begin{{center}}\n"
            f"\\includegraphics[width={maxwidth},keepaspectratio,height=0.85\\textheight]{{{path}}}\\\\\n"
            f"{{\\small {esc(caption)}}}\n"
            f"\\end{{center}}\n")


def contract(path):
    text = open(path, encoding="utf-8").read()
    lines = text.splitlines()
    titulo = lines[0].lstrip("# ")
    autor = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("Autor:")), "")
    body = md_tex("\n".join(l for l in lines[1:] if not l.startswith("Autor:")), shift=1)
    return (f"\\subsection{{{esc(titulo)}}}\n"
            f"{esc('Autor: ' + autor)}\\\\\n"
            f"{body}\n")


def main():
    os.makedirs(FIG, exist_ok=True)
    # copia figuras
    for d in ("01-dss", "03-interacao", "04-classes"):
        src = os.path.join(REN, d)
        for f in os.listdir(src):
            shutil.copy(os.path.join(src, f), os.path.join(FIG, f))

    dss = [("dss-01-cadastrar-projeto", "DSS 01 - Cadastrar Projeto (ECU001)"),
           ("dss-02-cadastrar-etapas", "DSS 02 - Cadastrar Etapas (ECU002)"),
           ("dss-03-adicionar-desenvolvedor", "DSS 03 - Adicionar Desenvolvedor (ECU003)"),
           ("dss-04-cadastrar-atividade", "DSS 04 - Cadastrar Atividade (ECU004)"),
           ("dss-05-cadastrar-item-fiscal", "DSS 05 - Cadastrar Item Fiscal (ECU005)"),
           ("dss-06-cadastrar-membro", "DSS 06 - Cadastrar Membro (ECU006)"),
           ("dss-07-gerar-relatorio", "DSS 07 - Gerar Relatório (ECU007)")]

    ops = ["cadastrarProjeto", "importarContrato", "cadastrarEtapasProjeto",
           "atualizarCronogramaEtapa", "adicionarDesenvolvedorProjeto", "cadastrarAtividade",
           "registrarHorasAtividade", "cadastrarItemFiscal", "cadastrarMembro", "gerarRelatorio"]

    p = []
    p.append(r"""% Trabalho Prático — Design de Software, CI1163, 2026-2 (UFPR)
% No Overleaf: defina relatorio/main.tex como arquivo principal e compile com pdfLaTeX.
\documentclass[a4paper,11pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[portuges]{babel}
\usepackage{lmodern}
\usepackage{graphicx}
\usepackage[margin=2cm]{geometry}
\usepackage{parskip}
\usepackage{float}
\usepackage{caption}
\captionsetup{font=small}
\begin{document}

\begin{titlepage}
\centering
\vspace*{4cm}
{\Huge\bfseries Sistema Ecomp\par}
\vspace{1cm}
{\Large Trabalho Prático\\ Design de Software\\ CI1163, 2026-2, Universidade Federal do Paraná\par}
\vspace{2cm}
{\large
Gustavo Gabriel Ripka, GRR20203935\\
Pedro Henrique Gurski, GRR20224759\\
Ulisses Curvello Ferreira, GRR20223829\\
Arthur Barreto Godoi, GRR20224377\\
Gabriel Shigueo, GRR20221261\par}
\end{titlepage}

\tableofcontents
\clearpage
""")

    p.append("\\section{Artefato 1 - Diagramas de Sequência de Sistema}\n")
    for nome, titulo in dss:
        p.append(figure(f"figuras/{nome}.png", titulo))

    p.append("\\clearpage\\section{Artefato 2 - Contratos de Operação}\n")
    for i in range(1, 11):
        for f in sorted(os.listdir(os.path.join(DOCS, "02-contratos"))):
            if f.startswith(f"contrato-{i:02d}-") and f.endswith(".md"):
                p.append(contract(os.path.join(DOCS, "02-contratos", f)))
                break

    p.append("\\clearpage\\section{Artefato 3 - Diagramas de Interação}\n")
    for i, op in enumerate(ops, 1):
        p.append(figure(f"figuras/interacao-{i:02d}-{op}.png", f"Interação {i:02d} - {op}"))

    p.append("\\clearpage\\section{Artefato 4 - Diagrama de Classes (Visão de Projeto)}\n")
    p.append(figure("figuras/diagrama-classes-projeto.png",
                    "Visão de projeto: UI → Controle → Domínio → Persistência",
                    maxwidth=r"\textwidth"))
    p.append(md_tex(open(os.path.join(DOCS, "04-classes", "README.md"), encoding="utf-8").read(), shift=1))

    p.append("\\clearpage\\section{Artefato 5 - Implementação}\n")
    p.append(r"""Software funcionando em Flask + SQLite (fontes em \texttt{src/} no repositório).
Como executar: \texttt{cd src \&\& pip3 install -r requirements.txt \&\& python3 app.py} $\rightarrow$ \texttt{http://localhost:5000}.

\clearpage""")
    p.append(md_tex(open(os.path.join(DOCS, "06-verificacao-validacao.md"), encoding="utf-8").read()))

    p.append("\\clearpage")
    p.append(md_tex(open(os.path.join(DOCS, "relatorio.md"), encoding="utf-8").read()))

    p.append(f"\n\\vfill\n{{\\small\\centering Equipe: {esc(GRRS)}\\par}}\n\\end{{document}}\n")

    out = os.path.join(REPO, "relatorio", "main.tex")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(p))
    print("TEX:", out)


if __name__ == "__main__":
    main()
