"""
Importar os módulos abaixo registra as ferramentas deles no registro.
Para adicionar um módulo novo, crie o arquivo e importe aqui.
"""

from . import programas, midia, web, info, lembretes  # noqa: F401
from . import pastas, projetos, sistema, rotinas  # noqa: F401  (Fase 4)
from . import visao, internet, memoria  # noqa: F401  (Fase 5)
from . import musica, lol, coach  # noqa: F401  (Bloco 2 + Coach LoL)
from . import agenda, briefing  # noqa: F401  (Google Agenda + Bom dia)
from . import orcamentos, casa  # noqa: F401  (Sistema de orçamentos + casa inteligente)
from . import carreira  # noqa: F401  (vagas + currículo adaptado)
from . import vigia_pc, atualizacao  # noqa: F401  (avisos do PC + atualização automática)
from . import camera  # noqa: F401  (presença e gestos pela webcam)
from . import gmail  # noqa: F401  (e-mails não lidos, só leitura)
from .registro import schemas, executar, e_perigosa, prever  # noqa: F401
