"""Controle de música e volume."""

import pyautogui

from .registro import ferramenta

TECLAS = {
    "tocar_pausar": "playpause",
    "proxima": "nexttrack",
    "anterior": "prevtrack",
}


@ferramenta(
    "Controla a mídia que está tocando (Spotify, YouTube etc.).",
    {
        "acao": {
            "type": "string",
            "enum": list(TECLAS),
            "description": "tocar_pausar, proxima ou anterior",
        }
    },
    ["acao"],
)
def controlar_midia(acao):
    pyautogui.press(TECLAS[acao])
    return f"Mídia: {acao.replace('_', '/')}."


def _volume():
    from ctypes import POINTER, cast

    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    alto_falantes = AudioUtilities.GetSpeakers()
    if hasattr(alto_falantes, "EndpointVolume"):  # versões novas do pycaw
        return alto_falantes.EndpointVolume
    interface = alto_falantes.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))


@ferramenta(
    "Define o volume geral do PC em porcentagem (0 a 100), ou silencia/tira do mudo.",
    {
        "nivel": {"type": "integer", "description": "Volume de 0 a 100"},
        "mudo": {"type": "boolean", "description": "true para silenciar, false para tirar do mudo"},
    },
)
def ajustar_volume(nivel=None, mudo=None):
    vol = _volume()
    partes = []
    if nivel is not None:
        nivel = max(0, min(100, int(nivel)))
        vol.SetMasterVolumeLevelScalar(nivel / 100, None)
        partes.append(f"volume em {nivel}%")
    if isinstance(mudo, str):  # modelos locais às vezes mandam "true" como texto
        mudo = mudo.lower() in ("true", "sim", "1")
    if mudo is not None:
        vol.SetMute(1 if mudo else 0, None)
        partes.append("mudo ativado" if mudo else "mudo desativado")
    if not partes:
        atual = round(vol.GetMasterVolumeLevelScalar() * 100)
        return f"O volume está em {atual}%."
    return ", ".join(partes).capitalize() + "."
