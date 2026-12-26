# Novidades do J.A.R.V.I.S.

Cada push que coloca uma versão nova no topo deste arquivo publica o instalador sozinho
(GitHub Actions). O Jarvis instalado percebe, fala estas novidades e pergunta se pode atualizar.

## 1.14.0

- "Sextou" (ou "protocolo sexta-feira"): encerra o foco, luzes roxas, abre Discord e LoL e aceita as partidas sozinho
- Holograma com a mão agora também gira e dá zoom no globo e no PC em 3D
- Demonstração no navegador: o HUD roda no site, sem instalar nada
- README com GIFs do globo, do PC em 3D, dos projetos e do holograma

## 1.13.0

- LoL por voz: "aceita a partida", "procura partida", "escolhe a Ahri", "bane o Yasuo" e "aceita as partidas sozinho"
- "Fica de olho nos erros": avisa quando aparece um erro no VS Code ou no terminal e oferece explicar
- Painel web: gráfico de foco e jogo por dia no histórico de 7 e 30 dias

## 1.12.0

- "Mostra o globo": a Terra em 3D no HUD, girando até a sua cidade, com clima e hora das cidades do mundo
- "Mostra o PC em 3D": o PC desmontado em vista explodida, com uso e temperatura ao vivo em cada peça
- "Status dos projetos": cartões com último commit, CI e versão de cada repositório do GitHub
- Jarvis proativo: avisa sozinho das horas de jogo, da madrugada, de CI quebrado e de compromisso chegando ("para de puxar assunto" desliga)

## 1.11.0

- IA na nuvem grátis (Gemini, com a Groq de reserva): com um jogo aberto, o Jarvis pensa na nuvem e libera a placa de vídeo; sem jogo, volta para o PC
- Se a nuvem falhar ou o limite grátis acabar, ele usa a IA local sozinho
- Comandos "modo nuvem", "modo local", "modo automático" e "qual IA você está usando?"
- Testar Nuvem.bat confere as chaves

## 1.10.2

- "Desliga o PC" e "reinicia o PC" sem dizer um tempo agora acontecem em 10 segundos depois do "sim", e não mais em 1 minuto (ajuste com JARVIS_DESLIGAR_SEGUNDOS no .env)

## 1.10.1

- Coach LoL: o Jarvis acha sozinho o clone do GitHub (inclusive dentro de uma subpasta da Área de Trabalho)

## 1.10.0

- Painel: estatísticas dos últimos 7 e 30 dias (o Jarvis passa a guardar quais ferramentas usou e em que horário)
- Painel: botões de ação rápida para chegada em casa, resumo do dia, música, volume e protocolos
- Painel em português e inglês (botão PT/EN)

## 1.9.2

- "Abre o painel" agora abre o painel do Jarvis (antes ia para o Painel de Controle do Windows)

## 1.9.1

- Atualização automática corrigida: com a permissão total ligada, o instalador era fechado junto com o Jarvis e nada era instalado
- O instalador agora grava um registro em Jarvis-Setup.log (na pasta temporária) para facilitar achar problemas

## 1.9.0

- Painel web em React: diga "abre o painel" para ver telemetria, timers, conversa e estatísticas ao vivo no navegador
- Timers aparecem no HUD e no painel mesmo se você abrir depois de criar

## 1.8.0

- Modo oficina: mostre uma peça na webcam e ele explica o que é, as especificações e se serve no seu PC
- Chegada automática: reconhece seu rosto no horário de voltar para casa e roda a recepção sozinho
- Modo inglês: ouve e responde em inglês sem parar de fazer as tarefas
- Atualização avisada: versão nova aparece no HUD com botão, no celular e por voz, com as novidades

## 1.7.0

- Modo apresentação: demonstração narrada de 1 minuto
- Timers holográficos com anel de contagem regressiva no HUD
- Celular Android pelo ADB: notificações, bateria, arquivos e print
