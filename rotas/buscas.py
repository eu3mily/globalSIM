"""Página /rede/buscas: BFS e DFS a partir de uma origem (Módulo 2)."""

from flask import Blueprint, flash, render_template, request

from rotas.contexto import estruturas
from servicos.visualizacao import montar_desenho

bp = Blueprint("buscas", __name__, url_prefix="/rede")


@bp.get("/buscas")
def buscas():
    grafo = estruturas()["grafo"]
    origem = request.args.get("origem", "BR").strip().upper()
    destino = request.args.get("destino", "").strip().upper()
    contexto = {
        "origem": origem, "destino": destino, "vertices": grafo.vertices(),
        "bfs": None, "dfs": None, "menos_saltos": None,
        "desenho_bfs": None, "desenho_dfs": None,
    }
    try:
        bfs = grafo.bfs(origem)
        dfs = grafo.dfs(origem)
        caminho = []
        if destino:
            if destino not in grafo.vertices():
                raise ValueError(f"País {destino} não está na rede.")
            caminho = grafo.caminho_menos_saltos(origem, destino)
            contexto["menos_saltos"] = caminho
            if not caminho:
                flash(f"Não há caminho de {origem} até {destino}.", "warning")
        rot_bfs = {v: f"{i}º" for i, v in enumerate(bfs["ordem"], 1)}
        rot_dfs = {v: f"{i}º" for i, v in enumerate(dfs["ordem"], 1)}
        contexto.update(
            bfs=bfs,
            dfs=dfs,
            desenho_bfs=montar_desenho(grafo, caminho=caminho, rotulos=rot_bfs),
            desenho_dfs=montar_desenho(grafo, rotulos=rot_dfs),
        )
    except ValueError as erro:
        flash(str(erro), "danger")
    return render_template("buscas.html", **contexto)
