"""
Ligar o PC pelo celular (Wake-on-LAN).

Com o PC DESLIGADO o Jarvis não está rodando, então quem liga o PC é um app de
Wake-on-LAN no celular (ou o próprio roteador), mandando o "pacote mágico" para a placa
de rede. Esta ferramenta mostra os dados que você precisa e o passo a passo fica no
docs/GUIA.md (seção "Ligar o PC pelo celular").
"""

import ipaddress
import socket

from .registro import ferramenta


def placa_principal():
    """(nome, ip, mac) da placa de rede em uso na rede de casa, ou None."""
    import psutil

    ativas = psutil.net_if_stats()
    for nome, enderecos in psutil.net_if_addrs().items():
        if not ativas.get(nome) or not ativas[nome].isup:
            continue
        ip = next((e.address for e in enderecos if e.family == socket.AF_INET), None)
        mac = next((e.address for e in enderecos if e.family == getattr(psutil, "AF_LINK", -1)), None)
        if not ip or not mac or mac in ("00:00:00:00:00:00", "00-00-00-00-00-00"):
            continue
        try:
            endereco = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if endereco.is_private and not endereco.is_loopback and not ip.startswith("100."):
            return nome, ip, mac.replace("-", ":").upper()
    return None


@ferramenta(
    "Mostra como ligar o PC pelo celular quando ele estiver desligado (Wake-on-LAN): o endereço MAC e o "
    "IP da placa de rede, e os passos. Use para 'como ligo o PC pelo celular?', 'qual o MAC do PC?'.",
)
def ligar_pc_pelo_celular():
    placa = placa_principal()
    if not placa:
        return "Não achei a placa de rede ligada na rede de casa. O PC está no cabo ou no Wi-Fi?"
    nome, ip, mac = placa
    cabo = "wi" not in nome.lower()
    aviso = "" if cabo else (" Atenção: você está no Wi-Fi; o Wake-on-LAN quase sempre só funciona com o PC "
                             "no cabo de rede.")
    return (f"Placa '{nome}': MAC {mac}, IP {ip}.{aviso} Passos: 1) ative 'Wake on LAN' na BIOS e nas "
            "propriedades da placa de rede no Windows; 2) no celular, instale um app de Wake-on-LAN e cadastre "
            f"esse MAC; 3) com o celular no Wi-Fi de casa, toque para ligar. O passo a passo completo está no "
            "guia, seção 'Ligar o PC pelo celular'.")
