"""Rotas da rede (Módulo 1): visualizar vértices/arestas e gerenciar conexões.
A lógica fica em estruturas/grafo.py; aqui só há HTTP (GET/POST + PRG)."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from rotas.contexto import estruturas, salvar_rede
from servicos.visualizacao import montar_desenho

bp = Blueprint("rede", __name__, url_prefix="/rede")


def _grafo():
    return estruturas()["grafo"]


def _tabela():
    return estruturas()["tabela"]


@bp.get("/")
def rede():
    grafo, tabela = _grafo(), _tabela()
    vertices = []
    for codigo in grafo.vertices():
        pais = tabela.buscar(codigo)
        vertices.append({
            "codigo": codigo,
            "pais": pais["pais"] if pais else "?",
            "grau": grafo.grau(codigo),
            "vizinhos": grafo.vizinhos(codigo),
        })
    return render_template(
        "rede.html",
        vertices=vertices,
        arestas=grafo.arestas(),
        resumo=grafo.resumo(),
        metricas=grafo.metricas,
        desenho=montar_desenho(grafo),
    )


@bp.post("/conexoes")
def adicionar_conexao():
    origem = request.form.get("origem", "")
    destino = request.form.get("destino", "")
    latencia = request.form.get("latencia", "")
    try:
        nova = _grafo().adicionar_aresta(origem, destino, latencia)
        salvar_rede()
        flash(f"Conexão {origem}–{destino} {'criada' if nova else 'atualizada'} ({latencia} ms).", "success")
    except ValueError as erro:
        flash(str(erro), "danger")
    return redirect(url_for("rede.rede"))


@bp.post("/conexoes/remover")
def remover_conexao():
    origem = request.form.get("origem", "")
    destino = request.form.get("destino", "")
    if _grafo().remover_aresta(origem, destino):
        salvar_rede()
        flash(f"Conexão {origem}–{destino} removida.", "success")
    else:
        flash("Conexão não encontrada.", "warning")
    return redirect(url_for("rede.rede"))


@bp.post("/vertices")
def adicionar_vertice():
    """Inclui na rede um país que já está na Tabela Hash."""
    codigo = request.form.get("codigo", "").strip().upper()
    if not _tabela().buscar(codigo):
        flash(f"{codigo} não está cadastrado na Tabela Hash.", "danger")
    elif _grafo().adicionar_vertice(codigo):
        salvar_rede()
        flash(f"{codigo} adicionado à rede.", "success")
    else:
        flash(f"{codigo} já faz parte da rede.", "info")
    return redirect(url_for("rede.rede"))
