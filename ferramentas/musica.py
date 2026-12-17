"""
Música no YouTube Music (funciona com o seu YouTube Premium, sem propaganda).

"toca Linkin Park"  /  "coloca Numb"  /  "toca a playlist lofi pra estudar"  /  "toca o álbum Meteora"

Acha a música com o ytmusicapi (sem login) e abre no navegador já tocando.
Pausar, pular e voltar continuam com controlar_midia (as teclas de mídia funcionam no YouTube Music).
"""

import webbrowser

from .registro import ferramenta

_cliente = None


def _ytm():
    global _cliente
    if _cliente is None:
        from ytmusicapi import YTMusic

        _cliente = YTMusic(language="pt", location="BR")
    return _cliente


def _artistas(item):
    return ", ".join(a["name"] for a in item.get("artists") or [] if a.get("name"))


def _abrir(url):
    webbrowser.open(url)


@ferramenta(
    "Toca música no YouTube Music. Use tipo='musica' pra uma música ou artista (toca e continua "
    "com músicas parecidas), 'playlist' pra uma playlist e 'album' pra um álbum.",
    {
        "busca": {"type": "string", "description": "O que tocar, ex.: 'Linkin Park', 'Numb', 'lofi para estudar'"},
        "tipo": {"type": "string", "enum": ["musica", "playlist", "album"], "description": "Padrão: musica"},
    },
    ["busca"],
)
def tocar_musica(busca, tipo="musica"):
    try:
        if tipo == "playlist":
            resultados = _ytm().search(busca, filter="community_playlists", limit=5) or \
                         _ytm().search(busca, filter="featured_playlists", limit=5)
            if not resultados:
                return f"Não achei nenhuma playlist de '{busca}'."
            p = resultados[0]
            lista = p.get("playlistId") or (p.get("browseId") or "")[2:]
            _abrir(f"https://music.youtube.com/watch?list={lista}")
            return f"Tocando a playlist {p.get('title', busca)}."

        if tipo == "album":
            resultados = _ytm().search(busca, filter="albums", limit=5)
            if not resultados:
                return f"Não achei nenhum álbum '{busca}'."
            a = resultados[0]
            lista = _ytm().get_album(a["browseId"]).get("audioPlaylistId")
            _abrir(f"https://music.youtube.com/watch?list={lista}")
            return f"Tocando o álbum {a.get('title', busca)}, de {_artistas(a) or 'artista desconhecido'}."

        resultados = _ytm().search(busca, filter="songs", limit=5)
        if not resultados:
            return f"Não achei nenhuma música '{busca}'."
        m = resultados[0]
        video = m["videoId"]
        # list=RDAMVM... = "rádio" da música: depois dela continua tocando parecidas
        _abrir(f"https://music.youtube.com/watch?v={video}&list=RDAMVM{video}")
        return f"Tocando {m.get('title', busca)}, de {_artistas(m) or 'artista desconhecido'}."
    except Exception as erro:
        return f"Não consegui buscar no YouTube Music: {erro}"
