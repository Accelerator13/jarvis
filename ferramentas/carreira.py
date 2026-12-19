"""
Carreira: procura vagas de dev e adapta o currículo para cada uma.

- buscar_vagas: procura na Gupy (API pública do portal de vagas) e filtra pelo que você
  aceita: remoto, ou presencial/híbrido na sua cidade. Tira vagas de pleno/sênior e calcula
  a compatibilidade de cada vaga com o seu currículo.
- adaptar_curriculo: pega a vaga (número da lista, link ou texto), reescreve o resumo com
  a IA local destacando o que a vaga pede e você TEM, reordena competências e projetos e
  salva um .docx em Documentos\\Jarvis\\Curriculos. Nunca inventa experiência: tudo sai do
  seu curriculo.json. O que a vaga pede e você não tem aparece só para você, como "lacunas".

Seu currículo fica em curriculo.json, na pasta do Jarvis (pessoal, fica fora do GitHub).
Modelo com dados fictícios: curriculo.exemplo.json.

No .env (opcional):
    JARVIS_VAGAS_CIDADE=Uberlândia     (padrão: JARVIS_CIDADE)
    JARVIS_VAGAS_CARGO=desenvolvedor front-end
"""

import html
import json
import os
import re
import unicodedata
import webbrowser
from datetime import datetime
from pathlib import Path

import requests

from .registro import ferramenta

PASTA = Path(__file__).resolve().parent.parent
ARQ_CURRICULO = PASTA / "curriculo.json"
ARQ_VAGAS = PASTA / "vagas.json"
API_GUPY = "https://portal.api.gupy.io/api/v1/jobs"

SENIORIDADE_ALTA = re.compile(
    r"\b(senior|sr|pleno|pl|especialista|lead|lider|tech lead|coordenador|gerente|head|staff|"
    r"principal|arquiteto|iii|ii)\b")

# Palavras-chave técnicas: nome mostrado -> padrões (texto já sem acento e minúsculo)
PALAVRAS = {
    "HTML": [r"\bhtml5?\b"], "CSS": [r"\bcss3?\b"], "JavaScript": [r"\bjavascript\b", r"\bjs\b", r"\becmascript\b"],
    "TypeScript": [r"\btypescript\b"], "React": [r"\breact(\.?js)?\b"],
    "React Native": [r"\breact native\b"], "Next.js": [r"\bnext\.?js\b"], "Vue": [r"\bvue(\.?js)?\b"],
    "Angular": [r"\bangular\b"], "Node.js": [r"\bnode(\.?js)?\b"], "Express": [r"\bexpress(\.?js)?\b"],
    "Git": [r"\bgit\b", r"\bgithub\b", r"\bgitlab\b"], "Tailwind": [r"\btailwind\b"],
    "Sass": [r"\bsass\b", r"\bscss\b"], "Bootstrap": [r"\bbootstrap\b"], "jQuery": [r"\bjquery\b"],
    "Testes automatizados": [r"\btestes? (automatizad|unitari|e2e)", r"\btdd\b", r"\bjest\b", r"\bvitest\b",
                             r"\bcypress\b", r"\bplaywright\b", r"\btesting library\b"],
    "APIs REST": [r"\bapis?\b", r"\brest(ful)?\b"], "SQL": [r"\bsql\b", r"\bmysql\b", r"\bpostgre"],
    "MongoDB": [r"\bmongo"], "Python": [r"\bpython\b"], "PHP": [r"\bphp\b"], "Java": [r"\bjava\b"],
    "C#": [r"\bc#", r"\.net\b"], "Docker": [r"\bdocker\b"], "CI/CD": [r"\bci/?cd\b", r"\bgithub actions\b"],
    "Figma": [r"\bfigma\b"], "Responsividade": [r"\brespons"], "Acessibilidade": [r"\bacessibilidade\b", r"\bwcag\b"],
    "Metodologias ágeis": [r"\bscrum\b", r"\bkanban\b", r"\bageis?\b", r"\bagil\b"],
    "Inglês": [r"\bingles\b", r"\benglish\b"], "PWA": [r"\bpwa\b"], "Vite": [r"\bvite\b"],
    "Redux": [r"\bredux\b"], "WordPress": [r"\bwordpress\b"], "IA / LLM": [r"\bllm\b", r"\binteligencia artificial\b",
                                                                          r"\bopenai\b", r"\bgemini\b"],
}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def _sem_html(texto):
    texto = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", str(texto or ""), flags=re.I)
    texto = re.sub(r"<li[^>]*>", "\n- ", texto, flags=re.I)
    texto = html.unescape(re.sub(r"<[^>]+>", " ", texto))
    return "\n".join(" ".join(l.split()) for l in texto.splitlines() if l.strip())


def _palavras(texto):
    t = _normalizar(texto)
    return {nome for nome, padroes in PALAVRAS.items() if any(re.search(p, t) for p in padroes)}


# ---------------------------------------------------------------- currículo

def _curriculo():
    try:
        dados = json.loads(ARQ_CURRICULO.read_text(encoding="utf-8"))
        return dados if isinstance(dados, dict) and dados.get("nome") else None
    except (OSError, ValueError):
        return None


def _texto_curriculo(cv):
    partes = [cv.get("titulo", ""), cv.get("resumo", "")]
    for itens in (cv.get("competencias") or {}).values():
        partes += itens
    for p in cv.get("projetos") or []:
        partes += [p.get("nome", "")] + list(p.get("descricao") or [])
    for e in cv.get("experiencias") or []:
        partes += [e.get("cargo", "")] + list(e.get("descricao") or [])
    partes += list(cv.get("formacao") or []) + list(cv.get("idiomas") or [])
    return "\n".join(str(p) for p in partes)


def _compatibilidade(texto_vaga, cv):
    pedidas = _palavras(texto_vaga)
    tenho = _palavras(_texto_curriculo(cv)) if cv else set()
    tem = sorted(pedidas & tenho)
    faltam = sorted(pedidas - tenho)
    nota = round(100 * len(tem) / len(pedidas)) if pedidas else None
    return nota, tem, faltam


# ---------------------------------------------------------------- vagas

def _cidade():
    from .info import cidade_padrao

    return os.getenv("JARVIS_VAGAS_CIDADE", "").strip() or cidade_padrao()


def _gupy(termo, limite=60):
    r = requests.get(API_GUPY, params={"jobName": termo, "offset": 0, "limit": limite},
                     headers={"User-Agent": "Mozilla/5.0 Jarvis"}, timeout=12)
    r.raise_for_status()
    return r.json().get("data") or []


def _aceita_local(vaga, cidade):
    tipo = _normalizar(vaga.get("workplaceType"))
    if vaga.get("isRemoteWork") or tipo == "remote":
        return "remoto"
    if _normalizar(vaga.get("city")) == _normalizar(cidade):
        return "híbrido" if tipo == "hybrid" else "presencial"
    return None


def _buscar_na_web(cargo, cidade):
    from ddgs import DDGS

    consulta = f"vaga {cargo} júnior (remoto OR {cidade})"
    return [{"titulo": r.get("title", ""), "url": r.get("href", ""), "empresa": "", "local": "",
             "descricao": r.get("body", ""), "publicada": "", "nota": None, "tem": [], "faltam": []}
            for r in DDGS().text(consulta, region="br-pt", timelimit="w", max_results=8)]


@ferramenta(
    "Procura vagas de emprego de desenvolvedor (Gupy) que o usuário aceita: remotas ou na cidade dele. "
    "Tira vagas de pleno/sênior e mostra a compatibilidade com o currículo. "
    "Use para 'procura vagas pra mim', 'tem vaga de front-end?'.",
    parametros={"cargo": {"type": "string",
                          "description": "Cargo procurado (padrão: desenvolvedor front-end)"},
                "so_remoto": {"type": "boolean", "description": "true para só vagas remotas"}},
)
def buscar_vagas(cargo="", so_remoto=False):
    cargo = cargo or os.getenv("JARVIS_VAGAS_CARGO", "desenvolvedor front-end")
    cidade = _cidade()
    cv = _curriculo()
    termos = [cargo]
    if "front" in _normalizar(cargo):
        termos += ["front-end", "frontend", "desenvolvedor web", "react"]

    vistas, vagas, origem = set(), [], "Gupy"
    try:
        for termo in termos:
            for v in _gupy(termo):
                if v.get("id") in vistas:
                    continue
                vistas.add(v.get("id"))
                if SENIORIDADE_ALTA.search(_normalizar(v.get("name"))):
                    continue
                local = _aceita_local(v, cidade)
                if not local or (so_remoto and local != "remoto"):
                    continue
                descricao = _sem_html(v.get("description"))
                nota, tem, faltam = _compatibilidade(f"{v.get('name')}\n{descricao}", cv)
                vagas.append({
                    "titulo": v.get("name", ""), "empresa": v.get("careerPageName", ""),
                    "local": local if local == "remoto" else f"{local} em {v.get('city')}",
                    "url": v.get("jobUrl", ""), "publicada": str(v.get("publishedDate", ""))[:10],
                    "descricao": descricao, "nota": nota, "tem": tem, "faltam": faltam,
                })
    except Exception:
        origem = "busca na web"
        try:
            vagas = _buscar_na_web(cargo, cidade)
        except Exception as erro:
            return f"Não consegui procurar vagas agora: {erro}"

    if not vagas:
        return (f"Não achei vagas de {cargo} remotas ou em {cidade} agora "
                "(já tirando pleno e sênior). Tento outro cargo?")
    vagas.sort(key=lambda v: (v["nota"] or 0, v["publicada"]), reverse=True)
    vagas = vagas[:15]
    for i, v in enumerate(vagas, 1):
        v["numero"] = i
    ARQ_VAGAS.write_text(json.dumps({"buscado_em": datetime.now().isoformat(timespec="minutes"),
                                     "vagas": vagas}, ensure_ascii=False, indent=1), encoding="utf-8")

    linhas = []
    for v in vagas[:6]:
        nota = f", {v['nota']}% compatível" if v["nota"] is not None else ""
        empresa = f" na {v['empresa']}" if v["empresa"] else ""
        linhas.append(f"{v['numero']}) {v['titulo']}{empresa} ({v['local'] or 'ver link'}{nota})")
    dica = "" if cv else " (Crie o curriculo.json para eu calcular a compatibilidade.)"
    return (f"{len(vagas)} vaga(s) via {origem}, da mais compatível para a menos: " + "; ".join(linhas) +
            ". Diga 'abre a vaga 2' ou 'adapta meu currículo pra vaga 1'." + dica)


def _vaga_salva(numero):
    try:
        dados = json.loads(ARQ_VAGAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for v in dados.get("vagas", []):
        if v.get("numero") == numero:
            return v
    return None


@ferramenta(
    "Abre no navegador uma vaga da última busca, pelo número. Use para 'abre a vaga 2'.",
    parametros={"numero": {"type": "integer", "description": "Número da vaga na lista"}},
    obrigatorios=["numero"],
)
def abrir_vaga(numero):
    v = _vaga_salva(int(numero))
    if not v:
        return "Não achei essa vaga. Peça 'procura vagas' primeiro."
    if not v.get("url"):
        return "Essa vaga não tem link."
    webbrowser.open(v["url"])
    return f"Abri a vaga {numero}: {v['titulo']}."


# ---------------------------------------------------------------- currículo adaptado

def _resolver_vaga(vaga):
    texto = str(vaga or "").strip()
    if re.fullmatch(r"\d{1,2}", texto):
        v = _vaga_salva(int(texto))
        if not v:
            raise ValueError("não achei essa vaga na última busca. Peça 'procura vagas' primeiro.")
        return v["titulo"], v.get("empresa") or "Empresa", v.get("descricao") or v["titulo"]
    if texto.startswith("http"):
        from .internet import _ler_pagina

        conteudo = _ler_pagina(texto)
        if not conteudo:
            raise ValueError("não consegui ler a página da vaga. Cole o texto da vaga no HUD.")
        dominio = re.sub(r"^www\.", "", texto.split("/")[2]).split(".")[0]
        return "Vaga", dominio.capitalize(), conteudo
    if len(texto) < 40:
        raise ValueError("mande o número da vaga, o link ou o texto completo da vaga.")
    return "Vaga", "Empresa", texto


def _resumo_com_ia(cv, titulo, descricao, tem):
    import ollama
    from config import MODELO

    pedido = f"""Você ajusta currículos. Reescreva o RESUMO do candidato para a vaga abaixo.
Regras obrigatórias:
- Use SÓ fatos que estão no currículo. Nunca invente experiência, empresa, tempo, nível ou tecnologia.
- 3 ou 4 frases, em português, primeira pessoa implícita (sem "eu"), tom profissional e direto.
- Destaque primeiro o que a vaga pede e o candidato tem: {", ".join(tem) or "o que combinar"}.
- Responda só um JSON: {{"resumo": "..."}}

VAGA: {titulo}
{descricao[:3500]}

CURRÍCULO:
{_texto_curriculo(cv)[:3500]}"""
    from config import CONTEXTO, MANTER_IA

    # mesmo tamanho de memória do cérebro: assim o Ollama não recarrega a IA só para isso
    resposta = ollama.chat(model=MODELO, messages=[{"role": "user", "content": pedido}], think=False,
                           format="json", options={"temperature": 0.3, "num_ctx": CONTEXTO}, keep_alive=MANTER_IA)
    conteudo = resposta["message"]["content"] if isinstance(resposta, dict) else resposta.message.content
    resumo = str(json.loads(conteudo).get("resumo", "")).strip()
    if len(resumo) < 80:
        raise ValueError("resumo curto demais")
    return resumo


def _ordenar_por_relevancia(itens, pedidas, texto_de):
    def pontos(item):
        return len(_palavras(texto_de(item)) & pedidas)
    return sorted(itens, key=pontos, reverse=True)


def _nome_arquivo(texto):
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z0-9 _-]", "", texto).strip()[:40] or "Vaga"


def _pasta_curriculos():
    pasta = Path(os.path.expandvars(os.getenv("JARVIS_CURRICULOS", ""))) if os.getenv("JARVIS_CURRICULOS") \
        else Path.home() / "Documents" / "Jarvis" / "Curriculos"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def _salvar_docx(cv, resumo, competencias, projetos, caminho):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    doc = Document()
    estilo = doc.styles["Normal"]
    estilo.font.name = "Calibri"
    estilo.font.size = Pt(11)
    estilo.paragraph_format.line_spacing = 1.0
    for secao in doc.sections:
        secao.top_margin = secao.bottom_margin = Pt(36)
        secao.left_margin = secao.right_margin = Pt(46)
    azul = RGBColor(0x1F, 0x4E, 0x79)

    def paragrafo(texto="", negrito=False, tamanho=None, cor=None, centro=False, depois=4):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(depois)
        if centro:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if texto:
            r = p.add_run(texto)
            r.bold = negrito
            if tamanho:
                r.font.size = Pt(tamanho)
            if cor:
                r.font.color.rgb = cor
        return p

    def titulo_secao(texto):
        p = paragrafo(texto.upper(), negrito=True, tamanho=12, cor=azul, depois=2)
        p.paragraph_format.space_before = Pt(8)

    def item(texto):
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(1)
        p.add_run(texto)

    paragrafo(cv["nome"], negrito=True, tamanho=20, cor=azul, centro=True, depois=0)
    paragrafo(cv.get("titulo", ""), tamanho=12, centro=True, depois=2)
    for linha in cv.get("contato") or []:
        paragrafo(linha, tamanho=10, centro=True, depois=0)

    titulo_secao("Resumo")
    paragrafo(resumo, depois=2)

    titulo_secao("Competências")
    for categoria, itens in competencias:
        p = paragrafo(depois=2)
        p.add_run(f"{categoria}: ").bold = True
        p.add_run(", ".join(itens))

    titulo_secao("Projetos")
    for proj in projetos:
        p = paragrafo(depois=1)
        p.add_run(proj.get("nome", "")).bold = True
        if proj.get("link"):
            p.add_run(f"  |  {proj['link']}").font.size = Pt(9.5)
        for linha in proj.get("descricao") or []:
            item(linha)

    titulo_secao("Experiência profissional")
    for exp in cv.get("experiencias") or []:
        p = paragrafo(depois=1)
        p.add_run(f"{exp.get('cargo', '')}, {exp.get('empresa', '')}").bold = True
        if exp.get("periodo"):
            p.add_run(f"  |  {exp['periodo']}").font.size = Pt(9.5)
        for linha in exp.get("descricao") or []:
            item(linha)

    titulo_secao("Formação e idiomas")
    paragrafo("  •  ".join(list(cv.get("formacao") or []) + list(cv.get("idiomas") or [])), depois=0)
    doc.save(caminho)


@ferramenta(
    "Adapta o currículo do usuário para uma vaga e salva um .docx: reescreve o resumo destacando o que "
    "a vaga pede, reordena competências e projetos, e diz as lacunas. Nunca inventa experiência. "
    "Use para 'adapta meu currículo pra vaga 2' ou quando ele mandar o link ou o texto de uma vaga.",
    parametros={"vaga": {"type": "string",
                         "description": "Número da vaga na última busca, link da vaga ou o texto da vaga"}},
    obrigatorios=["vaga"],
)
def adaptar_curriculo(vaga):
    cv = _curriculo()
    if not cv:
        return ("Ainda não tenho seu currículo. Crie o curriculo.json na pasta do Jarvis "
                "(copie o curriculo.exemplo.json e troque pelos seus dados).")
    try:
        titulo, empresa, descricao = _resolver_vaga(vaga)
    except ValueError as erro:
        return f"Não deu: {erro}"

    nota, tem, faltam = _compatibilidade(f"{titulo}\n{descricao}", cv)
    pedidas = set(tem) | set(faltam)

    try:
        resumo = _resumo_com_ia(cv, titulo, descricao, tem)
        aviso_ia = ""
    except Exception:
        resumo = cv.get("resumo", "")
        aviso_ia = " (A IA não respondeu, então mantive o resumo original.)"

    competencias = []
    for categoria, itens in (cv.get("competencias") or {}).items():
        itens = list(itens)
        competencias.append((categoria, _ordenar_por_relevancia(itens, pedidas, str)))
    competencias.sort(key=lambda c: len(_palavras(" ".join(c[1])) & pedidas), reverse=True)
    projetos = _ordenar_por_relevancia(
        list(cv.get("projetos") or []), pedidas,
        lambda p: " ".join([p.get("nome", "")] + list(p.get("descricao") or [])))[:3]  # cabe em 1 página

    caminho = _pasta_curriculos() / f"Curriculo - {_nome_arquivo(empresa)} - {datetime.now():%Y-%m-%d}.docx"
    _salvar_docx(cv, resumo, competencias, projetos, caminho)
    if os.name == "nt":
        try:
            os.startfile(caminho.parent)
        except OSError:
            pass

    partes = [f"Currículo adaptado salvo em {caminho}.{aviso_ia}"]
    if nota is not None:
        partes.append(f"Compatibilidade: {nota}%.")
    if tem:
        partes.append("Destaquei: " + ", ".join(tem) + ".")
    if faltam:
        verbo = "não está" if len(faltam) == 1 else "não estão"
        partes.append("A vaga também pede " + ", ".join(faltam) +
                      f", que {verbo} no seu currículo. Se você souber, acrescente no curriculo.json; "
                      "se não, vale estudar o básico antes da entrevista.")
    partes.append("Revise antes de enviar.")
    return " ".join(partes)
