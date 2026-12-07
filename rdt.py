#!/usr/bin/env python3
"""RDT - Relatório Diário do Trabalho.

Procura os teus projetos (com ou sem git), pede um resumo ao Ollama e
escreve notas Markdown ligadas entre si (para o grafo do Obsidian).

Uso:
    python rdt.py              # relatório de hoje
    python rdt.py 2026-12-07   # relatório de um dia específico
"""

import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

CONFIG = Path(__file__).with_name("rdt.json")
DEFAULT = {
    "vault_dir": "C:/Users/FITEC SOLUTION/Documents/Obsidian/RDT",
    "pasta_projetos": "D:/Projects",
    "projetos": {},
    "ignorar": ["arquivo", "archive", "backup"],
    "profundidade": 5,
    "ollama_url": "http://localhost:11434",
    "modelo": "llama3.2:3b",
    "dias_adormecido": 3,
}
SEMPRE_IGNORAR = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "target",
    ".idea",
    ".vscode",
}
GENERICOS = {
    "game",
    "app",
    "src",
    "frontend",
    "backend",
    "front",
    "back",
    "web",
    "api",
    "server",
    "client",
}
MARCADORES = (
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "composer.json",
)


def git(path, *args):
    r = subprocess.run(
        ["git", "-C", path, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if r.returncode != 0 and r.stderr.strip():
        print(f"⚠ git: {r.stderr.strip().splitlines()[0]}", file=sys.stderr)
    return r.stdout.strip() if r.returncode == 0 else ""


# ---------- descoberta de projetos ----------
def subpastas(base, ignorar):
    try:
        itens = sorted(p for p in base.iterdir() if p.is_dir())
    except OSError:
        return []
    return [
        p
        for p in itens
        if p.name.lower() not in SEMPRE_IGNORAR
        and not any(x in p.name.lower() for x in ignorar)
    ]


def descobrir(base, ignorar, max_prof):
    """Desce pelas pastas até achar a raiz de um projeto (git ou marcadores)."""
    if not base.is_dir():
        print(f"⚠ A pasta '{base}' não existe.")
        return {}
    achados = {}

    def registar(p, tem_git):
        nome = p.name
        if nome.lower() in GENERICOS or nome in achados:
            nome = f"{p.parent.name}-{p.name}"
        achados[nome] = (str(p), tem_git)

    def andar(p, prof):
        if (p / ".git").exists():
            registar(p, True)
            return
        if any((p / m).exists() for m in MARCADORES):
            registar(p, False)
            return
        if prof < max_prof:
            for sub in subpastas(p, ignorar):
                andar(sub, prof + 1)

    for sub in subpastas(base, ignorar):
        andar(sub, 1)
    return achados


# ---------- recolha de dados ----------
def recolher(path, dia):
    desde, ate = f"{dia} 00:00:00", f"{dia} 23:59:59"
    commits = git(
        path, "log", "--all", f"--since={desde}", f"--until={ate}", "--pretty=%h %s"
    ).splitlines()
    ficheiros = sorted(
        {
            f
            for f in git(
                path,
                "log",
                "--all",
                f"--since={desde}",
                f"--until={ate}",
                "--name-only",
                "--pretty=format:",
            ).splitlines()
            if f
        }
    )
    pendente = git(path, "status", "--porcelain").splitlines()
    ultimo = git(path, "log", "-1", "--format=%cs")
    return {
        "commits": commits,
        "ficheiros": ficheiros,
        "pendente": pendente,
        "ultimo": ultimo,
        "sem_git": False,
    }


def recolher_sem_git(path, dia):
    """Sem git: usa a data de modificação dos ficheiros."""
    alvo = datetime.strptime(dia, "%Y-%m-%d").date()
    hoje, recente = [], None
    for raiz, dirs, ficheiros in os.walk(path):
        dirs[:] = [d for d in dirs if d.lower() not in SEMPRE_IGNORAR]
        for f in ficheiros:
            fp = os.path.join(raiz, f)
            try:
                dt = datetime.fromtimestamp(os.path.getmtime(fp)).date()
            except OSError:
                continue
            if recente is None or dt > recente:
                recente = dt
            if dt == alvo:
                hoje.append(os.path.relpath(fp, path))
    hoje.sort()
    return {
        "commits": [],
        "ficheiros": hoje,
        "pendente": [f"?? {h}" for h in hoje],
        "ultimo": recente.isoformat() if recente else "",
        "sem_git": True,
    }


def dias_parado(ultimo, dia):
    if not ultimo:
        return None
    return (
        datetime.strptime(dia, "%Y-%m-%d") - datetime.strptime(ultimo, "%Y-%m-%d")
    ).days


# ---------- resumo ----------
def resumir(cfg, nome, d):
    prompt = (
        f"És o diário de um programador. Projeto: {nome}.\n"
        "Commits de hoje:\n" + ("\n".join(d["commits"]) or "(nenhum ainda)") + "\n"
        f"Ficheiros mexidos: {', '.join(d['ficheiros'][:30])}\n"
        f"Ficheiros por commitar: "
        f"{', '.join(l[3:] for l in d['pendente'][:30])}\n\n"
        "Escreve em português, no máximo 3 linhas curtas, neste formato:\n"
        "Feito: ...\nA meio: ...\nAmanhã começa por: ...\n"
        "Não inventes nada que não esteja nos dados."
    )
    corpo = json.dumps(
        {"model": cfg["modelo"], "prompt": prompt, "stream": False}
    ).encode()
    req = urllib.request.Request(
        cfg["ollama_url"] + "/api/generate", corpo, {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            texto = json.load(r)["response"]
        return re.sub(r"<think>.*?</think>", "", texto, flags=re.S).strip()
    except Exception:
        return None  # Ollama desligado: usa o resumo simples


def resumo_simples(d):
    if d["sem_git"]:
        return f"- {len(d['pendente'])} ficheiros alterados hoje"
    linhas = [f"- {c}" for c in d["commits"]] or ["- sem commits"]
    if d["pendente"]:
        linhas.append(f"- {len(d['pendente'])} alterações por commitar")
    return "\n".join(linhas)


# ---------- notas ----------
def atualizar_projeto(vault, nome, dia, linha, adormecido):
    f = vault / "Projetos" / f"{nome}.md"
    if f.exists():
        corpo = re.sub(
            r"\A---\n.*?\n---\n", "", f.read_text(encoding="utf-8"), flags=re.S
        )
    else:
        corpo = f"# {nome}\n\n"
    if linha and f"- [[{dia}]]" not in corpo:
        corpo = corpo.rstrip("\n") + f"\n- [[{dia}]] — {linha}\n"
    tags = "[projeto, adormecido]" if adormecido else "[projeto]"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"---\ntags: {tags}\n---\n{corpo}", encoding="utf-8")


def main():
    if not CONFIG.exists():
        CONFIG.write_text(
            json.dumps(DEFAULT, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"Criei {CONFIG} com os valores por defeito.")
    cfg = {**DEFAULT, **json.loads(CONFIG.read_text(encoding="utf-8-sig"))}
    dia = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    vault = Path(cfg["vault_dir"])

    projetos = {n: (p, True) for n, p in cfg["projetos"].items()}
    ignorar = [x.lower() for x in cfg["ignorar"]]
    for nome, info in descobrir(
        Path(cfg["pasta_projetos"]), ignorar, cfg["profundidade"]
    ).items():
        projetos.setdefault(nome, info)
    if not projetos:
        print(f"⚠ Nenhum projeto em '{cfg['pasta_projetos']}'.")

    secoes, adormecidos = [], []
    for nome, (path, tem_git) in projetos.items():
        if tem_git and not (Path(path) / ".git").exists():
            print(f"⚠ {nome}: '{path}' não existe ou não é um repositório git")
            continue
        d = recolher(path, dia) if tem_git else recolher_sem_git(path, dia)
        if d["sem_git"]:
            print(f"• {nome} (sem git): {len(d['pendente'])} ficheiros alterados hoje")
        else:
            print(
                f"• {nome}: {len(d['commits'])} commits, "
                f"{len(d['pendente'])} por commitar"
            )
        parado = dias_parado(d["ultimo"], dia)
        adorm = parado is not None and parado >= cfg["dias_adormecido"]
        if adorm:
            adormecidos.append(f"- [[{nome}]] (parado há {parado} dias)")
        if d["commits"] or d["pendente"]:
            texto = resumir(cfg, nome, d) or resumo_simples(d)
            if d["sem_git"]:
                stats = f"**Ficheiros alterados hoje:** {len(d['pendente'])}"
            else:
                stats = (
                    f"**Commits:** {len(d['commits'])} · "
                    f"**Por commitar:** {len(d['pendente'])}"
                )
            secoes.append(f"## [[{nome}]]\n{texto}\n\n{stats}\n")
            primeira = next(
                (l.strip("-* ").strip() for l in texto.splitlines() if l.strip()), ""
            )
            atualizar_projeto(vault, nome, dia, primeira[:120], adorm)
        else:
            atualizar_projeto(vault, nome, dia, "", adorm)

    nota = f"---\ndata: {dia}\ntags: [rdt]\n---\n"
    nota += "\n".join(secoes) if secoes else "Sem atividade registada.\n"
    if adormecidos:
        nota += "\n## Adormecidos\n" + "\n".join(adormecidos) + "\n"
    saida = vault / "Diario" / f"{dia}.md"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(nota, encoding="utf-8")
    print(f"Relatório gravado em {saida}")


if __name__ == "__main__":
    main()
