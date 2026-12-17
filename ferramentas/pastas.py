"""
Pastas: abrir, organizar por tipo de arquivo e desfazer a organização.

Segurança:
- Organizar só MOVE arquivos para subpastas da mesma pasta. Nada é apagado.
- Nunca sobrescreve: se já existir um arquivo com o mesmo nome, vira "nome (2).ext".
- Ignora atalhos, arquivos ocultos, downloads em andamento e arquivos mexidos nos últimos 2 minutos.
- Toda organização fica registrada e pode ser desfeita ("Jarvis, desfaz a organização").
"""

import json
import os
import shutil
import time
import unicodedata
from pathlib import Path

from .registro import ferramenta

REGISTRO_DESFAZER = Path(__file__).resolve().parent.parent / "ultima_organizacao.json"

# GUIDs das "pastas conhecidas" do Windows (funciona mesmo se estiverem no OneDrive)
PASTAS_CONHECIDAS = {
    "downloads": ("{374DE290-123F-4565-9164-39C4925E467B}", "Downloads"),
    "area de trabalho": ("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", "Desktop"),
    "documentos": ("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", "Documents"),
    "imagens": ("{33E28130-4E1E-4676-835A-98395C3BC3BB}", "Pictures"),
    "videos": ("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}", "Videos"),
    "musicas": ("{4BD8D571-6D19-48D3-BE97-422220080E43}", "Music"),
}
SINONIMOS = {
    "desktop": "area de trabalho", "trabalho": "area de trabalho", "download": "downloads",
    "baixados": "downloads", "documento": "documentos", "fotos": "imagens", "imagem": "imagens",
    "video": "videos", "musica": "musicas",
}

CATEGORIAS = {
    "Imagens": "jpg jpeg png gif webp bmp svg heic ico tif tiff psd avif",
    "Vídeos": "mp4 mkv avi mov wmv webm flv m4v",
    "Áudio": "mp3 wav flac ogg m4a aac wma opus",
    "Documentos": "pdf doc docx xls xlsx ppt pptx txt odt ods odp rtf csv md epub",
    "Compactados": "zip rar 7z tar gz bz2 xz iso",
    "Instaladores": "exe msi msix appx appxbundle",
    "Código": "py js ts html css json java c cpp cs php sql sh bat ps1 ipynb",
}
POR_EXTENSAO = {ext: cat for cat, exts in CATEGORIAS.items() for ext in exts.split()}
IGNORAR_EXT = {".lnk", ".url", ".ini", ".crdownload", ".part", ".tmp", ".download", ".partial"}


def _normalizar(texto):
    texto = unicodedata.normalize("NFKD", (texto or "").lower())
    return " ".join("".join(c for c in texto if not unicodedata.combining(c)).split())


def caminho_conhecido(nome):
    """Resolve 'downloads', 'área de trabalho' etc. para o caminho real no Windows."""
    chave = _normalizar(nome)
    chave = SINONIMOS.get(chave, chave)
    if chave not in PASTAS_CONHECIDAS:
        return None
    guid, padrao = PASTAS_CONHECIDAS[chave]
    try:
        import ctypes
        from ctypes import wintypes
        from uuid import UUID

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", wintypes.BYTE * 8)]

        u = UUID(guid)
        g = GUID(u.time_low, u.time_mid, u.time_hi_version,
                 (wintypes.BYTE * 8).from_buffer_copy(u.bytes[8:]))
        ptr = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(ptr)) == 0:
            caminho = Path(ptr.value)
            ctypes.windll.ole32.CoTaskMemFree(ptr)
            return caminho
    except Exception:
        pass
    return Path.home() / padrao


def _nome_bonito(nome):
    chave = SINONIMOS.get(_normalizar(nome), _normalizar(nome))
    return {"area de trabalho": "Área de Trabalho", "videos": "Vídeos", "musicas": "Músicas"}.get(
        chave, chave.capitalize())


def _planejar(pasta):
    """Lista (arquivo, categoria) que seriam movidos, sem mexer em nada."""
    base = caminho_conhecido(pasta)
    if not base or not base.is_dir():
        raise ValueError(f"não conheço a pasta '{pasta}'")
    agora = time.time()
    plano = []
    for arq in base.iterdir():
        if not arq.is_file() or arq.name.startswith(".") or arq.suffix.lower() in IGNORAR_EXT:
            continue
        try:
            if agora - arq.stat().st_mtime < 120:  # pode estar baixando/salvando ainda
                continue
        except OSError:
            continue
        plano.append((arq, POR_EXTENSAO.get(arq.suffix.lower().lstrip("."), "Outros")))
    return base, plano


def _destino_livre(destino):
    if not destino.exists():
        return destino
    n = 2
    while True:
        candidato = destino.with_name(f"{destino.stem} ({n}){destino.suffix}")
        if not candidato.exists():
            return candidato
        n += 1


# ---------- abrir ----------

@ferramenta(
    "Abre uma pasta do usuário no Explorador de Arquivos: downloads, área de trabalho, "
    "documentos, imagens, vídeos ou músicas.",
    {"pasta": {"type": "string", "description": "Ex.: downloads, área de trabalho, documentos"}},
    ["pasta"],
)
def abrir_pasta(pasta):
    caminho = caminho_conhecido(pasta)
    if not caminho or not caminho.is_dir():
        return f"Não conheço a pasta '{pasta}'. Conheço: downloads, área de trabalho, documentos, imagens, vídeos e músicas."
    os.startfile(str(caminho))
    return f"Abrindo {_nome_bonito(pasta)}."


# ---------- organizar ----------

def _prever_organizacao(pasta="downloads"):
    base, plano = _planejar(pasta)
    if not plano:
        return False, f"A pasta {_nome_bonito(pasta)} já está organizada, não há arquivos soltos."
    contagem = {}
    for _, cat in plano:
        contagem[cat] = contagem.get(cat, 0) + 1
    partes = ", ".join(f"{n} em {cat}" for cat, n in sorted(contagem.items(), key=lambda x: -x[1]))
    return True, (f"Vou mover {len(plano)} arquivos da pasta {_nome_bonito(pasta)} para subpastas: {partes}. "
                  "Nada será apagado e dá pra desfazer depois.")


@ferramenta(
    "Organiza os arquivos soltos de uma pasta (downloads, área de trabalho, documentos...) "
    "em subpastas por tipo: Imagens, Vídeos, Áudio, Documentos, Compactados, Instaladores, Código e Outros. "
    "Pede confirmação antes de mover.",
    {"pasta": {"type": "string", "description": "Pasta a organizar. Padrão: downloads"}},
    perigosa=True,
    prever=_prever_organizacao,
)
def organizar_pasta(pasta="downloads"):
    base, plano = _planejar(pasta)
    movidos, falhas = [], 0
    for arq, cat in plano:
        try:
            pasta_cat = base / cat
            pasta_cat.mkdir(exist_ok=True)
            destino = _destino_livre(pasta_cat / arq.name)
            shutil.move(str(arq), str(destino))
            movidos.append({"de": str(arq), "para": str(destino)})
        except Exception:
            falhas += 1  # arquivo em uso, sem permissão etc.: deixa onde está
    REGISTRO_DESFAZER.write_text(
        json.dumps({"pasta": str(base), "quando": time.strftime("%d/%m %H:%M"), "movidos": movidos},
                   ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    texto = f"{len(movidos)} arquivos organizados em {_nome_bonito(pasta)}."
    if falhas:
        texto += f" {falhas} ficaram onde estavam porque estavam em uso."
    return texto


# ---------- desfazer ----------

def _ler_registro():
    if not REGISTRO_DESFAZER.exists():
        return None
    return json.loads(REGISTRO_DESFAZER.read_text(encoding="utf-8"))


def _prever_desfazer():
    reg = _ler_registro()
    if not reg or not reg["movidos"]:
        return False, "Não há nenhuma organização para desfazer."
    return True, (f"Vou devolver {len(reg['movidos'])} arquivos para onde estavam antes da "
                  f"organização de {reg['quando']}.")


@ferramenta(
    "Desfaz a última organização de pasta, devolvendo os arquivos para onde estavam.",
    perigosa=True,
    prever=_prever_desfazer,
)
def desfazer_organizacao():
    reg = _ler_registro()
    if not reg:
        return "Não há nenhuma organização para desfazer."
    voltaram, faltando = 0, 0
    for item in reversed(reg["movidos"]):
        atual, original = Path(item["para"]), Path(item["de"])
        if not atual.exists():
            faltando += 1
            continue
        shutil.move(str(atual), str(_destino_livre(original)))
        voltaram += 1
    # remove as subpastas de categoria que ficaram vazias
    for cat in list(CATEGORIAS) + ["Outros"]:
        sub = Path(reg["pasta"]) / cat
        try:
            if sub.is_dir() and not any(sub.iterdir()):
                sub.rmdir()
        except OSError:
            pass
    REGISTRO_DESFAZER.unlink(missing_ok=True)
    texto = f"{voltaram} arquivos voltaram para o lugar."
    if faltando:
        texto += f" {faltando} não estavam mais na subpasta e ficaram como estão."
    return texto
