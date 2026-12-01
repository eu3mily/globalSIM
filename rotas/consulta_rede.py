"""Consulta final integrada (Módulo 3): Árvore B x Tabela Hash x Grafo.
Só consulta (não altera dados), por isso usa GET. A lógica fica em
servicos/consulta_conectividade.py; aqui só há HTTP."""

from flask import Blueprint, render_template, request

from rotas.contexto import estruturas
from servicos.consulta_conectividade import consultar_conectividade
from servicos.visualizacao import montar_desenho

bp = Blueprint("consulta_rede", __name__)


@bp.get("/consulta-rede")
def consulta_rede():
    e = estruturas()
    id_digitado = request.args.get("cliente", "").strip()
    origem = request.args.get("origem", "BR").strip().upper()
    destino = request.args.get("destino", "").strip().upper()

    resultado = None
    if id_digitado or destino:
        resultado = consultar_conectividade(
            e["arvore"], e["tabela"], e["grafo"], id_digitado, origem, destino)

    caminho = resultado["rota"]["codigos"] if resultado and resultado["rota"] else []
    return render_template(
        "consulta_rede.html",
        vertices=e["grafo"].vertices(),
        id_digitado=id_digitado, origem=origem, destino=destino,
        resultado=resultado,
        desenho=montar_desenho(e["grafo"], caminho=caminho),
    )
