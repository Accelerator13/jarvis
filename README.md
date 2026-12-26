<div align="center">

🇧🇷 Português · [🇺🇸 English](README.en.md)

# J.A.R.V.I.S.

**Assistente pessoal por voz para Windows, inspirado no Jarvis do Homem de Ferro, com IA rodando 100% local.**

Você diz *"Jarvis, que horas são?"* e ele entende, decide o que fazer, executa no PC e responde falando.

[![Testes](https://github.com/Accelerator13/jarvis/actions/workflows/testes.yml/badge.svg)](https://github.com/Accelerator13/jarvis/actions/workflows/testes.yml)
[![Baixar](https://img.shields.io/github/v/release/Accelerator13/jarvis?label=baixar&logo=windows&color=7b5cf0)](https://github.com/Accelerator13/jarvis/releases/latest)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/IA_local-Ollama-000000?logo=ollama&logoColor=white)
![Whisper](https://img.shields.io/badge/Voz-Whisper_na_GPU-76B900?logo=nvidia&logoColor=white)
![HTML/CSS/JS](https://img.shields.io/badge/HUD-HTML_·_CSS_·_JS-E34F26?logo=html5&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6?logo=windows&logoColor=white)

<img src="docs/demo.gif" alt="HUD do Jarvis: o reator reage à voz, o registro mostra o pedido, a ferramenta usada e a resposta" width="800">

🌐 **Site:** <a href="https://accelerator13.github.io/jarvis/">accelerator13.github.io/jarvis</a> · ▶️ <a href="https://accelerator13.github.io/jarvis/demo/">testar no navegador</a>

<sub>Gravado no modo demonstração (<code>Jarvis HUD Demo.bat</code>). <a href="docs/demo.mp4">Ver vídeo completo</a>.</sub>

</div>

---

## Veja em ação

▶️ **[Teste o HUD no navegador](https://accelerator13.github.io/jarvis/demo/)**, sem instalar nada (comandos simulados; o clima e o GitHub são de verdade).

| "Mostra o globo" | "Mostra o PC em 3D" |
|:---:|:---:|
| <img src="docs/hud-globo.gif" alt="Globo holográfico girando até Uberlândia, com clima e hora de Nova York, Londres e Tóquio" width="400"> | <img src="docs/hud-pc3d.gif" alt="PC desmontado em 3D; a placa de vídeo esquenta e as ventoinhas aceleram quando o jogo abre" width="400"> |
| **"Status dos projetos"** | **"Liga o holograma"** |
| <img src="docs/hud-projetos.gif" alt="Cartões com último commit, CI e linguagem de cada repositório do GitHub" width="400"> | <img src="docs/hud-holograma.gif" alt="O reator vira um holograma 3D com os medidores do PC em volta" width="400"> |

## Destaques

- 🧠 **IA 100% local e gratuita**: Qwen3 8B via Ollama, rodando numa RTX 3060. Sem chave de API, sem mensalidade, funciona offline. Jogando, pode pensar na nuvem grátis (Gemini/Groq) para liberar a placa de vídeo.
- 🎙 **Conversa por voz em português**: é só dizer "Jarvis, ..." (ou "Hey Jarvis"), reconhecimento com Whisper na GPU e resposta falada com voz neural e efeito de "voz de IA".
- 🛠 **124 ferramentas por tool calling**: o modelo decide sozinho qual chamar e encadeia várias num pedido só ("abre o Discord e põe o volume em 40").
- 👁 **Enxerga a tela**: "que erro é esse no VS Code?" tira um print e analisa com um modelo de visão local (Qwen3-VL). O print não sai do PC.
- 🌐 **Pesquisa na internet**: busca, lê as páginas e responde com informação atual.
- 🖥 **HUD estilo Homem de Ferro**: reator animado em Canvas que reage à voz, telemetria ao vivo de CPU, GPU e RAM, e registro da conversa.
- 🔒 **Segurança de verdade**: ações que mexem em arquivos ou no PC pedem confirmação, e a IA não consegue confirmar sozinha. Nenhuma ferramenta apaga arquivos.
- ✅ **Testado**: 564 testes automatizados rodam no GitHub Actions a cada push, e o instalador `.exe` é gerado e publicado pelo próprio GitHub Actions.

## O que ele faz

| Área | Exemplos de pedido |
|---|---|
| **Programas e janelas** | "abre o Discord", "fecha o Brave", "traz o VS Code pra frente", "mostra a área de trabalho" |
| **Música** | "toca Linkin Park", "toca a playlist lofi pra estudar", "pausa", "próxima", "volume 30" |
| **Visão** | "o que tem na minha tela?", "que erro é esse?", "lê isso pra mim" |
| **Internet** | "quem ganhou o jogo ontem?", "qual o preço da RTX 5070?" |
| **Bom dia** | ao ligar o PC de manhã, ele fala sozinho o clima, a agenda, os lembretes e as notícias do dia |
| **Memória e lembretes** | "anota que a reunião é sexta", "me avisa às 18h30 de ligar pro João" |
| **Google Agenda** | "o que eu tenho amanhã?", "como tá minha semana?", "marca dentista sexta às 14h" *(com confirmação)* |
| **Arquivos** *(com confirmação)* | "organiza meus downloads", "desfaz a organização" |
| **Projetos** | "abre o projeto coach lol" (no VS Code), "quais projetos você conhece?" |
| **Sistema** | "como tá o PC?", "tira um print", "bloqueia o PC", "desliga em 10 minutos" *(com confirmação)* |
| **League of Legends** | "quanto ouro eu tenho?", "como tá o elo deles?" e, junto com o meu [Coach LoL](https://github.com/Accelerator13), avisos falados de objetivos, ganks e abates |
| **Casa inteligente** | "apaga a luz do quarto", "deixa a sala azul", "pede pra Alexa ligar o ventilador" (Smart Life/Tuya direto pela rede, e a Alexa por voz) |
| **Vendas** | "quanto vendi este mês?", "quem eu preciso cobrar?", "tem SSD de 1 tera em estoque?", lendo o meu [Sistema de Orçamentos](https://github.com/Accelerator13/Orcamento) |
| **Carreira** | "procura vagas de front-end pra mim" (remotas ou na minha cidade, com % de compatibilidade) e "adapta meu currículo pra vaga 2" (gera um .docx sem inventar nada) |
| **Câmera** *(opcional)* | "bem-vindo de volta, senhor" quando você volta ao PC, e 14 gestos com a mão (✋ pausa, ✌ próxima, 👍 volume, 🤘 rock, 👌 hora...), que você personaliza por voz e vê num guia ilustrado |
| **Holograma 3D** | o reator vira um holograma em Three.js que muda de cor e pulsa com a voz ("Jarvis, modo holograma" ou tecla H) |
| **Modo foco** | "modo foco por 50 minutos": fecha distrações, ajusta a luz, barra abrir o Discord e avisa quando acabar |
| **Escrever por você** | "escreve uma resposta dizendo que chego às 8": cola o texto onde o cursor estava, sem enviar |
| **Só a sua voz** | aprende a sua voz e ignora a TV ou visitas dizendo "Jarvis" (reconhecimento de locutor local) |
| **Vigia do PC** | avisa sozinho se a placa de vídeo passar de 83 °C, a memória encher ou o disco ficar cheio |
| **E-mail** | "tenho e-mail novo?": lê os não lidos do Gmail (só leitura), e o bom dia diz quantos e de quem |
| **Rotinas** | "modo jogo", "modo cinema", "boa noite": várias ações com um comando, definidas num JSON |
| **Protocolos** | "protocolo noite", "protocolo saindo de casa": várias ações com **uma** confirmação que lista tudo antes |
| **F.R.I.D.A.Y.** | "troca para a Friday": outra voz, outro nome no HUD e no celular; "volta o Jarvis" desfaz |
| **Treinos** | "simula uma entrevista de React" (5 perguntas com nota e dicas) e "vamos treinar inglês" (conversa em inglês com correções) |
| **Finanças** | "quanto eu gastei esse mês?": lê o CSV da minha planilha financeira e compara com o mês anterior |
| **Resumo da semana** | domingo à noite ele conta sozinho: horas de jogo, foco, comandos, vendas, gastos e a agenda da semana que vem |
| **Ligar o PC pelo celular** | "como eu ligo o PC pelo celular?": mostra o MAC e o passo a passo do Wake-on-LAN |
| **"Estou em casa"** | animação de inicialização no HUD, boas-vindas com clima, lembretes e e-mails, e o protocolo de chegada (luzes e música) |
| **Voz pelo celular** | o botão de microfone do app grava no celular, o PC transcreve com o Whisper e executa, de qualquer lugar |
| **Montar PC** | "monta um PC gamer até 5 mil": escolhe peças em estoque no meu sistema de orçamentos, conferindo soquete e DDR4/DDR5 |
| **Aviso de cobrança** | de manhã, avisa sozinho os orçamentos parados, quanto somam e quem cobrar primeiro |
| **Diagnóstico completo** | "faz um diagnóstico": varredura animada no HUD de processador, placa, memória, disco, internet, IA e microfone |
| **Relatório Stark** | "Jarvis, relatório": cartões holográficos com clima, agenda, e-mails, trabalho, vagas e notícias de tecnologia |
| **Holograma na mão** | "controla o holograma com a mão": pinça gira, mão aberta dá zoom, punho centraliza |
| **Modo vigilância** | se alguém sentar no seu PC enquanto você está fora: bloqueia a tela, tira foto e avisa no celular |
| **Modo combate** | painel por cima do LoL com dragão, Barão, ouro, KDA e farm por minuto |
| **Interromper a fala** | "Hey Jarvis", mão aberta ou Ctrl+Alt+J cortam a fala na hora |
| **Scanner** | "escaneia isso": mostra um objeto para a webcam e ele diz o que é (e o preço, se for peça do catálogo) |
| **Reconhece o seu rosto** | "bem-vindo de volta" só para você, "visitante detectado" para os outros, tudo local |
| **House Party Protocol** | as luzes da casa mudam de cor no ritmo da música |
| **WhatsApp** | "manda pra minha mãe que eu chego às 8": mostra o texto e só envia depois do "sim" |
| **Sistemas de defesa** | antivírus, firewall, programas novos na inicialização e aparelhos na rede |
| **Humor do Jarvis** | sarcasmo britânico ajustável de 0 a 3, e música de entrada ao chegar em casa |
| **Modo apresentação** | "se apresenta": demonstração narrada de 1 minuto, pronta para gravar |
| **Timers holográficos** | "timer de 10 minutos pra pizza": anel com contagem regressiva no HUD |
| **Celular Android** | notificações, bateria, mandar arquivo e print do celular pelo ADB |
| **Modo oficina** | mostre uma peça na webcam: ele diz o que é, especificações e se serve no seu PC |
| **Chegada automática** | reconhece seu rosto no horário de voltar para casa e roda a recepção sozinho |
| **Modo inglês** | ouve e responde em inglês sem parar de fazer as tarefas |
| **Painel web (React + TypeScript)** | telemetria, timers, conversa e estatísticas ao vivo em `127.0.0.1:8765/painel` ([código](https://github.com/Accelerator13/jarvis-painel), [demonstração](https://accelerator13.github.io/jarvis-painel/)) |
| **IA na nuvem para jogar** | com um jogo aberto, pensa no Gemini (Groq de reserva, ambos grátis) e libera a placa de vídeo; sem jogo, volta para o PC |
| **Globo holográfico** | "mostra o globo": a Terra em pontos de luz, girando até a sua cidade, com clima e hora das cidades do mundo |
| **PC em 3D** | "mostra o PC em 3D": o PC desmontado em vista explodida, com uso e temperatura ao vivo em cada peça |
| **Status dos projetos** | "status dos projetos": cartões com último commit, CI passando ou falhando e versão de cada repositório |
| **LoL por voz** | "aceita a partida", "escolhe a Ahri", "bane o Yasuo" e "aceita as partidas sozinho", pela API local do cliente |
| **Protocolo sexta-feira** | "sextou": encerra o foco, luzes de jogo, Discord e LoL abertos e partidas aceitas sozinho |
| **Olho nos erros** | enquanto você programa, avisa quando aparece um erro no VS Code ou no terminal e oferece explicar |
| **Jarvis proativo** | puxa assunto sozinho: horas de jogo, madrugada, CI que quebrou no GitHub e compromisso daqui a 10 minutos |

Também tem ícone na bandeja, **início com o Windows**, a tecla **Ctrl+Alt+J** pra falar sem dizer o nome, **atualização automática** pelo GitHub e **app no celular**: em casa pelo Wi-Fi ou de qualquer lugar pelo Tailscale, instalável na tela inicial e com **notificações** de lembretes e alertas do PC.

## Como funciona

```mermaid
flowchart LR
    A["🎙 Microfone"] --> B["openWakeWord<br/>'Hey Jarvis'"]
    B --> C["Whisper large-v3-turbo<br/>(GPU)"]
    C --> D["Cérebro<br/>Qwen3 8B via Ollama"]
    D -- "tool calling" --> E["124 ferramentas<br/>(Python)"]
    E -- "resultado" --> D
    D --> F["Edge TTS<br/>+ efeito de voz"]
    F --> G["🔊 Resposta falada"]
    D -. "eventos (SSE)" .-> H["HUD<br/>HTML · CSS · JS"]
```

1. O **openWakeWord** fica ouvindo só a palavra de ativação, com custo quase zero de CPU.
2. Depois do bipe, o Jarvis grava até você parar de falar e o **Whisper** transcreve na placa de vídeo.
3. O **Qwen3** recebe o texto e as 124 ferramentas, descritas em JSON Schema. Ele decide quais chamar, recebe os resultados e monta a resposta.
4. A resposta vira voz com o **Edge TTS**, e o HUD recebe tudo em tempo real por **Server-Sent Events**.

### O que o uso de verdade ensinou

Um modelo local pequeno erra de jeitos que nenhum teste de unidade pegaria. Alguns que apareceram no dia a dia, e como resolvi:

- Às vezes ele respondia "não consigo abrir" **sem nem tentar**. → Pedidos simples de "abre o X" agora vão **direto para a ferramenta**, sem passar pela IA, quando o programa existe no PC.
- Confundiu "desligar o computador" com "desligar a luz" (casa inteligente). → Desligar o PC agora é reconhecido direto e sempre cai na confirmação.
- Às vezes **escrevia a chamada da ferramenta como texto** em vez de chamar. → O cérebro reconhece esse formato e executa mesmo assim.

### Confirmação de ações perigosas

Ferramentas que movem arquivos ou desligam o PC são marcadas como `perigosa=True` e têm uma função `prever()` que **só simula** a ação. Quando a IA chama uma delas, nada é executado: o Jarvis mostra a simulação (*"Vou mover 23 arquivos... Confirma?"*) e só executa se o **próximo pedido do usuário** for um "sim". Qualquer outra coisa cancela.

<div align="center">
<img src="docs/pensando.png" alt="HUD no estado 'pensando', com o reator em âmbar" width="720">
</div>

## Desafios técnicos (estudo de caso)

Os problemas que mais deram trabalho, e o que eu aprendi resolvendo cada um:

- **Entender "Jarvis" em português.** O openWakeWord só tem o modelo "Hey Jarvis" em inglês, e falando
  "Jarvis, abre o Discord" ele quase não disparava. Resolvi com uma segunda camada: um Whisper rápido
  (sem busca em feixe) transcreve trechos curtos de fala e uma expressão regular aceita as variações que
  ele ouve ("jarves", "djarvis", "jarbas"...). Para a Friday eu tirei "sexta-feira" da lista quando
  percebi que quebrava a detecção do nome no fim da frase.
- **Uma IA que não pode se confirmar sozinha.** Ações perigosas têm uma função `prever()` que só simula.
  O "sim" precisa ser o **próximo pedido do usuário**, nunca uma resposta da IA, e há testes que provam
  que nem a IA chamando a ferramenta de novo, nem um protocolo, conseguem pular essa etapa.
- **Modelo pequeno, erros grandes.** O Qwen3 8B às vezes respondia "não consigo" sem tentar, ou escrevia
  a chamada da ferramenta como texto. Pedidos comuns ("abre o X", "desliga o PC", "protocolo noite",
  "estou em casa") ganharam **atalhos que não dependem da IA**, e o cérebro reconhece chamadas escritas
  como texto e executa mesmo assim.
- **Celular seguro sem servidor na nuvem.** O HUD é um `http.server` com Server-Sent Events. Para usar fora
  de casa, o Tailscale entrega HTTPS, e o servidor exige uma chave em cookie até para pedidos que chegam
  pelo `127.0.0.1` do proxy (o teste `test_pedido_pelo_tailscale_serve_precisa_da_chave` existe porque
  esse foi um furo real que encontrei).
- **Entregar para quem não programa.** Um instalador Inno Setup, gerado pelo GitHub Actions, configura
  Python, bibliotecas, Ollama e modelos; o Jarvis se atualiza sozinho pelos Releases sem apagar os arquivos
  pessoais. Os testes rodam sem GPU, microfone ou internet, com tudo de fora simulado.

## Tecnologias

| Parte | Tecnologia |
|---|---|
| Cérebro | [Ollama](https://ollama.com) + Qwen3 8B (tool calling) |
| Visão | Qwen3-VL 4B (local) |
| Palavra de ativação | openWakeWord (`hey_jarvis`, ONNX) |
| Voz → texto | faster-whisper `large-v3-turbo` com CUDA |
| Texto → voz | Edge TTS (`pt-BR-AntonioNeural`) + efeito com NumPy/SciPy |
| HUD | HTML, CSS (conic-gradient, clip-path) e JavaScript (Canvas 2D, EventSource) em janela pywebview |
| Servidor do HUD | `http.server` da biblioteca padrão + Server-Sent Events |
| Câmera | OpenCV (rostos) + MediaPipe (gestos), tudo local |
| Holograma | Three.js (WebGL), incluído no projeto |
| Voz do dono | sherpa-onnx + CAM++ (vetor de locutor), local |
| App no celular | PWA (manifest + service worker) + Web Push (VAPID), pelo HTTPS do Tailscale |
| Entrega | pytest + GitHub Actions, instalador Inno Setup gerado pelo GitHub Actions, atualização automática pelos Releases |
| Integrações | psutil, nvidia-smi, pycaw, pyautogui, ytmusicapi, DuckDuckGo (ddgs), trafilatura, API local do LoL, tinytuya (Tuya/Smart Life) |

## Instalação rápida

### Com o instalador (mais fácil)

Baixe o **`Jarvis-Setup.exe`** na aba **[Releases](https://github.com/Accelerator13/jarvis/releases/latest)** e abra.
Ele instala o Jarvis, cria os atalhos com o ícone do reator e, no final, configura sozinho o Python, as bibliotecas,
o [Ollama](https://ollama.com) e os modelos de IA. Não precisa de administrador.

Requisitos: Windows 10/11 64 bits, uns 15 GB livres, 16 GB de RAM e placa NVIDIA (recomendados).

### Pelo código

Requisitos: Windows 10/11, Python 3.11+, placa NVIDIA (recomendado) e [Ollama](https://ollama.com).

```bash
ollama pull qwen3:8b
git clone https://github.com/Accelerator13/jarvis.git
cd jarvis
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Depois é só dar duplo clique em **`Jarvis HUD.bat`**. Na primeira vez ele baixa o modelo de visão e o do Whisper.
Pra ver só o visual, sem microfone e sem IA, use **`Jarvis HUD Demo.bat`**.

Configurações (voz, sensibilidade, cidade, atalho) ficam no `.env`. Veja o `.env.example`.

📖 **[Guia completo](docs/GUIA.md)**: todas as ferramentas, configurações, estrutura do código e como criar uma ferramenta nova.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Os testes rodam sem placa de vídeo, microfone, Ollama ou internet: a IA e tudo o que fala com o mundo de fora é
simulado. Eles conferem, por exemplo, que **desligar o PC só acontece depois do "sim"**, que a IA não consegue
confirmar sozinha, que o currículo adaptado **não inventa experiência** e que **nenhuma ferramenta apaga arquivos**.

## Estrutura

```
jarvis/
├── jarvis_hud.py     # HUD + modo voz (ponto de entrada principal)
├── jarvis_voz.py     # modo voz no terminal
├── main.py           # modo texto
├── cerebro.py        # loop de tool calling + confirmação de ações
├── voz/              # microfone, palavra de ativação, Whisper e TTS
├── hud/              # servidor SSE, telemetria, bandeja e a interface web
├── ferramentas/      # as 124 ferramentas, uma área por arquivo
├── tests/            # testes automatizados (pytest)
└── instalador/       # instalador .exe (Inno Setup) e configuração automática
```

Criar uma ferramenta nova é só decorar uma função:

```python
@ferramenta("Descrição que o modelo lê pra decidir quando usar.",
            {"cidade": {"type": "string"}}, ["cidade"])
def minha_ferramenta(cidade):
    return f"resultado para {cidade}"
```

## Autor

**Alexandre Pereira de Paula**, desenvolvedor front-end em formação, de Uberlândia (MG).

[GitHub](https://github.com/Accelerator13) · [LinkedIn](https://www.linkedin.com/in/alexandre-pereira1318xd)

<sub>Projeto pessoal de estudo, sem relação com a Marvel ou a Disney. "J.A.R.V.I.S." é usado só como referência ao personagem.</sub>
