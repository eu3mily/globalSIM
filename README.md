# 🌐 GlobalSIM — Etapas 1, 2 e 3

Projeto acadêmico da disciplina Estruturas de Dados II (UNEB). O GlobalSIM administra países atendidos, clientes e eSIMs de uma operadora internacional de internet móvel, com estruturas de dados implementadas do zero.

## 👥 Equipe
* **Felipe Duque Flores Silva:** Árvore B, instrumentação e comparação de graus (`estruturas/arvore_b.py`), e Tabela Hash da Etapa 1 (`estruturas/tabela_hash.py`).
* **Guilherme Garboggini Melo Andrade:** backend de clientes, gerador da base, persistência e integração final (`app.py`, `scripts/gerar_clientes.py`).
* **João Victor Novaes Cirino:** interface web, templates Jinja, Bootstrap e CSS (`templates/`, `static/`).
* **Emily Camile Veloz Valente:** pacotes de serviço, consulta integrada, Planejador de Viagem v2 e documentação (`servicos/pacotes.py`, `servicos/planejador.py`, `README.md`).

## 🛠 Tecnologias e estruturas
* **Linguagem e web:** Python 3 + Flask (roteamento, `request`, `render_template()`, `redirect()`, `url_for()`, mensagens `flash`) e Jinja2 com Bootstrap 5.
* **Persistência:** JSON (`arquivos/paises.json`, `arquivos/clientes.json` e `arquivos/rede.json`), gravado de forma atômica (arquivo temporário e `os.replace`).
* **Tabela Hash (Etapa 1):** encadeamento separado, função hash polinomial, redimensionamento dinâmico e instrumentação. Guarda os países (chave: código de 2 letras) e o índice de eSIMs (eSIM → id do cliente).
* **Árvore B (Etapa 2):** guarda os clientes, com o id como chave.
* **Grafo (Etapa 3):** a rede internacional de países, ponderada pela latência, em lista de adjacência (`estruturas/grafo.py`), persistida em `arquivos/rede.json`.
* **Políticas de busca:** nenhuma busca de cliente é feita na lista do JSON. Toda busca passa pela Árvore B.

## 📘 Etapa 1: países e cobertura
* Cadastro, consulta de cobertura por código, listagem, alteração e remoção de países.
* Os dados de `paises.json` são carregados na Tabela Hash ao iniciar o servidor.

## 📘 Etapa 2: clientes, pacotes e Árvore B

### Árvore B
* **Grau mínimo t = 3**, seguindo a convenção do Cormen/CLRS: cada nó tem de 2 a 5 chaves (a raiz pode ter menos).
* **Divisão preventiva:** ao descer na árvore, um nó cheio (5 chaves) é dividido antes de receber a nova chave. Assim a inserção nunca precisa voltar para cima.
* **Instrumentação:** a página `/arvore` mostra altura, total de nós, divisões e a última busca. A busca mostra o caminho percorrido, da raiz até o nó onde parou, com os nós visitados e as comparações feitas.
* **Comparação de graus:** `comparar_graus()` monta uma árvore para cada grau (2, 3, 5 e 10) com os mesmos dados e compara altura, divisões e média de nós visitados.
* **Persistência na ordem de cadastro:** `clientes.json` é gravado na ordem em que os clientes entraram (`ordem_cadastro`), e não ordenado por id. A inserção é determinística, então reinserir na mesma ordem reconstrói a mesma árvore depois de reiniciar. Gravado ordenado por id, a árvore sai mais alta (altura 6 em vez de 5) e com mais divisões (491 em vez de 310).
* **Ids aleatórios de 5 dígitos:** ids sequenciais fariam a árvore crescer só pela direita e as divisões ficariam artificiais.

### Clientes e eSIMs
* Cadastro, consulta por id, listagem paginada, alteração e associação de pacote.
* Um cliente com status `ativo` precisa ter eSIM. Ao associar um pacote a um cliente sem eSIM, a rota gera o eSIM e ativa o cliente.
* O eSIM é único: o índice de eSIMs, com a Tabela Hash, garante a unicidade em O(1) médio.

### Pacotes de serviço
Os pacotes ficam em `arquivos/pacotes.json`. São só 5 registros, então o enunciado permite guardá-los em lista. A busca aqui é linear, sem estrutura principal.

| Código | Nome | Dados | Validade | Regiões | Preço |
|---|---|---|---|---|---|
| 101 | Europa Basic | 5 GB | 15 dias | Europa | R$ 19,90 |
| 102 | Europa Plus | 10 GB | 30 dias | Europa | R$ 34,90 |
| 201 | América Basic | 5 GB | 15 dias | América do Sul, do Norte e Central | R$ 19,90 |
| 202 | América Plus | 15 GB | 30 dias | América do Sul, do Norte e Central | R$ 44,90 |
| 301 | Global | 20 GB | 30 dias | todas (`*`) | R$ 69,90 |

Os preços são provisórios e podem ser ajustados em `arquivos/pacotes.json`. Não há pacote regional para a Ásia: um roteiro com o Japão só é atendido pelo Global.

### Consulta integrada (`/consulta`)
Recebe o id do cliente e o código do país de destino, e mostra dois blocos:
1. **Árvore B:** o cliente e o caminho da busca.
2. **Tabela Hash:** o país, a região e a tecnologia.

Por fim, dá o veredito: o pacote do cliente cobre ou não a região do destino. A rota não altera dados.

### Planejador de Viagem v2 (diferencial)
Responde: "o pacote deste cliente serve para este roteiro? Se não, qual é o pacote ideal?"

A lógica fica em `servicos/planejador.py`, separada das rotas. Ela recebe as estruturas por parâmetro.

**Entrada:** roteiro (ex.: `BR, PT, ES, IT`), id do cliente (opcional), duração em dias e perfil de uso (leve 0,3 GB/dia, moderado 0,7 GB/dia, intenso 1,5 GB/dia).

**Passos:**
1. **Tabela Hash:** cada destino é buscado uma vez. Códigos repetidos não contam duas vezes.
2. **Árvore B:** cliente e pacote atual, com os nós visitados na busca.
3. **Compatibilidade:** porcentagem dos destinos cobertos que o pacote atual atende.
4. **Recomendação:** consumo = dias × perfil. Procura o conjunto de pacotes mais barato que cubra todas as regiões do roteiro, tenha validade maior ou igual à duração e some dados suficientes.
5. **Índice de Roteiro (0 a 100):** com cliente, 50% cobertura + 30% compatibilidade + 20% tecnologia. Sem cliente, 70% cobertura + 30% tecnologia. A tecnologia vale 5G = 1,0, 4G = 0,7 e 3G = 0,4.
6. **Ação:** o botão "Aplicar pacote recomendado ao cliente" envia o pacote único para a rota de associação. Ela atualiza a Árvore B, salva em `clientes.json` e redireciona (PRG).

**Por que força bruta na recomendação:** com 5 pacotes há 2⁵ − 1 = 31 combinações não vazias. Testar todas é simples de explicar e garante a melhor resposta. Às vezes "Europa Plus + América Basic" sai mais barato que o Global, e às vezes não.

## 📘 Etapa 3: grafo, rotas de menor latência e diferencial integrado

### O grafo
* **Representação:** grafo ponderado **não direcionado**. Cada país é um vértice (mesmo código de 2 letras da Tabela Hash), cada conexão é uma aresta e o peso é a **latência simulada em ms** (inteiro positivo).
* **Lista de adjacência** (`{país: {vizinho: latência}}`): a rede é esparsa (8 países, 13 conexões, densidade 0,464), então guardar só o que existe custa O(V + E) e listar vizinhos custa O(grau). Uma matriz gastaria V² posições.
* **Integração com a Tabela Hash:** só entram na rede países que a Tabela Hash encontra. Cadastrar um país cria o vértice (isolado) e removê-lo apaga o vértice e as conexões.
* **Persistência:** `rede.json` é carregado no grafo ao iniciar o servidor e gravado de forma atômica a cada alteração.

### Algoritmos
| Algoritmo | Estrutura auxiliar | Complexidade | Onde aparece |
|---|---|---|---|
| BFS (largura) | fila (`deque`) | O(V + E) | `/rede/buscas`, caminho com menos saltos |
| DFS (profundidade) | pilha (lista) | O(V + E) | `/rede/buscas` |
| Dijkstra | fila de prioridade (`heapq`) | O((V + E) log V) | `/consulta-rede`, `/planejador` |

A BFS minimiza o número de conexões e o Dijkstra minimiza a latência total. De BR a IT, a BFS acha `BR → ES → IT` (200 ms) e o Dijkstra acha `BR → PT → FR → IT` (185 ms). O Dijkstra só é correto com pesos não negativos; por isso a latência precisa ser um inteiro positivo.

### Páginas novas
* `/rede/`: resumo, lista de adjacência, desenho em SVG, cadastro e remoção de conexões e inclusão de um país já cadastrado na rede.
* `/rede/buscas`: BFS e DFS a partir de um país, com ordem de visita, níveis e instrumentação.
* `/consulta-rede`: cliente (Árvore B) → país (Tabela Hash) → pacote → rede (Grafo) → rota de menor latência (Dijkstra), passo a passo.

### Diferencial: o Planejador usa a rede (`servicos/roteiro_rede.py`)
O Planejador da Etapa 2 continua igual e ganha a rede:
1. **Matriz de latências:** um Dijkstra completo a partir de cada país do roteiro.
2. **Melhor ordem de visita:** testa todas as permutações dos destinos (o primeiro país digitado é a origem e fica fixo) e escolhe a de menor latência total. É uma versão pequena do Problema do Caixeiro Viajante, por força bruta, como a recomendação de pacotes da Etapa 2. Limite de 6 destinos além da origem (720 ordens). Para roteiros maiores usaríamos o vizinho mais próximo ou programação dinâmica (Held-Karp).
3. **Trechos reais:** o caminho de cada trecho pode passar por países fora do roteiro (ex.: `ES → FR → IT` custa 55 ms, menos que a conexão direta de 60 ms).
4. **Opção de voltar ao país de origem** no fim da viagem.
5. **Latência no Índice de Roteiro:** a latência média por trecho vira uma nota (até 60 ms = 1,0; 300 ms ou mais = 0,0; linear entre os dois). **Índice com latência = 80% do índice da Etapa 2 + 20% da nota.** O índice original continua sendo mostrado ao lado.

Exemplo: `BR, IT, PT, ES` digitado nessa ordem custa 265 ms; a melhor ordem é `BR → PT → ES → IT`, com 190 ms (economia de 75 ms). Com índice da Etapa 2 igual a 80 e nota 0,986, o índice com latência é 0,8 × 80 + 0,2 × 98,6 = 83,7.

## ⚙️ Como executar
1. Crie e ative o ambiente virtual:
   * Windows: `python -m venv venv` e depois `venv\Scripts\activate`
   * Linux/Mac: `python3 -m venv venv` e depois `source venv/bin/activate`
2. Instale as dependências: `pip install -r requirements.txt`
3. Gere a base de clientes (1.000 registros, seed fixa): `python scripts/gerar_clientes.py --forcar`
4. Inicie o servidor: `python app.py`
5. Acesse `http://127.0.0.1:5000` no navegador.

## 🧪 Como testar
Na raiz do projeto, rode a suíte completa:

```
python -m unittest discover -s testes -p "teste_*.py" -v
```

Os testes gravam os dados de clientes numa pasta temporária, então não alteram o `clientes.json` do projeto.

### Roteiro de teste manual
1. **Países (Etapa 1):** em `/paises`, cadastre um país com código repetido e veja a recusa. Altere um país e confira o `paises.json`.
2. **Clientes:** em `/clientes`, abra um cliente pelo id. Veja o caminho da busca na Árvore B.
3. **Árvore B:** em `/arvore`, confira altura, nós e divisões, e a comparação de graus.
4. **Consulta integrada:** em `/consulta`, use um id de cliente e o país `IT`. Veja os dois blocos e o veredito.
5. **Planejador:** em `/planejador`, use o roteiro `JP` com 5 dias. A recomendação deve ser o Global. Repita com um cliente e confira compatibilidade e Índice de Roteiro.
6. **Aplicar pacote:** no Planejador com cliente, clique em "Aplicar pacote recomendado". O pacote do cliente muda na página de detalhe.
7. **Rede (Etapa 3):** em `/rede/`, crie a conexão `BR–JP` com 300 ms e remova-a depois. Em `/rede/buscas`, compare BFS e DFS a partir de `BR`.
8. **Consulta de conectividade:** em `/consulta-rede`, use um cliente com pacote e destino `IT`: a rota deve ser `BR → PT → FR → IT` (185 ms). Remova a conexão `PT–FR` e repita: passa a ser `BR → PT → ES → FR → IT` (190 ms). Recrie `PT–FR` com 35 ms.
9. **Planejador na rede:** em `/planejador`, use o roteiro `BR, IT, PT, ES` com 10 dias. A melhor ordem deve economizar 75 ms e o índice com latência aparece ao lado do índice da Etapa 2.
10. **Persistência:** pare o servidor (`Ctrl+C`), suba de novo com `python app.py` e confira que países e clientes voltam com os mesmos dados.

## 🚀 Possíveis evoluções
* Sequência de visita para roteiros grandes com o vizinho mais próximo ou Held-Karp, em vez de força bruta.
* Latências medidas em vez de simuladas, e rede com mais países.
* Remoção de clientes na Árvore B (não exigida no enunciado).
