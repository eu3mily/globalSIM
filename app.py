from flask import Flask, flash, redirect, render_template, request, url_for
import json
import os
import re

from estruturas import TabelaHashPaises

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAMINHO_JSON = os.environ.get(
    "GLOBALSIM_PAISES_JSON",
    os.path.join(BASE_DIR, "arquivos", "paises.json"),
)
CAMPOS = ("pais", "regiao", "operadora", "tecnologia")
REGEX_CODIGO = re.compile(r"[A-Z]{2}")

app = Flask(__name__)
app.secret_key = os.environ.get("GLOBALSIM_SECRET", "globalsim-dev")

tabela_paises = TabelaHashPaises()


# ---------- Persistência: JSON <-> Tabela Hash ----------

def carregar_dados():
    """Carrega paises.json na Tabela Hash. Sem arquivo, a aplicação inicia vazia.
    JSON inválido interrompe a inicialização: não é ignorado em silêncio."""
    if not os.path.exists(CAMINHO_JSON):
        return
    with open(CAMINHO_JSON, "r", encoding="utf-8") as arquivo:
        registros = json.load(arquivo)
    for registro in registros:
        tabela_paises.inserir(registro["codigo"], registro)


def salvar_dados():
    """Grava a Tabela Hash em disco. Escreve em arquivo temporário e troca depois,
    para que uma falha no meio da gravação não corrompa o paises.json."""
    registros = sorted(tabela_paises.listar_todos(), key=lambda r: r["codigo"])
    temporario = CAMINHO_JSON + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(registros, arquivo, indent=4, ensure_ascii=False)
    os.replace(temporario, CAMINHO_JSON)


# ---------- Validação e apoio às rotas ----------

def ler_formulario(form, codigo=None):
    dados = {"codigo": codigo or form.get("codigo", "").strip().upper()}
    for campo in CAMPOS:
        dados[campo] = form.get(campo, "").strip()
    return dados


def validar(dados):
    erros = []
    if not REGEX_CODIGO.fullmatch(dados["codigo"]):
        erros.append("Código deve conter exatamente 2 letras (ex.: BR, PT).")
    for campo in CAMPOS:
        if not dados[campo]:
            erros.append(f"O campo '{campo}' é obrigatório.")
    return erros


def contexto_formulario(titulo, acao, dados, erros=()):
    """Contrato com o template paises.html: 'formulario' é None na listagem pura
    e, nos casos de cadastro e edição, recebe este dicionário."""
    return {"titulo": titulo, "acao": acao, "dados": dados, "erros": list(erros)}


def exibir_paises(formulario=None, status=200):
    paises = sorted(tabela_paises.listar_todos(), key=lambda p: p["codigo"])
    html = render_template(
        "paises.html",
        paises=paises,
        metricas=tabela_paises.obter_metricas(),
        formulario=formulario,
    )
    return html, status


# ---------- Rotas ----------

@app.route("/")
def index():
    return render_template("index.html", metricas=tabela_paises.obter_metricas())


@app.route("/paises")
def listar_paises():
    return exibir_paises()


@app.route("/paises/novo", methods=["GET", "POST"])
def criar_pais():
    acao = url_for("criar_pais")
    if request.method == "GET":
        return exibir_paises(contexto_formulario("Cadastrar país", acao, {}))

    dados = ler_formulario(request.form)
    erros = validar(dados)
    if not erros and tabela_paises.buscar(dados["codigo"]) is not None:
        erros.append(f"Já existe um país cadastrado com o código {dados['codigo']}.")
    if erros:
        return exibir_paises(contexto_formulario("Cadastrar país", acao, dados, erros), 400)

    tabela_paises.inserir(dados["codigo"], dados)
    salvar_dados()
    flash(f"País {dados['pais']} ({dados['codigo']}) cadastrado com sucesso.", "success")
    return redirect(url_for("listar_paises"))


@app.route("/paises/<codigo>/editar", methods=["GET", "POST"])
def editar_pais(codigo):
    codigo = codigo.upper()
    atual = tabela_paises.buscar(codigo)
    if atual is None:
        flash("País não encontrado.", "danger")
        return redirect(url_for("listar_paises"))

    titulo = f"Editar {codigo}"
    acao = url_for("editar_pais", codigo=codigo)
    if request.method == "GET":
        return exibir_paises(contexto_formulario(titulo, acao, atual))

    dados = ler_formulario(request.form, codigo=codigo)  # o código é a chave e não muda
    erros = validar(dados)
    if erros:
        return exibir_paises(contexto_formulario(titulo, acao, dados, erros), 400)

    # Na TabelaHashPaises, inserir() com chave existente atualiza o valor sem duplicar.
    tabela_paises.inserir(codigo, dados)
    salvar_dados()
    flash(f"Dados de {codigo} atualizados.", "info")
    return redirect(url_for("listar_paises"))


@app.route("/paises/<codigo>/remover", methods=["POST"])
def remover_pais(codigo):
    codigo = codigo.upper()
    if tabela_paises.remover(codigo):
        salvar_dados()
        flash(f"País {codigo} removido.", "success")
    else:
        flash("Não foi possível remover: código inexistente.", "danger")
    return redirect(url_for("listar_paises"))


@app.route("/cobertura", methods=["GET", "POST"])
def consultar_cobertura():
    codigo_busca = ""
    resultado = None
    pesquisado = False
    if request.method == "POST":
        codigo_busca = request.form.get("codigo", "").strip().upper()
        resultado = tabela_paises.buscar(codigo_busca)
        pesquisado = True
    return render_template(
        "cobertura.html",
        resultado=resultado,
        pesquisado=pesquisado,
        codigo_busca=codigo_busca,
    )


@app.route("/diferencial")
def diferencial():
    return render_template("diferencial.html")


# Dados são carregados na inicialização, como exige o enunciado.
carregar_dados()

@app.route("/planejador", methods=["GET", "POST"])
def planejador_roteiro():
    analise = None
    if request.method == "POST":
        roteiro_str = request.form.get("roteiro", "")
        # Limpa e separa os códigos digitados pelo usuário
        destinos_raw = [d.strip().upper() for d in roteiro_str.split(",") if d.strip()]
        total = len(destinos_raw)
        cobertos = 0
        destinos_processados = []

        # Faz a busca na Tabela Hash (O(1)) para cada país do roteiro
        for cod in destinos_raw:
            info = tabela_paises.buscar(cod)
            if info:
                cobertos += 1
                destinos_processados.append({
                    "codigo": cod, 
                    "nome": info["pais"], 
                    "coberto": True, 
                    "tecnologia": info["tecnologia"]
                })
            else:
                destinos_processados.append({
                    "codigo": cod, 
                    "nome": "Destino Fora de Área", 
                    "coberto": False, 
                    "tecnologia": "N/A"
                })

        # Calcula a porcentagem do roteiro que tem internet
        indice = round((cobertos / total) * 100, 1) if total > 0 else 0
        analise = {"destinos": destinos_processados, "indice_cobertura": indice}
        
    # Renderiza o arquivo com o nome exato que você escolheu
    return render_template("planejador_roteiro.html", analise=analise)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
