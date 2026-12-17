"""
Importar os módulos abaixo registra as ferramentas deles no registro.
Para adicionar um módulo novo, crie o arquivo e importe aqui.
"""

from . import programas, midia, web, info, lembretes  # noqa: F401
from . import pastas, projetos, sistema, rotinas  # noqa: F401  (Fase 4)
from . import visao, internet, memoria  # noqa: F401  (Fase 5)
from . import musica, lol, coach  # noqa: F401  (Bloco 2 + Coach LoL)
from . import agenda  # noqa: F401  (Google Agenda)
from .registro import schemas, executar, e_perigosa, prever  # noqa: F401
