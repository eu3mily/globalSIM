from flask import Flask, flash, redirect, render_template, request, url_for
import json
import os
import random
import re

from estruturas import ArvoreB, Grafo, TabelaHashPaises, comparar_graus
from servicos.pacotes import buscar_pacote, carregar_pacotes, listar_pacotes, pacote_cobre
from servicos.planejador import analisar_roteiro, normalizar_destinos
from servicos.roteiro_rede import analisar_roteiro_na_rede, combinar_indice
from servicos.visualizacao import montar_desenho
from rotas.rede import bp as rede_bp
from rotas.buscas import bp as buscas_bp
from rotas.consulta_rede import bp as consulta_rede_bp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAMINHO_JSON = os.environ.get(
    "GLOBALSIM_PAISES_JSON",
    os.path.join(BASE_DIR, "arquivos", "paises.json"),
)
CAMINHO_CLIENTES = os.environ.get(
    "GLOBALSIM_CLIENTES_JSON",
    os.path.join(BASE_DIR, "arquivos", "clientes.json"),
)
CAMINHO_REDE = os.environ.get(
    "GLOBALSIM_REDE_JSON",
    os.path.join(BASE_DIR, "arquivos", "rede.json"),
)
CAMPOS = ("pais", "regiao", "operadora", "tecnologia")
REGEX_CODIGO = re.compile(r"[A-Z]{2}")

# Grau mínimo da Árvore B de clientes (convenção CLRS): de 2 a 5 chaves por nó.
GRAU_MINIMO_CLIENTES = 3

app = Flask(__name__)
app.secret_key = os.environ.get("GLOBALSIM_SECRET", "globalsim-dev")

tabela_paises = TabelaHashPaises()
arvore_clientes = ArvoreB(t=GRAU_MINIMO_CLIENTES)
# Índice secundário eSIM -> id do cliente, com a Tabela Hash da Etapa 1.
# Garante eSIMs únicos em O(1) médio, sem percorrer todos os clientes.
indice_esims = TabelaHashPaises()
# Próximo valor de "ordem_cadastro"; atualizado em carregar_clientes().
proxima_ordem_cadastro = 1
# Etapa 3: rede internacional (Grafo ponderado); recriado em carregar_rede().
grafo_rede = Grafo()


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


# ---------- Persistência: JSON <-> Árvore B (clientes) ----------
#
# O clientes.json é gravado na ORDEM DE CADASTRO (campo "ordem_cadastro"), e não
# ordenado por id. A inserção na Árvore B é determinística: reinserir na mesma
# ordem reconstrói exatamente a mesma árvore (mesma altura, nós e divisões).
# Gravar ordenado por id faria a carga inserir em ordem crescente, gerando uma
# árvore mais alta e com nós pela metade.

def carregar_clientes(caminho=None):
    """Recria a Árvore B (e o índice de eSIMs) a partir do clientes.json.
    Sem arquivo, começa vazia."""
    global arvore_clientes, indice_esims, proxima_ordem_cadastro
    caminho = caminho or CAMINHO_CLIENTES
    arvore_clientes = ArvoreB(t=GRAU_MINIMO_CLIENTES)
    indice_esims = TabelaHashPaises()
    proxima_ordem_cadastro = 1
    if not os.path.exists(caminho):
        return
    with open(caminho, "r", encoding="utf-8") as arquivo:
        registros = json.load(arquivo)

    # Ordena por segurança (arquivo editado à mão); quem não tem o campo vai ao fim.
    registros.sort(key=lambda r: r.get("ordem_cadastro", float("inf")))
    for registro in registros:
        if "ordem_cadastro" not in registro:
            registro["ordem_cadastro"] = proxima_ordem_cadastro
        if not arvore_clientes.inserir(registro["id"], registro):
            raise ValueError(f"clientes.json tem o id {registro['id']} repetido.")
        if registro.get("esim"):
            if indice_esims.buscar(registro["esim"]) is not None:
                raise ValueError(f"clientes.json tem o eSIM {registro['esim']} repetido.")
            indice_esims.inserir(registro["esim"], {"id": registro["id"]})
        proxima_ordem_cadastro = max(proxima_ordem_cadastro, registro["ordem_cadastro"] + 1)


def salvar_clientes(caminho=None):
    """Grava a Árvore B em disco na ordem de cadastro (gravação atômica)."""
    caminho = caminho or CAMINHO_CLIENTES
    registros = sorted(arvore_clientes.listar_em_ordem(), key=lambda r: r["ordem_cadastro"])
    temporario = caminho + ".tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(registros, arquivo, indent=4, ensure_ascii=False)
    os.replace(temporario, caminho)


# ---------- Persistência: JSON <-> Grafo (rede) ----------

def carregar_rede(caminho=None):
    """Recria o Grafo a partir do rede.json. Só entram países da Tabela Hash,
    por isso deve ser chamada DEPOIS de carregar_dados()."""
    global grafo_rede
    grafo_rede = Grafo()
    avisos = grafo_rede.carregar_json(
        caminho or CAMINHO_REDE,
        codigos_validos=lambda codigo: tabela_paises.buscar(codigo) is not None,
    )
    for aviso in avisos:
        print("[rede]", aviso)


def salvar_rede(caminho=None):
    """Grava o Grafo em disco (gravação atômica, como o clientes.json)."""
    grafo_rede.salvar_json(caminho or CAMINHO_REDE)


def reservar_ordem_cadastro() -> int:
    """Devolve a ordem de cadastro de um cliente novo e avança o contador."""
    global proxima_ordem_cadastro
    ordem = proxima_ordem_cadastro
    proxima_ordem_cadastro += 1
    return ordem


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
    return render_template(
        "index.html",
        metricas=tabela_paises.obter_metricas(),
        metricas_arvore=arvore_clientes.obter_metricas(),
    )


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
    grafo_rede.adicionar_vertice(dados["codigo"])  # país novo entra na rede (sem conexões)
    salvar_rede()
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
        grafo_rede.remover_vertice(codigo)  # remove o vértice e todas as conexões dele
        salvar_rede()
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


# ---------- Clientes ----------
#
# Toda consulta de cliente passa pela Árvore B (arvore_clientes). Contrato com os
# templates do Membro 3:
#   clientes.html        -> clientes, pagina, total_paginas, metricas_arvore,
#                           formulario, pacotes, status_opcoes
#   cliente_detalhe.html -> cliente, pacote, pacotes, caminho, busca
#   arvore.html          -> metricas_arvore, niveis, comparacao, busca, id_busca,
#                           media_comparacoes_lista

CLIENTES_POR_PAGINA = 50
NIVEIS_DESENHADOS = 3          # níveis da Árvore B desenhados na página /arvore
GRAUS_COMPARADOS = (2, 3, 5, 10)
STATUS_CLIENTE = ("ativo", "inativo", "suspenso")
REGEX_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
ID_MINIMO, ID_MAXIMO = 10000, 99999  # ids de 5 dígitos


def ler_id_cliente(texto):
    """Converte o id digitado em int. Devolve None se não for um id válido."""
    texto = (texto or "").strip()
    if not texto.isdigit():
        return None
    id_cliente = int(texto)
    return id_cliente if ID_MINIMO <= id_cliente <= ID_MAXIMO else None


def gerar_id_livre():
    """Sorteia um id de 5 dígitos que ainda não está na Árvore B."""
    if len(arvore_clientes) >= ID_MAXIMO - ID_MINIMO + 1:
        raise RuntimeError("Não há mais ids de 5 dígitos disponíveis.")
    while True:
        candidato = random.randint(ID_MINIMO, ID_MAXIMO)
        if arvore_clientes.buscar(candidato) is None:
            return candidato


def gerar_esim_livre():
    """Sorteia um eSIM (ESIM-xxxxx) que ainda não está no índice de eSIMs."""
    while True:
        candidato = f"ESIM-{random.randint(10000, 99999)}"
        if indice_esims.buscar(candidato) is None:
            return candidato


def ler_formulario_cliente(form):
    return {
        "id": form.get("id", "").strip(),
        "nome": " ".join(form.get("nome", "").split()),
        "email": form.get("email", "").strip().lower(),
        "status": form.get("status", "").strip().lower(),
        "pacote": form.get("pacote", "").strip(),
    }


def validar_cliente(dados, tem_esim):
    """Valida nome, e-mail, status e pacote. 'tem_esim': o cliente já possui eSIM."""
    erros = []
    if len(dados["nome"]) < 3:
        erros.append("O nome deve ter pelo menos 3 caracteres.")
    if not REGEX_EMAIL.fullmatch(dados["email"]):
        erros.append("Informe um e-mail válido (ex.: maria@email.com).")
    if dados["status"] not in STATUS_CLIENTE:
        erros.append("Status deve ser ativo, inativo ou suspenso.")
    if dados["pacote"] and buscar_pacote(dados["pacote"]) is None:
        erros.append(f"Pacote {dados['pacote']} não existe.")
    if dados["status"] == "ativo" and not tem_esim and not dados["pacote"]:
        erros.append("Cliente ativo precisa de eSIM: escolha um pacote para associar.")
    return erros


def exibir_clientes(formulario=None, status=200):
    registros = arvore_clientes.listar_em_ordem()  # percurso em ordem: já sai ordenado por id
    total_paginas = max(1, -(-len(registros) // CLIENTES_POR_PAGINA))
    pagina = min(max(request.args.get("pagina", 1, type=int), 1), total_paginas)
    inicio = (pagina - 1) * CLIENTES_POR_PAGINA
    html = render_template(
        "clientes.html",
        clientes=registros[inicio:inicio + CLIENTES_POR_PAGINA],
        pagina=pagina,
        total_paginas=total_paginas,
        total_clientes=len(registros),
        metricas_arvore=arvore_clientes.obter_metricas(),
        formulario=formulario,
        pacotes=listar_pacotes(),
        status_opcoes=STATUS_CLIENTE,
    )
    return html, status


@app.route("/clientes")
def listar_clientes():
    return exibir_clientes()


@app.route("/clientes/buscar")
def buscar_cliente():
    """Formulário 'buscar por ID' da listagem (GET: não altera dados)."""
    id_cliente = ler_id_cliente(request.args.get("id"))
    if id_cliente is None:
        flash("Informe um ID de cliente com 5 dígitos.", "warning")
        return redirect(url_for("listar_clientes"))
    return redirect(url_for("detalhar_cliente", id_cliente=id_cliente))


@app.route("/clientes/novo", methods=["GET", "POST"])
def criar_cliente():
    acao = url_for("criar_cliente")
    titulo = "Cadastrar cliente"
    if request.method == "GET":
        return exibir_clientes(contexto_formulario(titulo, acao, {"status": "ativo"}))

    dados = ler_formulario_cliente(request.form)
    erros = validar_cliente(dados, tem_esim=False)
    if dados["id"]:
        id_cliente = ler_id_cliente(dados["id"])
        if id_cliente is None:
            erros.append("O ID deve ter 5 dígitos (10000 a 99999) ou ficar em branco.")
        elif arvore_clientes.buscar(id_cliente) is not None:
            erros.append(f"Já existe um cliente com o ID {id_cliente}.")
    if erros:
        return exibir_clientes(contexto_formulario(titulo, acao, dados, erros), 400)

    id_cliente = ler_id_cliente(dados["id"]) if dados["id"] else gerar_id_livre()
    pacote = int(dados["pacote"]) if dados["pacote"] else None
    esim = gerar_esim_livre() if pacote else None
    cliente = {
        "id": id_cliente,
        "nome": dados["nome"],
        "email": dados["email"],
        "esim": esim,
        "pacote": pacote,
        "status": dados["status"],
        "ordem_cadastro": reservar_ordem_cadastro(),
    }
    arvore_clientes.inserir(id_cliente, cliente)
    if esim:
        indice_esims.inserir(esim, {"id": id_cliente})
    salvar_clientes()
    flash(f"Cliente {cliente['nome']} cadastrado com o ID {id_cliente}.", "success")
    return redirect(url_for("detalhar_cliente", id_cliente=id_cliente))


@app.route("/clientes/<int:id_cliente>")
def detalhar_cliente(id_cliente):
    cliente = arvore_clientes.buscar(id_cliente)
    busca = arvore_clientes.obter_metricas()["ultima_busca"]  # caminho desta busca
    if cliente is None:
        flash(f"Cliente {id_cliente} não encontrado "
              f"({busca['nos_visitados']} nós visitados na Árvore B).", "danger")
        return redirect(url_for("listar_clientes"))
    return render_template(
        "cliente_detalhe.html",
        cliente=cliente,
        pacote=buscar_pacote(cliente["pacote"]),
        pacotes=listar_pacotes(),
        caminho=busca["caminho"],
        busca=busca,
    )


@app.route("/clientes/<int:id_cliente>/editar", methods=["GET", "POST"])
def editar_cliente(id_cliente):
    atual = arvore_clientes.buscar(id_cliente)
    if atual is None:
        flash("Cliente não encontrado.", "danger")
        return redirect(url_for("listar_clientes"))

    titulo = f"Editar cliente {id_cliente}"
    acao = url_for("editar_cliente", id_cliente=id_cliente)
    if request.method == "GET":
        return exibir_clientes(contexto_formulario(titulo, acao, atual))

    # id, eSIM, pacote e ordem de cadastro não mudam aqui (eSIM/pacote: rota associar).
    dados = ler_formulario_cliente(request.form)
    dados["pacote"] = ""
    erros = validar_cliente(dados, tem_esim=bool(atual["esim"]))
    if erros:
        dados.update(id=id_cliente, esim=atual["esim"], pacote=atual["pacote"])
        return exibir_clientes(contexto_formulario(titulo, acao, dados, erros), 400)

    atualizado = dict(atual, nome=dados["nome"], email=dados["email"], status=dados["status"])
    arvore_clientes.atualizar(id_cliente, atualizado)
    salvar_clientes()
    flash(f"Dados do cliente {id_cliente} atualizados.", "info")
    return redirect(url_for("detalhar_cliente", id_cliente=id_cliente))


@app.route("/clientes/<int:id_cliente>/associar", methods=["POST"])
def associar_pacote(id_cliente):
    """Associa um pacote ao cliente. Se ele ainda não tem eSIM, gera um e o ativa."""
    atual = arvore_clientes.buscar(id_cliente)
    if atual is None:
        flash("Cliente não encontrado.", "danger")
        return redirect(url_for("listar_clientes"))

    pacote = buscar_pacote(request.form.get("pacote"))
    if pacote is None:
        flash("Escolha um pacote válido.", "danger")
        return redirect(url_for("detalhar_cliente", id_cliente=id_cliente))

    atualizado = dict(atual, pacote=pacote["codigo"])
    mensagem = f"Pacote {pacote['nome']} associado ao cliente {id_cliente}."
    if not atual["esim"]:
        atualizado["esim"] = gerar_esim_livre()
        atualizado["status"] = "ativo"
        indice_esims.inserir(atualizado["esim"], {"id": id_cliente})
        mensagem += f" eSIM {atualizado['esim']} gerado e cliente ativado."

    arvore_clientes.atualizar(id_cliente, atualizado)
    salvar_clientes()
    flash(mensagem, "success")
    return redirect(url_for("detalhar_cliente", id_cliente=id_cliente))


@app.route("/arvore")
def painel_arvore():
    """
    Instrumentação da Árvore B de clientes:
      - métricas da árvore real (altura, nós, divisões, elementos, t);
      - os primeiros níveis, para desenhar a estrutura;
      - comparação de graus: a mesma base, na mesma ordem de cadastro, montada
        com outros valores de t (a linha t = 3 coincide com a árvore real);
      - busca opcional (?id=12345) mostrando o caminho percorrido.
    """
    id_busca = request.args.get("id", "").strip()
    busca = None
    if id_busca:
        id_cliente = ler_id_cliente(id_busca)
        if id_cliente is None:
            flash("Informe um ID de cliente com 5 dígitos.", "warning")
        else:
            arvore_clientes.buscar(id_cliente)
            busca = arvore_clientes.obter_metricas()["ultima_busca"]

    registros = sorted(arvore_clientes.listar_em_ordem(), key=lambda r: r["ordem_cadastro"])
    return render_template(
        "arvore.html",
        metricas_arvore=arvore_clientes.obter_metricas(),
        niveis=arvore_clientes.listar_niveis(max_niveis=NIVEIS_DESENHADOS),
        comparacao=comparar_graus(registros, graus=GRAUS_COMPARADOS),
        busca=busca,
        id_busca=id_busca,
        # Referência: busca sequencial numa lista compara, em média, (n + 1) / 2 chaves.
        media_comparacoes_lista=round((len(registros) + 1) / 2, 1),
    )


# Dados são carregados na inicialização, como exige o enunciado.
# ---------- Consulta integrada e Planejador ----------

@app.route("/consulta", methods=["GET", "POST"])
def consulta_integrada():
    """Cliente (Árvore B) + país de destino (Tabela Hash) + pacote do cliente.
    É só consulta: não altera dados, então segue o padrão da /cobertura."""
    contexto = {
        "pesquisado": False, "id_digitado": "", "codigo_digitado": "",
        "erros": [], "avisos": [], "cliente": None, "pacote": None,
        "pais": None, "pacote_cobre": False, "caminho": [], "busca": None,
    }
    if request.method == "POST":
        contexto["pesquisado"] = True
        contexto["id_digitado"] = request.form.get("id_cliente", "").strip()
        contexto["codigo_digitado"] = request.form.get("codigo", "").strip().upper()
        erros, avisos = contexto["erros"], contexto["avisos"]

        # 1. Árvore B: cliente e o caminho percorrido pela busca.
        id_cliente = ler_id_cliente(contexto["id_digitado"])
        if id_cliente is None:
            erros.append("ID do cliente inválido: informe 5 dígitos (10000 a 99999).")
        else:
            cliente = arvore_clientes.buscar(id_cliente)
            busca = arvore_clientes.obter_metricas()["ultima_busca"]
            contexto["busca"] = busca
            contexto["caminho"] = busca["caminho"]
            if cliente is None:
                erros.append(f"Cliente {id_cliente} não encontrado na Árvore B.")
            else:
                contexto["cliente"] = cliente
                contexto["pacote"] = buscar_pacote(cliente["pacote"])
                if cliente["status"] != "ativo":
                    avisos.append(f"Cliente com status {cliente['status']}.")
                if contexto["pacote"] is None:
                    avisos.append("Cliente sem pacote associado.")

        # 2. Tabela Hash: o país de destino.
        codigo = contexto["codigo_digitado"]
        if not codigo:
            erros.append("Informe o código do país de destino.")
        else:
            pais = tabela_paises.buscar(codigo)
            if pais is None:
                erros.append(f"O país {codigo} não tem cobertura cadastrada.")
            contexto["pais"] = pais

        # 3. Veredito: o pacote do cliente cobre a região do destino?
        if contexto["pais"] and contexto["pacote"]:
            contexto["pacote_cobre"] = pacote_cobre(contexto["pacote"], contexto["pais"]["regiao"])

    return render_template("consulta.html", **contexto)


@app.route("/planejador", methods=["GET", "POST"])
def planejador_roteiro():
    """Lê o formulário, chama o serviço servicos/planejador.py e renderiza o resultado.
    A aplicação do pacote recomendado é feita pela rota associar_pacote."""
    formulario = {"roteiro": "", "id_cliente": "", "dias": "", "perfil": "moderado"}
    erros = []
    analise = None
    if request.method == "POST":
        formulario["roteiro"] = request.form.get("roteiro", "").strip()
        formulario["id_cliente"] = request.form.get("id_cliente", "").strip()
        formulario["dias"] = request.form.get("dias", "").strip()
        formulario["perfil"] = request.form.get("perfil", "moderado").strip()

        id_cliente = None
        if formulario["id_cliente"]:
            id_cliente = ler_id_cliente(formulario["id_cliente"])
            if id_cliente is None:
                erros.append("ID do cliente inválido: informe 5 dígitos ou deixe em branco.")
        if not formulario["dias"].isdigit():
            erros.append("Informe a duração da viagem em dias (número inteiro).")

        if not erros:
            analise = analisar_roteiro(
                tabela_paises, arvore_clientes, formulario["roteiro"],
                id_cliente, int(formulario["dias"]), formulario["perfil"],
            )
            if "erro" in analise:
                erros.append(analise["erro"])
                analise = None

    # Módulo 4 (Etapa 3): a mesma lista de códigos que o planejador da Etapa 2 usa
    # (normalizar_destinos) vai para o Grafo. O 1º país é a origem.
    rede = desenho_rede = None
    if analise:
        rede = analisar_roteiro_na_rede(grafo_rede, tabela_paises,
                                        normalizar_destinos(formulario["roteiro"]),
                                        retornar=request.values.get("voltar_origem") == "1")
        if not rede["erros"]:
            rede["indice_com_latencia"] = combinar_indice(analise["indice"], rede["nota_latencia"])
        desenho_rede = montar_desenho(grafo_rede, caminho=rede.get("rota_completa"),
                                      rotulos=rede.get("rotulos"))

    return render_template("planejador_roteiro.html", analise=analise, formulario=formulario, erros=erros,
                           rede=rede, desenho_rede=desenho_rede)


# ---------- Carregamento inicial (depois das rotas) ----------

carregar_dados()
carregar_pacotes()
carregar_clientes()
carregar_rede()  # depois de carregar_dados(): a rede consulta a Tabela Hash

# Os Blueprints da Etapa 3 pedem as estruturas ATUAIS a cada requisição
# (as carregar_* recriam as globais), via rotas/contexto.py.
app.config["OBTER_ESTRUTURAS"] = lambda: {
    "tabela": tabela_paises, "arvore": arvore_clientes, "grafo": grafo_rede}
app.config["SALVAR_REDE"] = lambda: salvar_rede()
app.register_blueprint(rede_bp)
app.register_blueprint(buscas_bp)
app.register_blueprint(consulta_rede_bp)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
