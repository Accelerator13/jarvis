# Guia completo do J.A.R.V.I.S.

> Voltar para o [README](../README.md)

Assistente pessoal para Windows inspirado no Jarvis do Homem de Ferro. Você fala
"Hey Jarvis", faz um pedido em linguagem natural e ele decide qual ferramenta usar,
executa e responde falando. A IA roda 100% no seu PC via Ollama: grátis e sem chave de API.

- **Fase 1 · modo texto:** `python main.py` (ou duplo clique em `Jarvis Texto.bat`)
- **Fase 2 · modo voz:** `python jarvis_voz.py` (ou duplo clique em `Jarvis Voz.bat`)
- **Fase 3 · HUD:** `python jarvis_hud.py` (ou duplo clique em `Jarvis HUD.bat`)
- **Demonstração do HUD**, sem microfone e sem IA: `python jarvis_hud.py --demo` (`Jarvis HUD Demo.bat`)

## Como instalar

### Pelo instalador

Baixe o `Jarvis-Setup-X.Y.Z.exe` em [Releases](https://github.com/Accelerator13/jarvis/releases/latest).
Ele instala em `%LOCALAPPDATA%\Programs\Jarvis`, sem pedir administrador, e roda o
`configurar.ps1`, que:

1. instala o Python 3.12 pelo winget, se faltar;
2. cria o `.venv` e instala as bibliotecas (sem placa NVIDIA, pula as bibliotecas CUDA e o Whisper roda no processador);
3. instala o Ollama pelo winget, se faltar, e baixa o `qwen3:8b` e o `qwen3-vl:4b`;
4. pergunta seu nome e sua cidade (sugere a cidade pela internet; Enter aceita) e cria o `.env`.
   Para trocar depois, é só dizer **"Jarvis, minha cidade é Uberlândia"** (ou "eu moro em ...").

Deu algum erro no meio? Menu Iniciar → **J.A.R.V.I.S. (reparar instalação)** roda tudo de novo,
pulando o que já está pronto. Ao desinstalar, ele apaga o `.venv`, mas mantém seus dados
(memória, lembretes, `.env`). Os modelos continuam no Ollama.

**Permissão total (administrador):** marque *"Permissão total"* no instalador, ou use depois o atalho
**J.A.R.V.I.S. (permissão total - ligar ou desligar)** no Menu Iniciar. O Windows pergunta **uma vez**
e o Jarvis passa a abrir sempre como administrador, sem a tela do UAC: ele cria duas tarefas no
Agendador de Tarefas ("Jarvis" e "Jarvis (bandeja)") e o atalho abre por elas. Assim ele consegue
fechar e controlar programas que rodam como administrador. As ações perigosas continuam pedindo "sim".
Para voltar ao normal, rode o mesmo atalho e escolha **R** (remover). Desinstalar também remove.

**Gerar uma versão nova do instalador:** no GitHub, aba **Actions → Instalador → Run workflow**,
digite a versão (ex.: `1.1.0`). O GitHub Actions monta o `.exe` com o Inno Setup
(`instalador/jarvis.iss`) e publica na aba Releases.

### Pelo código

1. Instale o Python 3.11+ (marque "Add Python to PATH").
2. Instale o Ollama em https://ollama.com e baixe o modelo (uns 5 GB, só uma vez):
   ```
   ollama pull qwen3:8b
   ```
3. Na pasta do projeto:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. Ajuste o `.env` se quiser (modelo, cidade, seu nome, voz, microfone).

Na primeira vez no modo voz ele baixa sozinho o modelo "Hey Jarvis" (alguns MB) e o
Whisper `large-v3-turbo` (uns 1,6 GB). Depois disso, abre rápido.

## Modo voz (Fase 2)

```
[microfone] → "Hey Jarvis" (openWakeWord) → bipe → grava até você parar de falar
           → Whisper na GPU transforma em texto → Qwen3 decide e executa as ferramentas
           → Edge TTS responde falando → 5 s pra continuar a conversa sem chamar de novo
```

- Diga **"Hey Jarvis"**, espere o bipe e fale o pedido.
- Depois da resposta, você tem alguns segundos pra continuar falando sem repetir "Hey Jarvis".
- Pra desligar: diga "pode desligar" ou "tchau, Jarvis".
- Os lembretes também são falados quando disparam.

| Peça | Tecnologia | Onde roda |
|---|---|---|
| Palavra de ativação | openWakeWord (`hey_jarvis`) | processador, leve |
| Voz → texto | faster-whisper `large-v3-turbo` | placa de vídeo (cai pro processador se falhar) |
| Cérebro | Qwen3 8B via Ollama | placa de vídeo |
| Texto → voz | Edge TTS `pt-BR-AntonioNeural` | internet (sem internet usa a voz do Windows) |

### Ajustes no `.env`

| Variável | Pra que serve |
|---|---|
| `JARVIS_VOZ` | Voz da resposta. Veja todas com `python jarvis_voz.py --vozes` |
| `JARVIS_TOM` | Tom da voz. `-6Hz` = mais grave; `-12Hz` = bem grave |
| `JARVIS_VELOCIDADE` | Ritmo da fala. `-4%` = calmo, estilo Jarvis |
| `JARVIS_DESLIGAR_SEGUNDOS` | Quantos segundos ele espera depois do "sim" para desligar ou reiniciar quando você não diz um tempo (padrão `10`; `0` = na hora) |
| `JARVIS_EFEITO` | Efeito de "voz de IA" (eco curto e tom metálico). `0` desliga, `1` = forte |
| `JARVIS_WHISPER` | Modelo do Whisper. Mais leve: `small` |
| `JARVIS_CONTEXTO` | Memória da IA por pedido, em tokens (padrão `8192`, uns 1,2 GB de VRAM). Menos = mais leve |
| `JARVIS_MANTER_IA` | Quanto tempo a IA fica na placa de vídeo depois do último pedido (padrão `15m`). `2m` libera a VRAM mais cedo para jogos (o pedido seguinte demora uns segundos a mais) |
| `JARVIS_LIMIAR` | Sensibilidade do "Hey Jarvis" (padrão 0.35). Mais baixo = ativa mais fácil |
| `JARVIS_VOZ_MINIMA` | Volume mínimo pra contar como fala (padrão 180). Mais baixo = percebe voz mais baixa |
| `JARVIS_SILENCIO` | Segundos de silêncio pra ele achar que você terminou (padrão 1.2) |
| `JARVIS_MICROFONE` | Nome do microfone. Mais fácil: diga **"quais microfones eu tenho?"** e **"usa o microfone 2"**, ou clique no **botão de microfone no topo do HUD** e escolha na lista (troca na hora e fica salvo) |
| `JARVIS_CONTINUACAO` | Segundos pra continuar a conversa depois da resposta |

Pra ouvir como a voz está (sem efeito e com efeito), dê duplo clique em `Testar Voz.bat`
ou rode `python jarvis_voz.py --testar-voz pt-BR-AntonioNeural`.

### Se algo não funcionar

- **Não ativa com "Hey Jarvis":** fale em inglês, "rêi djárvis", e baixe o `JARVIS_LIMIAR` pra 0.3.
- **Ativa sozinho:** suba o `JARVIS_LIMIAR` pra 0.7.
- **Ouve o microfone errado:** rode `python jarvis_voz.py --microfones` e coloque o número no `.env`.
- **Aparece "Usando o processador":** o Whisper não achou as bibliotecas da NVIDIA. Rode de novo
  `pip install -r requirements.txt`. Ele funciona mesmo assim, só um pouco mais devagar.

## HUD (Fase 3)

Interface estilo Homem de Ferro, aberta numa janela própria (pywebview), com o modo voz rodando por trás.

- **Reator central** em Canvas: pulsa com a sua voz enquanto ouve, com a fala do Jarvis enquanto
  responde, e fica âmbar e acelerado enquanto pensa.
- **Telemetria ao vivo**: CPU, GPU, temperatura, VRAM, RAM e um gráfico dos últimos 90 segundos.
- **Registro da conversa**: o que você disse, as ferramentas usadas e as respostas.
- **Caixa de comando**: dá pra digitar em vez de falar (atalho: tecla `/`). `F11` = tela cheia.

Como funciona por dentro:

```
Python (jarvis_voz.py) --eventos--> hud/servidor.py --Server-Sent Events--> hud/web/app.js
                       <--comandos digitados (POST /comando)-------------------
```

O servidor só aceita conexões do próprio PC (127.0.0.1). Sem pywebview, o HUD abre no navegador
em modo aplicativo (`python jarvis_hud.py --navegador`).

## Fase 4: mais poderes, com confirmação

| Pedido de exemplo | Ferramenta | Confirma? |
|---|---|---|
| "organiza meus downloads" / "organiza a área de trabalho" | `organizar_pasta` | ✅ |
| "desfaz a organização" | `desfazer_organizacao` | ✅ |
| "desliga o PC" (em 10 segundos) / "desliga o PC em 10 minutos" / "reinicia o PC" | `desligar_pc` | ✅ |
| "cancela o desligamento" | `cancelar_desligamento` | |
| "abre o projeto coach lol" | `abrir_projeto` (VS Code) | |
| "quais projetos você conhece?" | `listar_projetos` | |
| "abre a pasta downloads" | `abrir_pasta` | |
| "tira um print" | `tirar_print` (salva em Imagens\Jarvis) | |
| "resume o que eu copiei" / "traduz o que tá copiado" | `ler_area_transferencia` | |
| "copia isso pra mim" | `copiar_texto` | |
| "traz o Discord pra frente" / "minimiza o Brave" | `controlar_janela` | |
| "mostra a área de trabalho" | `mostrar_area_de_trabalho` | |
| "bloqueia o PC" | `bloquear_pc` | |
| "modo jogo" / "modo estudo" | `executar_rotina` | |

### Como funciona a confirmação

Ferramentas marcadas com `perigosa=True` têm uma função `prever()` que **só simula** a ação.
Quando a IA chama uma delas, o cérebro não executa: mostra a simulação
("Vou mover 23 arquivos... Confirma?") e guarda a ação como pendente. Ela só roda se o
**seu próximo pedido** for um "sim". "Não" cancela, e qualquer outro pedido descarta a ação.
A IA não tem como confirmar sozinha. Tudo fica registrado no `jarvis.log`.

- Organizar só **move** arquivos para subpastas: nada é apagado, nada é sobrescrito, e dá pra desfazer.
- Atalhos, arquivos ocultos, downloads em andamento e arquivos mexidos nos últimos 2 minutos são ignorados.
- Nenhuma ferramenta apaga arquivos.

### Rotinas

Edite o `rotinas.json` pra criar as suas. Cada passo é uma ferramenta do Jarvis:

```json
"modo jogo": [
  {"ferramenta": "abrir_programa", "argumentos": {"nome": "discord"}, "esperar": 2},
  {"ferramenta": "ajustar_volume", "argumentos": {"nivel": 40}}
]
```

Por segurança, rotinas não podem usar ferramentas que pedem confirmação.

### Projetos

O Jarvis procura projetos na Área de Trabalho, em Documentos e em pastas comuns (`~/Projetos`,
`~/source/repos`...). Pra adicionar outras: `JARVIS_PROJETOS=C:\caminho1;D:\caminho2` no `.env`.

## Visão, internet e memória

| Pedido de exemplo | Ferramenta |
|---|---|
| "o que tem na minha tela?" / "que erro é esse?" / "lê isso pra mim" | `ver_tela` (Qwen3-VL local) |
| "quem ganhou o jogo do Flamengo?" / "qual o preço da RTX 5070?" | `pesquisar_na_internet` |
| "anota que a reunião é sexta às 14h" | `anotar` |
| "o que você tem anotado?" / "apaga a anotação 2" (confirma) | `ver_anotacoes`, `apagar_anotacao` |
| "me avisa às 18h30 de ligar pro João" / "me lembra amanhã às 9h" | `criar_lembrete` |
| "quais lembretes eu tenho?" / "cancela o lembrete 1" | `listar_lembretes`, `cancelar_lembrete` |

- **Visão**: o print vai direto da memória pro modelo `qwen3-vl:4b`, que roda no seu PC. Nada é salvo
  nem enviado pra internet. Os atalhos `.bat` baixam o modelo na primeira vez (3,3 GB).
- **Internet**: busca no DuckDuckGo (sem chave de API) e lê o texto das 3 primeiras páginas.
- **Memória**: fica em `memoria.json` e vai junto em toda conversa, então ele lembra mesmo depois de reiniciar.
- **Lembretes**: ficam em `lembretes.json`. Se algum vencer com o Jarvis fechado, ele avisa ao abrir.
- O Jarvis também sabe a data e a hora atuais em toda conversa.

## Dia a dia: bandeja, atalho, música e LoL

| Recurso | Como usar |
|---|---|
| **Ícone perto do relógio** | Clique pra mostrar/esconder o HUD. O X da janela só esconde: o Jarvis continua ouvindo. |
| **Iniciar com o Windows** | Botão direito no ícone → "Iniciar com o Windows". Ele abre escondido na bandeja ao ligar o PC. |
| **Tecla de atalho** | `Ctrl+Alt+J` faz ele ouvir na hora, sem "Hey Jarvis" (bom jogando ou com barulho). Também tem o botão de microfone no HUD. |
| **YouTube Music** | "toca Linkin Park", "coloca Numb", "toca a playlist lofi pra estudar", "toca o álbum Meteora". |
| **Modo LoL** | Na partida: "quanto ouro eu tenho?", "como tá a partida?", "quais itens o Yasuo tem?". Ele avisa sozinho 30 s antes do dragão e do Barão. |

- Troque o atalho com `JARVIS_ATALHO=ctrl+shift+space` no `.env`.
- Desligue os avisos do LoL com `JARVIS_ALERTAS_LOL=0`.
- O modo LoL usa a **Live Client Data API**, a API local oficial do próprio jogo (`https://127.0.0.1:2999`),
  só de leitura. Os tempos de dragão e Barão são estimativas pelas regras clássicas (ajustáveis em `ferramentas/lol.py`).
- Música abre no navegador padrão já tocando, com "rádio" de músicas parecidas depois.
  Pausar e pular continuam por voz ("pausa", "próxima").

## Chamar em português e "Bom dia, Jarvis"

- **"Jarvis, que horas são?"**: dá pra chamar pelo nome em português e já fazer o pedido na mesma
  frase. Também vale "Ei Jarvis", "Ô Jarvis" ou o nome no fim ("abre o Discord, Jarvis").
  Funciona assim: cada fala curta é transcrita rapidinho pelo Whisper (que já está na GPU) e o Jarvis
  confere se você chamou ele no começo ou no fim da frase. "Hey Jarvis" continua funcionando.
  Pra desligar: `JARVIS_ATIVACAO_PT=0` no `.env`.
- **Bom dia:** na primeira vez que o Jarvis abre no dia, entre 5h e 12h, ele fala o resumo do dia
  (clima, compromissos, lembretes e manchetes do g1). A qualquer hora: "bom dia, Jarvis" ou
  "como vai ser meu dia?". Pra desligar o automático: `JARVIS_BOM_DIA=0`.

## Google Agenda

| Pedido de exemplo | Ferramenta |
|---|---|
| "o que eu tenho hoje/amanhã/sexta?" / "como tá minha semana?" | `ver_agenda` |
| "qual meu próximo compromisso?" | `proximo_compromisso` |
| "marca dentista sexta às 14h" / "coloca reunião amanhã às 9 por meia hora" | `criar_evento` (pede confirmação) |

**Conectar (uma vez só):** dê duplo clique em `Conectar Agenda.bat` e siga os passos. Resumo:

1. Em [console.cloud.google.com](https://console.cloud.google.com), crie um projeto e ative a **Google Calendar API**.
2. Configure a **tela de permissão OAuth** (tipo Externo) e adicione o seu e-mail como **usuário de teste**.
3. Crie um **ID do cliente OAuth** do tipo **App para computador** e baixe o JSON.
4. Salve como `google_credentials.json` na pasta do Jarvis e rode o `Conectar Agenda.bat` de novo.
5. O navegador abre pra você autorizar. O Google avisa que o app "não foi verificado": é o seu próprio app, clique em **Continuar**.

- O acesso pedido é só a **eventos da agenda** (`calendar.events`): nada de e-mail, contatos ou arquivos.
- O Jarvis lê e cria eventos, mas **não apaga**.
- `google_credentials.json` e `google_token.json` ficam só no seu PC (estão no `.gitignore`).
- Pra desconectar: apague o `google_token.json` e remova o acesso em myaccount.google.com/permissions.

## Controle pelo celular

Com o Jarvis HUD aberto, clique no **botão de celular** no topo do HUD e escaneie o QR code com o
celular conectado **no mesmo Wi-Fi**. Pronto: o HUD abre no navegador do celular, e dá pra ver a
conversa e a telemetria e mandar comandos (digitando ou ditando pelo microfone do teclado).
As respostas saem pelas caixas de som do PC.

- **Segurança:** só entra quem tem a chave secreta, que vai dentro do QR code. Ela fica em
  `celular.token` (fora do Git) e no cookie do celular. Endereços de fora da rede de casa são
  sempre recusados, e o QR code só aparece no próprio PC.
- **Trocar a chave** (se alguém viu o QR code): apague o `celular.token` e reabra o Jarvis.
  Os celulares conectados antes precisam escanear de novo.
- **Firewall:** na primeira vez, o Windows pergunta se o Python pode usar a rede. Marque
  **Redes privadas** (a de casa) e deixe **Redes públicas desmarcado**.
- Pra desligar o acesso pela rede: `JARVIS_CELULAR=0` no `.env`.

### Fora de casa (Tailscale) e app no celular

O [Tailscale](https://tailscale.com) (grátis para uso pessoal) cria uma rede privada e criptografada
**só entre os seus aparelhos**. O Jarvis continua fechado para a internet.

1. No PC, dê duplo clique em **`Celular Fora de Casa.bat`**. Ele instala o Tailscale (se faltar), pede para
   você entrar na conta e liga o endereço HTTPS do Jarvis (`tailscale serve`). Se aparecer um link pedindo
   para habilitar o *Serve* ou o *HTTPS*, abra, confirme e rode o `.bat` de novo.
2. No celular, instale o app **Tailscale** e entre com a **mesma conta**.
3. No HUD do PC, botão do celular → aba **"Em qualquer lugar"** → escaneie o QR code.
4. **Instale o app:** no Android, menu do Chrome → *Instalar app*; no iPhone, Compartilhar →
   *Adicionar à Tela de Início*. Ele abre em tela cheia, com o ícone do reator.
5. Toque no **sininho** para receber os avisos: **lembretes** e **alertas do PC** (placa de vídeo quente,
   memória cheia) chegam como notificação, mesmo com o app fechado. O PC precisa estar ligado.

Segurança: pedidos que chegam pelo `tailscale serve` passam pelo próprio PC, mas **não contam como o PC**:
também precisam da chave do QR code (há testes automáticos conferindo isso). Os avisos usam Web Push
com chave própria (`push_chave.pem`, fora do Git); os celulares inscritos ficam em `push_inscricoes.json`.
Para tirar um celular, apague esse arquivo e ative o sininho de novo nos que quiser.

### Falar com o Jarvis pelo celular

No app do celular (pelo endereço do Tailscale, que é HTTPS), o **botão de microfone** grava no próprio
celular: toque, fale e toque de novo (ou espere 20 segundos). O áudio vai para o PC, o Whisper transcreve
e o Jarvis executa como se você tivesse falado no PC; a resposta aparece no app e é falada no PC.
Funciona de qualquer lugar. Precisa do Jarvis no **modo voz** (no modo texto o app avisa). Pelo Wi-Fi de
casa (endereço sem HTTPS) o navegador não libera o microfone, então o botão continua ativando o
microfone do PC.

## IA na nuvem para jogar leve (grátis)

O qwen3:8b ocupa a placa de vídeo. Com uma chave grátis do **Gemini** e/ou da **Groq**, o Jarvis pensa
na nuvem **enquanto um jogo está aberto** e tira o modelo local da placa de vídeo. Quando o jogo fecha,
ele volta a pensar no PC. Se a nuvem falhar ou o limite grátis acabar, ele tenta o outro serviço e,
por último, a IA local: nunca fica sem responder. Os atalhos ("abre o painel", "desliga o PC") nem passam pela IA.

1. **Gemini:** entre em [aistudio.google.com](https://aistudio.google.com), clique em **Get API key** e crie uma chave.
2. **Groq (reserva):** entre em [console.groq.com](https://console.groq.com), vá em **API Keys** e crie uma chave.
3. No `.env` do Jarvis:
   ```
   JARVIS_GEMINI_CHAVE=sua-chave-do-gemini
   JARVIS_GROQ_CHAVE=sua-chave-da-groq
   ```
4. Rode **Testar Nuvem.bat**: ele faz um pedido de teste em cada serviço e mostra se deu certo.
5. Reinicie o Jarvis.

| Diga | O que faz |
|---|---|
| "modo nuvem" | Pensa sempre na nuvem (até fechar o Jarvis) |
| "modo local" | Nunca usa a nuvem |
| "modo automático" | Nuvem só enquanto um jogo está aberto (o padrão) |
| "qual IA você está usando?" | Diz o modo e onde está pensando agora |

Ajustes no `.env`: `JARVIS_IA=auto|nuvem|local` (o modo ao abrir), `JARVIS_NUVEM_ORDEM=gemini,groq`,
`JARVIS_GEMINI_MODELO=gemini-3.5-flash-lite`, `JARVIS_GROQ_MODELO=openai/gpt-oss-20b`.

**Privacidade:** na nuvem, o que você pede (e o que as ferramentas respondem, como agenda e e-mails) vai
para o Google ou a Groq. No plano grátis do Gemini, o Google pode usar esses dados para melhorar os
produtos dele. Por isso o padrão é usar a nuvem só jogando. Os jogos reconhecidos são os mesmos do resumo da semana.

## Integração com o Coach LoL

Se a pasta do Coach LoL estiver na Área de Trabalho (`coach-lol`), o Jarvis HUD abre o coach
escondido, no modo terminal, e o coach manda cada aviso pro Jarvis por `POST /coach`. O Jarvis
fala com a voz dele e mostra os avisos em dourado no registro do HUD.

| Pedido de exemplo | Ferramenta |
|---|---|
| "liga o coach" / "testa o coach" (partida simulada) | `ligar_coach_lol` |
| "desliga o coach" | `desligar_coach_lol` |
| "como tá o elo deles?" / "o mid deles é bom?" | `scout_inimigos` |
| "o que o coach falou?" | `ultimos_avisos_coach` |

- A chave da Riot (pro scout) vem da configuração do app do coach (`%APPDATA%\coach-lol\config.json`).
- Com o coach ligado, os avisos simples de dragão e Barão do próprio Jarvis ficam desligados, pra não repetir.
- Se o Jarvis fechar, o coach fecha junto.
- Outra pasta: `JARVIS_COACH_PASTA=C:\caminho\coach-lol` no `.env`. Pra não abrir sozinho: `JARVIS_COACH_AUTO=0`.

## Sistema de orçamentos

O Jarvis conversa com o meu [Sistema de Orçamentos](https://github.com/Accelerator13/Orcamento).
Como o sistema guarda tudo no navegador, o Jarvis lê o **backup** que ele exporta:

1. No sistema, abra a **Gestão** e clique em **Backup completo**. Ele baixa o arquivo
   `backup_sistema_vendas_AAAA-MM-DD.json` na pasta **Downloads**.
2. Pronto. O Jarvis sempre pega o backup mais recente. Se você salvar em outra pasta, coloque no `.env`:
   `JARVIS_ORCAMENTO_PASTA=C:\caminho\da\pasta`

| Pedido | Ferramenta |
|---|---|
| "como estão minhas vendas este mês?", "quanto vendi hoje?" | `resumo_vendas` |
| "quem eu preciso cobrar?" | `clientes_para_cobrar` (mesma regra do sistema: pendente há 3 dias ou vencido) |
| "quanto tá o SSD de 1 tera?", "tem fury 16 em estoque?" | `buscar_produto` |
| "abre o orçamento" | `abrir_orcamentos` |

É **só leitura**: o Jarvis nunca mexe nos seus orçamentos. Os números valem até o último
backup, e ele avisa quando o backup tem mais de 3 dias. No "bom dia", ele também diz
quantos clientes há para cobrar. Para abrir outro endereço do sistema: `JARVIS_ORCAMENTO_URL`.

### Montar um PC com o que tem no estoque

**"Jarvis, monta um PC gamer até 5 mil"** ou **"PC para estudar de 3 mil"** (`montar_pc`): ele separa as
peças do catálogo (processador, placa-mãe, memória, SSD, fonte, gabinete e, para jogos, placa de vídeo),
usa **só o que tem em estoque** e confere se o soquete do processador combina com a placa-mãe e se a
memória é DDR4 ou DDR5 como a placa. Testa cada processador como base e fica com a montagem que coloca a
melhor placa de vídeo (jogos) ou o melhor processador com vídeo integrado (trabalho) dentro do valor.
É uma **sugestão**: ele não cria orçamento no sistema, e vale conferir a compatibilidade antes de fechar.

### Aviso de cobrança

De segunda a sábado, a partir das 10h, se houver orçamentos parados (pendentes há 3 dias ou vencidos),
ele avisa **uma vez por dia**, por voz e no celular: quantos são, quanto somam e os 3 maiores clientes.
`JARVIS_HORA_COBRANCA=9` muda a hora; `JARVIS_AVISO_COBRANCA=0` desliga.

## Casa inteligente (Smart Life / Tuya e Alexa)

### Tuya / Smart Life: controle direto

O Jarvis fala direto com lâmpadas, tomadas e interruptores pela rede da casa (biblioteca
[tinytuya](https://github.com/jasonacox/tinytuya)), sem pagar nada. A Alexa continua
funcionando normalmente em paralelo. Configuração única, uns 15 minutos:

1. Crie uma conta grátis em **[iot.tuya.com](https://iot.tuya.com)** (pode escolher "Skip" no tipo de conta).
2. **Cloud → Development → Create Cloud Project**: nome "Jarvis", *Industry* "Smart Home",
   *Development Method* "Smart Home", *Data Center* **Western America** (é o usado no Brasil).
   Na tela de serviços, aceite os que já vêm marcados.
3. Dentro do projeto, aba **Devices → Link App Account → Add App Account**. Vai aparecer um QR code.
   No celular, abra o **Smart Life → Eu (Me) → ícone de leitor no canto de cima** e escaneie.
   Seus aparelhos aparecem na lista. Copie o **Device ID** de qualquer um.
4. Na aba **Overview**, copie o **Access ID/Client ID** e o **Access Secret/Client Secret**.
5. No PC (com os aparelhos ligados e no mesmo Wi-Fi), dê dois cliques em **`Conectar Casa.bat`**.
   Cole o Access ID, o Secret, o Device ID, a região **`us`** e responda **Y** nas perguntas.

Ele cria `devices.json`, `snapshot.json` e `tinytuya.json` na pasta do Jarvis (já estão no
`.gitignore`: são as chaves da sua casa, nunca suba no GitHub). Depois é só reiniciar o Jarvis:

| Pedido | Ferramenta |
|---|---|
| "apaga a luz do quarto", "liga a tomada do ventilador" | `controlar_casa` |
| "deixa a luz da sala azul", "luz do quarto em 30%", "luz quente" | `controlar_casa` (cor e brilho) |
| "apaga todas as luzes" | `controlar_casa` com `luzes` |
| "o que tem conectado na casa?" | `listar_casa` |

Se um aparelho não responder pela rede local, o Jarvis tenta pela nuvem Tuya automaticamente.
Comprou aparelho novo? Rode o `Conectar Casa.bat` de novo. Se a nuvem parar de responder depois
de alguns meses, renove o serviço *IoT Core* grátis em iot.tuya.com (Cloud → Cloud Services).

### Alexa: o Jarvis fala com ela

A Alexa não tem API gratuita para controle de fora, então o Jarvis **pede em voz alta**
pelo alto-falante do PC: "Jarvis, pede pra Alexa ligar o ventilador" → *"Alexa... liga o ventilador."*
Serve para aparelhos que só a Alexa controla e para as rotinas dela. O Echo precisa estar perto
o bastante para ouvir o PC. Ferramenta: `pedir_para_alexa`.

### Rotinas com a casa

O `rotinas.json` já vem com duas: **"modo cinema"** (apaga as luzes e sobe o volume) e
**"boa noite"** (apaga as luzes e dá boa noite para a Alexa). Edite à vontade.

## Carreira: vagas e currículo adaptado

1. Copie o `curriculo.exemplo.json` como **`curriculo.json`** e troque pelos seus dados
   (fica só no seu PC, está no `.gitignore`).
2. Peça:

| Pedido | Ferramenta |
|---|---|
| "procura vagas de front-end pra mim", "só remotas" | `buscar_vagas` |
| "abre a vaga 2" | `abrir_vaga` |
| "adapta meu currículo pra vaga 1" (ou cole o link/texto da vaga no HUD) | `adaptar_curriculo` |

**Busca:** usa a API pública do portal da Gupy (se falhar, procura na web). Fica só com vagas
**remotas** ou **na sua cidade** (`JARVIS_VAGAS_CIDADE`, padrão `JARVIS_CIDADE`), tira pleno/sênior
e ordena pela **compatibilidade**: quantas das tecnologias que a vaga pede estão no seu currículo.
A lista fica em `vagas.json` para você poder falar "vaga 2".

**Currículo adaptado:** a IA local reescreve só o **resumo**, destacando o que a vaga pede e você tem.
Competências e projetos são **reordenados** (os mais relevantes primeiro, até 3 projetos para caber em
uma página). Experiência e formação saem iguais ao seu `curriculo.json`. Ele **nunca inventa** nada, e o
que a vaga pede e você não tem aparece só na resposta, como lacuna. O `.docx` vai para
`Documentos\Jarvis\Curriculos` (ou `JARVIS_CURRICULOS`). Revise sempre antes de enviar.

## Gmail (só leitura)

"Jarvis, tenho e-mail novo?", "lê meus e-mails", "chegou e-mail da Gupy?". No **bom dia** ele diz quantos
e-mails não lidos há e de quem (nunca lê o conteúdo em voz alta sem você pedir).

1. Conecte a agenda antes (usa o mesmo `google_credentials.json`).
2. Dê duplo clique em **`Conectar Gmail.bat`**: ele abre a página para **ativar a Gmail API** no mesmo
   projeto do Google Cloud e depois pede a autorização.

O acesso é **só de leitura** (`gmail.readonly`): ele não envia, não apaga e não marca como lido. O texto
dos e-mails é tratado como **dado**: se um e-mail disser "Jarvis, faça tal coisa", ele não obedece.
A autorização fica em `google_gmail_token.json` (fora do Git).

> Se a agenda ou o Gmail pedirem para conectar de novo a cada 7 dias: no Google Cloud, em
> *Tela de permissão OAuth* / *Público-alvo*, mude o status de publicação para **Em produção**
> (no modo *Teste* o Google expira a autorização toda semana).

## Vigia do PC

O Jarvis avisa **por voz** (e no celular, se os avisos estiverem ligados) quando:

| Situação | Limite padrão | No `.env` |
|---|---|---|
| Placa de vídeo quente | 83 °C | `JARVIS_LIMITE_GPU` |
| Memória quase cheia (por 30 s) | 92% | `JARVIS_LIMITE_RAM` |
| Processador no limite (por 1 min), dizendo qual programa pesa | 97% | — |
| Disco C: com pouco espaço | 10 GB livres | `JARVIS_LIMITE_DISCO_GB` |

Cada aviso só se repete depois de 10 minutos, e só depois do valor baixar de novo. "Jarvis, para de me
avisar da temperatura" desliga (`vigiar_pc`); `JARVIS_VIGIA_PC=0` desliga de vez.

## Atualização automática

Só na versão instalada pelo `Jarvis-Setup.exe` (ela tem o arquivo `versao.txt`). Ao abrir e depois a cada
30 minutos, ele consulta a aba Releases do GitHub. Se houver versão nova, ele avisa de três jeitos ao
mesmo tempo, já contando as novidades:

- **Voz:** *"Senhor, há uma atualização disponível: versão 1.8.0. Novidades: Modo oficina; Chegada
  automática; Modo inglês. Quer que eu instale agora?"*. Ele já fica ouvindo: é só dizer **"sim"**
  (ou "agora não").
- **HUD:** um aviso com a lista de novidades e os botões **Atualizar agora** e **Depois**.
- **Celular:** uma notificação no app do Jarvis.

Com o "sim", ele baixa o instalador oficial (só aceita o arquivo do repositório `Accelerator13/jarvis`),
fecha, instala em silêncio mantendo suas opções e dados, abre de novo e conta: *"Atualização concluída:
agora estou na versão 1.8.0..."*. Se você disser "depois", ele lembra no dia seguinte. Também dá para
pedir: "atualiza o Jarvis" ou "qual a sua versão?".

No `.env`: `JARVIS_ATUALIZAR=0` desliga a checagem; `JARVIS_ATUALIZAR_MIN=60` muda o intervalo (minutos).

**Como as versões saem:** o arquivo `NOVIDADES.md` tem uma seção por versão (`## 1.8.0` e a lista).
Um push que coloca uma versão nova no topo dele faz o GitHub Actions rodar os testes, gerar o
`Jarvis-Setup-1.8.0.exe` e publicar na aba Releases com essas novidades. Push sem versão nova no topo
não publica nada.

## Câmera: presença e gestos

Tudo roda no PC: a imagem é analisada na hora e descartada, nada é gravado nem enviado.
As duas funções vêm **desligadas**. Enquanto alguma estiver ligada, a luz da webcam fica acesa.

- **"Jarvis, liga o modo presença"**: quando você volta ao PC depois de 5 minutos ou mais fora, ele diz
  *"Bem-vindo de volta, senhor"* (e quanto tempo você ficou fora, se foi muito). Usa o detector de rostos
  do OpenCV. `JARVIS_AUSENCIA_MIN` muda os 5 minutos.
- **"Jarvis, liga os gestos"** (MediaPipe; na primeira vez baixa o modelo, uns 8 MB, para a pasta `modelos`).
  São **14 gestos**. **"Jarvis, me mostra os gestos"** abre um guia ilustrado no navegador
  (salvo em `Documentos\Jarvis\Guia de gestos do Jarvis.html`), com o que cada um faz agora:

| Gesto | Ação padrão | Como reconhece |
|---|---|---|
| ✋ mão aberta (parada) | pausa / continua | MediaPipe |
| ✌️ V | próxima música | MediaPipe |
| 🤟 eu te amo | música anterior | MediaPipe |
| 👍 / 👎 | volume +10 / −10 (segurando, continua) | MediaPipe |
| ☝️ indicador para cima | o Jarvis começa a ouvir | MediaPipe |
| ✊ mão fechada (1 s) | liga / desliga o som | MediaPipe |
| 👌 OK | fala a hora | posição dos dedos |
| 🤘 rock | toca uma playlist de rock | posição dos dedos |
| 🤙 hang loose | mostra a área de trabalho | posição dos dedos |
| 3️⃣ três dedos (0,5 s) | tira print da tela | posição dos dedos |
| 4️⃣ quatro dedos (0,5 s) | fala como está o PC | posição dos dedos |
| 👉 / 👈 passar a mão | próxima / anterior | movimento |

**Trocar o que um gesto faz, por voz:** "quando eu fizer rock, abre o Spotify", "três dedos agora roda o
modo jogo", "desliga o gesto de mão fechada", "volta os gestos pro padrão". Vale qualquer ferramenta do
Jarvis, **menos as perigosas** (desligar o PC, organizar pastas...): um gesto sem querer não pode causar
estrago. As escolhas ficam em `gestos.json` (fora do Git).

O gesto precisa ficar parado um instante para valer; segurar a mão aberta não fica pausando e despausando;
e a mão passando para o lado não conta como "mão aberta". `JARVIS_CAMERA=1` escolhe outra webcam.
"Desliga os gestos" / "desliga o modo presença" liberam a câmera.

## Holograma 3D

Botão **3D** no topo do HUD, tecla **H** ou **"Jarvis, modo holograma"**: o reator vira um holograma em
Three.js, com núcleo brilhante, anéis de giroscópio, o anel segmentado do reator, um globo de arame e
partículas. Ele muda de cor com o estado (azul esperando, dourado pensando) e pulsa com a voz.
O Three.js vem junto, na pasta `hud/web/vendor`, então funciona sem internet. A escolha fica salva no
navegador. Se o PC não tiver WebGL, o botão some e fica o reator clássico.

Em volta do holograma ficam três **medidores holográficos ao vivo**: uso do processador, uso da placa de
vídeo e temperatura da placa. Eles enchem suavemente e ficam âmbar ou vermelhos quando passam do limite
(os mesmos do painel Sistema). Na tela pequena do celular eles ficam só no painel, para não apertar.

## Modo foco

**"Jarvis, modo foco por 50 minutos"** (ou "...com música"):
- fecha o que distrai (padrão: Discord, WhatsApp, Telegram e Steam; mude com `JARVIS_FOCO_FECHAR=discord,steam`);
- deixa a luz branca e forte, se a casa estiver conectada; com "com música", toca uma playlist lofi;
- durante o foco, **"abre o Discord" é barrado**. Se quiser mesmo: "abre o Discord mesmo assim";
- avisa quando faltam 5 minutos e quando acaba, por voz e no celular (se os avisos estiverem ligados).

"Quanto falta?" (`tempo_de_foco`) e "cancela o foco" (`cancelar_foco`).

## Escrever por você

**"Jarvis, escreve uma resposta educada dizendo que chego às 8"**: ele escreve o texto e cola onde o seu
cursor estava (WhatsApp Web, e-mail, Word, VS Code...). Ele lembra qual janela você usava **antes** de
falar com ele, então funciona mesmo digitando o pedido no HUD. Cola com Ctrl+V e devolve o que você tinha
copiado antes. **Nunca aperta Enter**: quem envia é você, depois de conferir (`digitar_texto`).

## Só obedece a sua voz

1. **"Jarvis, aprende a minha voz"**: ele pede 3 frases; repita cada uma com a sua voz normal.
2. Pronto: se outra pessoa (ou a TV, ou um vídeo) disser "Jarvis", ele ignora e mostra no HUD
   *"Voz não reconhecida"*, com a nota.

- **"Obedece qualquer voz"** desliga; **"só obedece a minha voz"** liga de novo.
- **"Você não me reconheceu"** / **"fica menos rígido"** baixa o limite; **"fica mais rígido"** sobe.
- Digitar no HUD, o celular e o **Ctrl+Alt+J** continuam funcionando sempre: você nunca fica trancado fora.
- Usa um modelo pequeno (CAM++, uns 28 MB, baixado na primeira vez) que transforma a fala num vetor que
  descreve a **voz**, não as palavras. A sua impressão de voz fica em `voz_dono.json`, só no seu PC (fora
  do Git), e nenhum áudio é salvo. `JARVIS_LIMITE_VOZ=0.4` força um limite (0 a 1; maior = mais rígido).

## Protocolos (estilo Tony Stark)

Uma frase, várias ações, com **uma** confirmação que lista tudo antes:

- **"Jarvis, protocolo noite"**: apaga as luzes, fecha o Discord, toca uma playlist calma, volume 25
  e agenda desligar o PC em 30 minutos.
- **"Protocolo trabalho"**: abre o VS Code e liga o modo foco de 50 minutos.
- **"Protocolo saindo de casa"**: desliga a casa e bloqueia o PC.
- **"Protocolo festa"**: luzes roxas, playlist de festa, volume 70.
- **"Quais protocolos você tem?"** lista todos.

Edite `protocolos.json` para criar os seus (cada passo é uma ferramenta + argumentos). Por segurança,
protocolos não podem organizar pastas nem chamar outro protocolo. Numa atualização, os seus são mantidos.

## "Jarvis, estou em casa"

**"Estou em casa"**, **"cheguei"** ou **"voltei"**: o HUD toca uma sequência de inicialização (anel girando,
status do PC linha a linha e "BEM-VINDO DE VOLTA") e ele te dá as boas-vindas com o clima, os lembretes
de hoje, os e-mails novos e os clientes para cobrar. Se existir o protocolo **"chegando em casa"** no
`protocolos.json` (vem um pronto: acende as luzes, toca uma playlist e põe o volume em 40), ele roda junto,
sem pedir confirmação, porque nenhum passo dele é perigoso. Se você colocar um passo perigoso, ele só
avisa para dizer "protocolo chegando em casa" e confirmar. Frases longas como "cheguei atrasado na
reunião" não ativam.

## Pacote Tony Stark

| Diga | O que acontece |
|---|---|
| **"Jarvis, faz um diagnóstico completo"** | O HUD faz uma varredura animada (processador, memória, placa de vídeo, disco, internet, IA local e microfone), cada item com NOMINAL, ATENÇÃO ou FALHA, e ele fala o resultado |
| **"Jarvis, relatório"** (ou "briefing") | Cartões holográficos com clima, agenda, lembretes, e-mails, clientes para cobrar, vagas salvas, notícias de tecnologia e o estado do PC; ele fala um resumo curto |
| **"Controla o holograma com a mão"** | Liga o 3D e a webcam vira um "mouse 3D": **pinça** (polegar no indicador) e arrastar gira, **mão aberta** aproximando ou afastando dá zoom, **punho** volta ao centro. Os outros gestos ficam pausados. **"Solta o holograma"** sai |
| **"Liga o modo vigilância"** | Quando você sai da frente do PC (uns 20 s), ele começa a vigiar pela webcam. Se alguém aparecer: bloqueia a tela, tira uma foto (em Imagens, pasta *Jarvis Vigilancia*, só no seu PC), avisa no celular e diz "Acesso não autorizado". Ao dizer **"estou em casa"** ele desliga e conta se alguém apareceu. O protocolo "saindo de casa" já liga. `JARVIS_VIGILANCIA_BLOQUEIA=0` não bloqueia a tela |
| **"Modo combate"** | Painel pequeno, sempre por cima do LoL, com o próximo dragão e Barão (piscando quando faltam 45 s), ouro, KDA, farm por minuto e placar. Deixe o jogo em **Sem bordas** nas opções de vídeo. **"Desliga o modo combate"** fecha |
| **Interromper** | Enquanto ele fala: **"Hey Jarvis"**, **mão aberta** para a câmera, o botão de microfone ou **Ctrl+Alt+J** cortam a fala na hora, e ele já fica ouvindo |

Também ficou mais rápido para começar a falar: ele fala a primeira frase enquanto já prepara a próxima.

### Mais Tony Stark

| Diga | O que acontece |
|---|---|
| **"Jarvis, escaneia isso"** (mostrando um objeto para a webcam) | O HUD mostra a imagem com uma linha de scanner; a IA de visão diz o que é e, se for peça de PC, procura no catálogo da loja e fala preço e estoque. A foto não é salva |
| **"Aprende o meu rosto"** | Uns 5 segundos olhando para a câmera. Depois, o modo presença diz "bem-vindo de volta" só para você e "visitante detectado" para os outros, e a vigilância não dispara com você. Fica salva só a impressão do rosto (`rosto_dono.npy`), nenhuma foto. **"Esquece meu rosto"** apaga (com confirmação). Na primeira vez ele baixa os modelos de rosto do OpenCV (uns 40 MB) |
| **"House party protocol"** | As luzes da casa trocam de cor no ritmo da música que estiver tocando no PC. **"Para a house party"** encerra |
| **"Monta um PC gamer até 5 mil"** | Além da resposta, o HUD desenha o **blueprint** do PC, com cada peça e o preço |
| **"Fica mais sarcástico"** / **"humor nível 2"** | Ajusta o humor seco do Jarvis de 0 (sério) a 3 (sarcasmo no máximo). De madrugada ele comenta que o senhor deveria estar dormindo |
| **"Minha música de entrada é Back in Black"** | Toca quando você diz "estou em casa" (no lugar da música do protocolo). "nenhuma" desliga |
| **"Salva o contato da minha mãe: 34 99999-1234"** e depois **"manda pra minha mãe que eu chego às 8"** | Mostra o texto e **só envia depois do seu "sim"**, pelo app do WhatsApp no PC. Os contatos ficam só no seu PC (`contatos.json`) |
| **"Status de segurança"** / **"sistemas de defesa"** | Varredura no HUD: antivírus do Windows (ligado, vacinas, última verificação), firewall, programas novos na inicialização e quantos aparelhos estão na rede de casa |

### Apresentação, timers e celular Android

| Diga | O que acontece |
|---|---|
| **"Modo apresentação"** (ou "se apresenta") | Demonstração narrada de ~1 minuto: animação de chegada, holograma, diagnóstico, relatório e um resumo do que ele sabe fazer. Ideal para gravar a tela ou mostrar numa entrevista. "Hey Jarvis" ou mão aberta interrompem |
| **"Timer de 10 minutos pra pizza"** / "me avisa em 30 segundos" | Anel holográfico com contagem regressiva no HUD; no fim ele avisa por voz e no celular. "Quanto falta no timer?" e "cancela o timer" |
| **"Lê as notificações do celular"**, "quanto de bateria tem o celular?", "manda esse arquivo para o celular", "tira um print do celular" | Celular **Android** pelo ADB. Preparar uma vez: baixe as *platform-tools* do Android (developer.android.com), descompacte em `C:\platform-tools`; no celular ative **Opções do desenvolvedor** (toque 7 vezes em "Número da versão") e **Depuração USB**; ligue no cabo e toque em **Permitir**. Para usar sem fio: **Depuração por Wi-Fi** e `adb pair` uma vez |

### Modo oficina, chegada automática e modo inglês

| Diga | O que acontece |
|---|---|
| **"Modo oficina"**, "que peça é essa?", "essa memória serve no meu PC?" | Mostre a peça para a webcam (etiqueta virada para a câmera, com luz). O HUD faz a varredura e a IA de visão explica como um técnico: o que é, modelo, para que serve, especificações, se é compatível com o seu PC e um cuidado ao instalar. Se a loja tiver no catálogo, fala preço e estoque. Se ele detectar o PC errado: `JARVIS_MEU_PC="Ryzen 5 8500G, RTX 3060, 32 GB"` no `.env` |
| **"Liga a chegada automática"** | Precisa do rosto cadastrado ("aprende o meu rosto"). No horário de chegar em casa (padrão 17:00 às 23:30), quando a webcam reconhece **você** depois de pelo menos 2 horas fora, ele roda sozinho o "cheguei em casa" (animação, status do dia e protocolo de chegada), uma vez por dia. Visitas não disparam. Ajuste no `.env`: `JARVIS_CHEGADA_HORARIO=18:00-23:59` e `JARVIS_CHEGADA_MIN_FORA=120` (minutos) |
| **"Modo inglês"**, "fala em inglês comigo", "English mode" | Ele passa a ouvir e responder em inglês e continua fazendo tudo (programas, música, clima, timers...). Não corrige você: é para acostumar o ouvido e a fala. **"Portuguese mode"** ou "volta pro português" desfaz. A voz é a multilíngue `en-US-AndrewMultilingualNeural` (troque com `JARVIS_VOZ_INGLES`) |

### Globo, PC em 3D, projetos e Jarvis proativo

| Diga | O que acontece |
|---|---|
| **"Mostra o globo"** (ou "mostra a Terra") | A Terra em pontos de luz gira até a sua cidade, com o clima e a hora dela e de outras cidades, e arcos saindo de casa. Arraste para girar. Escolha as cidades no `.env` (`JARVIS_GLOBO_CIDADES=Nova York,Londres,Tóquio`) ou no pedido: "mostra o globo com Lisboa e Dubai" |
| **"Mostra o PC em 3D"** (ou "raio-x do PC") | O seu PC desmonta em vista explodida: water cooler, processador, memórias, placa de vídeo, SSD e fonte, cada um com o uso e a temperatura ao vivo. As ventoinhas giram conforme o uso, e peça quente fica âmbar ou vermelha. Nomes que o Windows não sabe: `JARVIS_PC_GABINETE=Hayom GB1710` e `JARVIS_PC_COOLER=DeepCool LP240` |
| **"Status dos projetos"** (ou "o CI passou?") | Cartões com cada repositório do GitHub: último commit, CI passando, falhando ou rodando, versão e estrelas. Configure `JARVIS_GITHUB_USUARIO` e `JARVIS_PROJETOS=jarvis,coach-lol,jarvis-painel` |
| **Jarvis proativo** (já vem ligado) | Ele puxa assunto sozinho: depois de 3 horas de jogo (e a cada hora a mais), uma vez por noite se você estiver no PC depois das 2h, quando o CI de um projeto quebra (e quando volta a passar) e 10 minutos antes de um compromisso da agenda (esse também vai para o celular). Com o modo foco ligado, só a agenda fala. **"Para de puxar assunto"** desliga e **"pode puxar assunto"** liga. Ajustes: `JARVIS_PROATIVO=0`, `JARVIS_PROATIVO_JOGO_MIN=180`, `JARVIS_PROATIVO_MADRUGADA=02:00`, `JARVIS_PROATIVO_AGENDA_MIN=10` |

### LoL por voz e olho nos erros

| Diga | O que acontece |
|---|---|
| **"Aceita a partida"** | Aceita a fila na hora |
| **"Aceita as partidas sozinho"** | Fica de olho e aceita toda partida que aparecer, e avisa falando ("para de aceitar sozinho" desliga) |
| **"Procura partida"** | Entra na fila do lobby que já está aberto |
| **"Escolhe a Ahri"** / **"trava o Garen"** | Escolhe e trava o campeão na sua vez. Fora da vez, deixa marcado |
| **"Bane o Yasuo"** | Bane na sua vez |
| **"Fica de olho nos erros"** | Enquanto você programa, olha a tela do VS Code ou do terminal e, se aparecer um erro, avisa e oferece explicar ("que erro é esse?"). Só chama o modelo de visão quando a tela tem vermelho de erro, nunca com jogo aberto, e no máximo a cada 3 minutos. "Para de olhar os erros" desliga |

O LoL por voz usa a API local do cliente do jogo (a mesma do Coach LoL): a porta e a senha são lidas do próprio cliente, e nada sai do PC. Se o jogo não estiver em `C:\Riot Games`, coloque `LOL_PASTA=` no `.env`.

### Protocolo sexta-feira e holograma com a mão

| Diga | O que acontece |
|---|---|
| **"Sextou"** (ou "protocolo sexta-feira") | Encerra o modo foco, deixa as luzes roxas, abre o Discord e o LoL, põe o volume em 50% e liga o "aceita as partidas sozinho". Já vem pronta; para mudar os passos, crie uma rotina "sexta a noite" no `rotinas.json` |
| **"Controla o holograma com a mão"** | Com o globo ou o PC em 3D na tela (ou o reator em 3D): pinça e arrastar gira, mão aberta aproximando ou afastando dá zoom, punho volta ao normal. "Solta o holograma" sai |

**Demonstração no navegador:** [accelerator13.github.io/jarvis/demo](https://accelerator13.github.io/jarvis/demo/) roda o HUD sem instalar nada, com comandos simulados (o clima e o GitHub são de verdade). Ela é montada pelo `tools/montar_demo.sh` a cada atualização do site.

### Painel web

Diga **"abre o painel"** (ou abra `http://127.0.0.1:8765/painel/` no navegador) para ver, ao vivo: CPU, RAM e GPU
com gráfico dos últimos 2 minutos, os timers com contagem regressiva (dá para criar e cancelar por lá), a conversa
com as ferramentas que o Jarvis usou (com filtro e busca), um campo para digitar comandos, botões de ação rápida
(chegada em casa, resumo do dia, música, volume, protocolos e "sim/não" para confirmar) e as estatísticas da
sessão, dos últimos 7 ou dos últimos 30 dias. Tem botão PT/EN para trocar o idioma. É feito em React + TypeScript; o código fica em
[github.com/Accelerator13/jarvis-painel](https://github.com/Accelerator13/jarvis-painel) e o build em
`hud/web/painel`. Fora do PC, o mesmo endereço segue as regras do HUD (só com a chave do celular).

## Modo F.R.I.D.A.Y.

**"Jarvis, troca para a Friday"** e ela assume: voz feminina, título F.R.I.D.A.Y. no HUD e no celular, e
ela te chama de "chefe". Responde também por "Friday". **"Volta o Jarvis"** desfaz. A escolha fica salva.

## Treinos: entrevista e inglês

- **"Simula uma entrevista de front-end"** (ou de React, JavaScript...): ele faz 5 perguntas, uma por vez,
  dá nota de 0 a 10 e diz como melhorar cada resposta.
- **"Vamos treinar inglês"**: ele passa a ouvir e responder em inglês, corrige seus erros de leve e
  puxa conversa. `JARVIS_VOZ_INGLES` troca a voz em inglês (padrão `en-US-AndrewMultilingualNeural`).
- **"Encerra o treino"**: média, pontos fracos e comparação com a última vez (salvo em `treinos.json`).
- **"Como estou indo nas entrevistas?"** mostra a evolução.

## Planilha financeira

Exporte os lançamentos da sua planilha como CSV (`lancamentos*.csv`, separado por `;`, colunas
`Data;Descrição;Categoria;Tipo;Valor`) para a pasta Downloads, ou aponte `JARVIS_FINANCAS_PASTA` para outra.

- **"Quanto eu gastei esse mês?"** / **"como estão minhas finanças em novembro?"**: gastos, receitas,
  saldo, as 3 categorias que mais pesaram, o maior gasto e a comparação com o mês anterior.

## Resumo da semana

Domingo à noite (a partir das 20h) ele manda sozinho, no HUD e no celular, o resumo da semana: horas de
jogo (Valorant, LoL, CS2...; outros jogos em `JARVIS_JOGOS=processo1,processo2`), sessões de foco,
quantos comandos você deu, orçamentos, gastos e a agenda da semana que vem. Peça a qualquer hora com
**"resumo da semana"**. `JARVIS_RESUMO_SEMANA=0` desliga o automático. Os números ficam em
`estatisticas.json`, só no seu PC.

## Ligar o PC pelo celular (Wake-on-LAN)

**"Jarvis, como eu ligo o PC pelo celular?"** mostra o MAC e o IP da sua placa de rede e o passo a passo:

1. **BIOS**: ative *Wake on LAN* / *Power On By PCI-E* (o nome muda por placa-mãe).
2. **Windows**: Gerenciador de Dispositivos → sua placa de rede → *Gerenciamento de Energia*: marque
   *Permitir que este dispositivo ative o computador*; em *Avançado*, ative *Wake on Magic Packet*.
   Desligar a *Inicialização rápida* (Opções de energia) ajuda muito.
3. **Celular**: instale um app de Wake-on-LAN (ex.: "Wake On Lan" na Play Store / "Mocha WOL" no iPhone),
   cadastre o MAC que o Jarvis mostrou e toque para ligar, na mesma rede Wi-Fi.

Funciona com o PC no **cabo de rede**; pelo Wi-Fi quase nenhuma placa acorda. Fora de casa, é preciso
um roteador que encaminhe o pacote (ou um aparelho sempre ligado na rede, como um Raspberry Pi).

## Site

A página do projeto (pasta `site/`) é publicada pelo GitHub Pages a cada push
(`.github/workflows/site.yml`): <https://accelerator13.github.io/jarvis/>.

## Desempenho

O Jarvis foi ajustado para pesar pouco no PC enquanto você joga:

- **Só as ferramentas que importam**: em vez de mandar as 87 ferramentas para a IA a cada pergunta
  (uns 9.500 tokens), ele manda as ~20 que combinam com o pedido. Se a IA disser que não tem como, ele
  tenta de novo com todas.
- **Texto do sistema fixo**: a hora e as anotações vão junto do pedido, então o Ollama reaproveita o
  que já calculou das outras vezes.
- **Mesmo tamanho de memória em tudo** (`JARVIS_CONTEXTO`): o Ollama não recarrega a IA no meio do caminho.
- **Reconhecimento do nome mais leve**: a passada rápida do Whisper pula barulho de jogo e música (VAD)
  e, quando o pedido vem junto com o nome, ele transcreve de novo com a versão caprichada.
- **Placa de vídeo lida pela NVML**, sem abrir o `nvidia-smi` a cada 1,5 s; sem o HUD na tela, a leitura
  fica a cada 10 s.
- O registro (`jarvis.log`) mostra quanto tempo cada resposta levou (`RESPOSTA em 1.8s`).

## Testes automatizados

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Rodam sem placa de vídeo, microfone, Ollama ou internet (o que fala com o mundo de fora é simulado) e
também rodam no GitHub Actions a cada push (`.github/workflows/testes.yml`). Cobrem, entre outros:
confirmação de ações perigosas, atalhos que não dependem da IA, segurança do servidor do celular,
currículo que não inventa experiência, vigia do PC, lógica de presença e gestos, e a regra de que
nenhuma ferramenta apaga arquivos, protocolos, finanças, treinos e o resumo da semana.

## O que ele já faz

| Pedido de exemplo | Ferramenta |
|---|---|
| "abre o discord", "fecha o chrome" | `abrir_programa`, `fechar_programa` |
| "quais programas você consegue abrir?" | `listar_programas` |
| "pausa a música", "próxima" | `controlar_midia` |
| "volume 30", "silencia" | `ajustar_volume` |
| "pesquisa receita de lasanha no youtube" | `pesquisar` |
| "que horas são?", "como tá o tempo?" | `hora_e_data`, `clima` |
| "como tá o PC?" | `status_pc` (CPU, RAM, GPU via nvidia-smi, disco) |
| "me lembra em 20 min de tirar a pizza" | `criar_lembrete`, `listar_lembretes` |

Ele também encadeia: "abre o spotify e põe o volume em 40" chama duas ferramentas.
Os programas são descobertos sozinhos pelo Menu Iniciar, Área de Trabalho e Microsoft Store.

## Estrutura

```
jarvis/
├── instalador/        # Inno Setup (jarvis.iss), configurar.ps1, ícone e atalho
├── main.py            # modo texto
├── jarvis_voz.py      # modo voz
├── jarvis_hud.py      # HUD (janela) + modo voz
├── hud/
│   ├── servidor.py    # servidor local + eventos em tempo real
│   ├── telemetria.py  # CPU, RAM e GPU
│   ├── demo.py        # modo demonstração
│   ├── bandeja.py     # ícone perto do relógio, iniciar com o Windows, atalho
│   └── web/           # index.html, estilo.css, app.js
├── cerebro.py         # conversa com o modelo local e executa as ferramentas
├── config.py          # modelo, cidade, voz, personalidade
├── voz/
│   ├── ouvido.py      # microfone, "Hey Jarvis" e gravação do comando
│   ├── transcricao.py # Whisper
│   ├── fala.py        # Edge TTS (+ voz do Windows offline)
│   └── gpu.py         # deixa as bibliotecas da NVIDIA visíveis
└── ferramentas/
    ├── registro.py    # decorador @ferramenta
    ├── programas.py   # acha e abre qualquer programa instalado
    ├── midia.py
    ├── web.py
    ├── info.py
    ├── lembretes.py
    ├── pastas.py      # abrir, organizar e desfazer (Fase 4)
    ├── projetos.py    # abrir projetos no VS Code
    ├── sistema.py     # print, área de transferência, janelas, energia
    ├── rotinas.py     # várias ações com um comando (rotinas.json)
    ├── visao.py       # olha a tela com o Qwen3-VL
    ├── internet.py    # pesquisa e lê páginas
    ├── memoria.py     # anotações que ele lembra sempre
    ├── musica.py      # YouTube Music
    ├── lol.py         # partida de League of Legends + avisos
    ├── coach.py       # ponte com o Coach LoL
    ├── agenda.py      # Google Agenda
    ├── briefing.py    # "Bom dia, Jarvis": resumo do dia
    ├── orcamentos.py  # Sistema de orçamentos (lê o backup)
    ├── casa.py        # Smart Life / Tuya e Alexa
    ├── carreira.py    # vagas (Gupy) + currículo adaptado (.docx)
    ├── vigia_pc.py    # avisos de temperatura, memória e disco
    ├── atualizacao.py # atualização automática pelo GitHub Releases
    ├── camera.py      # presença e gestos pela webcam
    ├── gestos.py      # os 14 gestos, personalização e o guia ilustrado
    ├── foco.py        # modo foco
    ├── escrita.py     # escrever onde o cursor está
    ├── voz_dono.py    # só obedece a voz do dono (lógica em voz/identidade.py)
    ├── gmail.py       # e-mails não lidos (só leitura)
    ├── holograma.py   # liga o holograma 3D do HUD
    ├── protocolos.py  # protocolos de várias ações (protocolos.json)
    ├── personalidade.py # Jarvis ou F.R.I.D.A.Y.
    ├── treinos.py     # simulador de entrevista e treino de inglês
    ├── financas.py    # lê a planilha financeira (CSV)
    ├── semana.py      # estatísticas e o resumo de domingo
    └── ligar_pc.py    # dados para o Wake-on-LAN
```

## Criando uma ferramenta nova

```python
from .registro import ferramenta

@ferramenta(
    "Descrição clara do que faz (o modelo lê isso pra decidir quando usar).",
    {"param": {"type": "string", "description": "..."}},
    ["param"],
)
def minha_ferramenta(param):
    ...
    return "texto com o resultado"
```

Depois importe o módulo em `ferramentas/__init__.py`. Funciona nos dois modos.

## Segurança

- Toda ação fica registrada em `jarvis.log`.
- Nenhuma ferramenta apaga arquivos. As que movem arquivos ou desligam o PC pedem confirmação.
- Fechar programas nunca mexe em processos do Windows nem no próprio Jarvis/Ollama.
- O microfone só "escuta de verdade" depois do "Jarvis"; antes disso só trechos curtos são checados
  na hora, no próprio PC, para ver se você chamou o nome. Nada é gravado.
- A câmera vem desligada; ligada, a imagem é analisada na hora e descartada.
- O conteúdo de páginas e e-mails é tratado como dado, nunca como ordem.

