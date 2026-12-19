"""
Registro central de ferramentas.

Para criar uma ferramenta nova, basta decorar uma função com @ferramenta.
Ela passa a ser oferecida ao modelo automaticamente.

Ferramentas perigosas (que mexem em arquivos ou no PC) recebem perigosa=True e uma
função `prever(**args)` que SÓ simula e devolve (precisa_confirmar, texto).
O cérebro mostra esse texto, pergunta "Confirma?" e só executa depois do seu "sim".
"""

import inspect

FERRAMENTAS = {}


def ferramenta(descricao, parametros=None, obrigatorios=None, perigosa=False, prever=None):
    def decorador(func):
        FERRAMENTAS[func.__name__] = {
            "func": func,
            "perigosa": perigosa,
            "prever": prever,
            "schema": {
                "name": func.__name__,
                "description": descricao,
                "input_schema": {
                    "type": "object",
                    "properties": parametros or {},
                    "required": obrigatorios or [],
                },
            },
        }
        return func

    return decorador


def _curta(descricao):
    """Só a primeira frase (para mandar todas as ferramentas sem estourar a memória da IA)."""
    frase = descricao.split(". ")[0].strip()
    return frase if frase.endswith(".") else frase + "."


def schemas(nomes=None, curtas=False):
    """Formato que o Ollama espera (o mesmo da OpenAI). `nomes`: só essas ferramentas, nessa ordem."""
    escolhidas = FERRAMENTAS.values() if nomes is None else [FERRAMENTAS[n] for n in nomes if n in FERRAMENTAS]
    return [
        {
            "type": "function",
            "function": {
                "name": f["schema"]["name"],
                "description": _curta(f["schema"]["description"]) if curtas else f["schema"]["description"],
                "parameters": _sem_descricoes(f["schema"]["input_schema"]) if curtas else f["schema"]["input_schema"],
            },
        }
        for f in escolhidas
    ]


def _sem_descricoes(esquema):
    props = {k: {c: v for c, v in p.items() if c != "description"} for k, p in esquema.get("properties", {}).items()}
    return {**esquema, "properties": props}


def _filtrar(func, argumentos):
    aceitos = inspect.signature(func).parameters
    return {k: v for k, v in (argumentos or {}).items() if k in aceitos and v not in ("", None)}


def e_perigosa(nome):
    return nome in FERRAMENTAS and FERRAMENTAS[nome]["perigosa"]


def prever(nome, argumentos):
    """Simula a ação. Devolve (precisa_confirmar, texto)."""
    info = FERRAMENTAS[nome]
    if not info["prever"]:
        return True, f"Vou executar {nome}."
    try:
        return info["prever"](**_filtrar(info["prever"], argumentos))
    except Exception as erro:
        return False, f"Não consegui preparar '{nome}': {erro}"


def executar(nome, argumentos):
    if nome not in FERRAMENTAS:
        return f"A ferramenta '{nome}' não existe."
    func = FERRAMENTAS[nome]["func"]
    # Modelos locais às vezes inventam parâmetros extras: ignora o que a função não aceita
    argumentos = _filtrar(func, argumentos)
    try:
        resultado = func(**argumentos)
        return str(resultado)
    except Exception as erro:
        return f"Erro ao executar '{nome}': {erro}"
