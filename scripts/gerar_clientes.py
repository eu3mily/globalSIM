# scripts/gerar_clientes.py
"""
Gera a base de clientes do GlobalSIM (arquivos/clientes.json).

Uso, a partir da raiz do projeto:
    python scripts/gerar_clientes.py                 # 1.000 clientes, semente 2026
    python scripts/gerar_clientes.py --forcar        # sobrescreve um clientes.json existente
    python scripts/gerar_clientes.py --quantidade 5000 --semente 7 --saida /tmp/clientes.json

Decisões:
  - Semente fixa: a mesma semente gera sempre a mesma base (reproduzível).
  - IDs aleatórios de 5 dígitos, sem repetição. IDs sequenciais fariam a
    Árvore B crescer só pela direita e as divisões ficariam artificiais.
  - "ordem_cadastro" (1, 2, 3, ...) registra a ordem de inserção. O app grava
    o JSON nessa ordem, então ao reiniciar a Árvore B é reconstruída idêntica.
  - Cerca de 10% dos clientes ficam sem eSIM e sem pacote, para demonstrar a
    associação de eSIM e pacote pela interface.
"""

import argparse
import json
import os
import random
import unicodedata

QUANTIDADE_PADRAO = 1000
SEMENTE_PADRAO = 2026
RAIZ_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA_PADRAO = os.path.join(RAIZ_PROJETO, "arquivos", "clientes.json")

# Códigos dos pacotes do enunciado (arquivos/pacotes.json).
CODIGOS_PACOTES = (101, 102, 201, 202, 301)
PROPORCAO_SEM_ESIM = 0.10
# Status dos clientes que têm eSIM (quem não tem eSIM fica "inativo").
STATUS_COM_ESIM = ("ativo", "inativo", "suspenso")
PESOS_STATUS = (80, 12, 8)

NOMES = (
    "Ana", "Beatriz", "Bruna", "Camila", "Carla", "Daniela", "Eduarda", "Fernanda",
    "Gabriela", "Helena", "Isabela", "Júlia", "Larissa", "Letícia", "Luana", "Mariana",
    "Maria", "Natália", "Patrícia", "Rafaela", "Sofia", "Tatiane", "Valentina", "Yasmin",
    "André", "Bruno", "Caio", "Carlos", "Daniel", "Diego", "Eduardo", "Felipe",
    "Gabriel", "Guilherme", "Gustavo", "Henrique", "Igor", "João", "José", "Lucas",
    "Marcos", "Mateus", "Paulo", "Pedro", "Rafael", "Rodrigo", "Thiago", "Vinícius",
)

SOBRENOMES = (
    "Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves", "Pereira",
    "Lima", "Gomes", "Costa", "Ribeiro", "Martins", "Carvalho", "Almeida", "Lopes",
    "Soares", "Fernandes", "Vieira", "Barbosa", "Rocha", "Dias", "Nascimento", "Andrade",
    "Moreira", "Nunes", "Marques", "Machado", "Mendes", "Freitas", "Cardoso", "Ramos",
    "Gonçalves", "Santana", "Teixeira", "Araújo", "Melo", "Barros", "Cirino", "Duque",
)


def sem_acentos(texto: str) -> str:
    """'João' -> 'joao' (para montar e-mails válidos)."""
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c)).lower()


def gerar_clientes(quantidade: int, semente: int) -> list[dict]:
    if not 1 <= quantidade <= 90000:
        raise ValueError("A quantidade deve estar entre 1 e 90.000 (IDs de 5 dígitos).")

    aleatorio = random.Random(semente)
    ids = aleatorio.sample(range(10000, 100000), quantidade)
    numeros_esim = aleatorio.sample(range(10000, 100000), quantidade)  # eSIMs únicos

    clientes = []
    for ordem, (id_cliente, numero_esim) in enumerate(zip(ids, numeros_esim), start=1):
        nome = aleatorio.choice(NOMES)
        sobrenome = aleatorio.choice(SOBRENOMES)

        if aleatorio.random() < PROPORCAO_SEM_ESIM:
            esim, pacote, status = None, None, "inativo"
        else:
            esim = f"ESIM-{numero_esim}"
            pacote = aleatorio.choice(CODIGOS_PACOTES)
            status = aleatorio.choices(STATUS_COM_ESIM, weights=PESOS_STATUS)[0]

        clientes.append({
            "id": id_cliente,
            "nome": f"{nome} {sobrenome}",
            "email": f"{sem_acentos(nome)}.{sem_acentos(sobrenome)}{id_cliente}@email.com",
            "esim": esim,
            "pacote": pacote,
            "status": status,
            "ordem_cadastro": ordem,
        })
    return clientes


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera a base de clientes do GlobalSIM.")
    parser.add_argument("--quantidade", type=int, default=QUANTIDADE_PADRAO)
    parser.add_argument("--semente", type=int, default=SEMENTE_PADRAO)
    parser.add_argument("--saida", default=SAIDA_PADRAO)
    parser.add_argument("--forcar", action="store_true",
                        help="sobrescreve o arquivo de saída se ele já existir")
    args = parser.parse_args()

    if os.path.exists(args.saida) and not args.forcar:
        parser.error(f"{args.saida} já existe. Use --forcar para sobrescrever "
                     "(os clientes cadastrados pela interface serão perdidos).")

    clientes = gerar_clientes(args.quantidade, args.semente)
    with open(args.saida, "w", encoding="utf-8") as arquivo:
        json.dump(clientes, arquivo, indent=4, ensure_ascii=False)

    sem_esim = sum(1 for c in clientes if c["esim"] is None)
    print(f"{len(clientes)} clientes gerados em {args.saida} "
          f"(semente {args.semente}, {sem_esim} sem eSIM/pacote).")


if __name__ == "__main__":
    main()
