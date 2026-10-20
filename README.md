# 🌐 GlobalSIM - Etapa 1 (Gerenciamento de Países)

Projeto acadêmico da disciplina de Estrutura de Dados II. O GlobalSIM é um sistema de gerenciamento de cobertura eSIM internacional, utilizando estruturas de dados puras implementadas do zero.

## 👥 Equipe
* Membro 1: Guilherme Garboggini Melo Andrade
* Membro 2: João Victor Novaes Cirino
* Membro 3: Felipe Duque Flores Silva
* Membro 4: Emily Camile Veloz Valente 

## 🛠 Tecnologias e Estruturas Utilizadas
* **Linguagem:** Python 3 + Flask (Backend e Roteamento WSGI)
* **Interface:** HTML5 + Jinja2 + Bootstrap 5
* **Persistência:** JSON (Cold Storage)
* **Estrutura de Dados Core:** Tabela Hash com Encadeamento Separado (Separate Chaining), redimensionamento dinâmico e instrumentação de métricas ($O(1)$ médio para buscas). Implementada sem o uso do dicionário nativo do Python para fins de busca principal.

## 🚀 Diferencial: Planejador de Viagem Inteligente
Para o diferencial exigido nesta etapa, desenvolvemos o módulo **Planejador Inteligente**.
* **Problema:** Viajantes fazem roteiros multi-países e não sabem se terão cobertura contínua.
* **Solução na Etapa 1:** Uma interface onde o usuário insere uma sequência de destinos (ex: `BR, PT, ES, IT`). O sistema realiza buscas $O(1)$ na Tabela Hash e calcula o **Índice de Viabilidade de Cobertura**, retornando um relatório visual de quais paradas do roteiro estão cobertas pela nossa rede eSIM.
* **Evolução (Etapas 2 e 3):** Nas próximas etapas, este planejador utilizará Árvores B para vincular roteiros a pacotes de clientes e Grafos (Dijkstra) para sugerir a rota física de menor latência de rede.

## ⚙️ Como Executar
1. Crie o ambiente virtual: `python -m venv venv`
2. Ative o ambiente:
   * Windows: `venv\Scripts\activate`
   * Linux/Mac: `source venv/bin/activate`
3. Instale as dependências: `pip install flask`
4. Execute o servidor: `python app.py`
5. Acesse no navegador: `http://127.0.0.1:5000`