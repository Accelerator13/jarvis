/* =========================================================
   J.A.R.V.I.S. · HUD
   Recebe eventos do Python (Server-Sent Events) e desenha:
   reator animado, telemetria, registro da conversa.
   ========================================================= */

const $ = (id) => document.getElementById(id);

const PILULA = {
  iniciando: "Inicializando",
  aguardando: "Em espera",
  ouvindo: "Ouvindo",
  transcrevendo: "Processando",
  pensando: "Pensando",
  falando: "Falando",
};

const estado = {
  atual: "iniciando",
  nivelAlvo: 0,      // 0..1 vindo do microfone ou da fala
  nivel: 0,          // suavizado
  fala: null,        // { valores, passo, inicio }
  cor: [79, 216, 255],
  ultimoNivelMic: 0,
  energia: 0.4,
};
window.jarvisEstado = estado; // o holograma 3D (holograma.js) lê daqui

/* ---------------- relógio ---------------- */
function atualizarRelogio() {
  const agora = new Date();
  $("hora").textContent = agora.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  $("data").textContent = agora.toLocaleDateString("pt-BR", {
    weekday: "long", day: "2-digit", month: "long",
  });
}
atualizarRelogio();
setInterval(atualizarRelogio, 1000);

/* ---------------- cores por estado ---------------- */
function corDoEstado(nome) {
  if (nome === "pensando" || nome === "transcrevendo") return [255, 181, 71];
  if (nome === "erro") return [255, 84, 104];
  return [79, 216, 255];
}

function mudarEstado(evento) {
  estado.atual = evento.estado;
  document.body.dataset.estado = evento.estado;
  if (evento.estado === "ouvindo") {
    // pedido novo: fecha os painéis holográficos do pedido anterior
    ["diagnostico", "relatorio", "blueprint", "scan"].forEach((id) => $(id)?.remove());
  }
  $("pilula-texto").textContent = PILULA[evento.estado] || evento.estado;
  $("estado-titulo").textContent = evento.texto || PILULA[evento.estado] || "";
  if (evento.estado === "aguardando") {
    estado.fala = null;
    setTimeout(() => { if (estado.atual === "aguardando") $("legenda").textContent = ""; }, 4000);
  }
  if (evento.estado === "ouvindo" || evento.estado === "transcrevendo") $("legenda").textContent = "";
  if (evento.texto && evento.texto.startsWith("Erro")) document.body.dataset.estado = "erro";
}

/* ---------------- registro da conversa ---------------- */
const registro = $("registro");

function limparRegistro() {
  registro.innerHTML = '<li class="vazio">Nenhuma conversa ainda. Diga "Hey Jarvis" ou digite abaixo.</li>';
}
limparRegistro();

function adicionar(classe, html, animarTexto) {
  registro.querySelector(".vazio")?.remove();
  const pertoDoFim = registro.scrollHeight - registro.scrollTop - registro.clientHeight < 80;
  const li = document.createElement("li");
  li.className = classe;
  li.innerHTML = html;
  registro.appendChild(li);
  while (registro.children.length > 120) registro.firstElementChild.remove();
  if (animarTexto) maquinaDeEscrever(li.querySelector(".texto"), animarTexto);
  if (pertoDoFim) registro.scrollTop = registro.scrollHeight;
}

function maquinaDeEscrever(elemento, texto) {
  const passo = Math.max(1, Math.ceil(texto.length / 90));
  let i = 0;
  const timer = setInterval(() => {
    i += passo;
    elemento.textContent = texto.slice(0, i);
    registro.scrollTop = registro.scrollHeight;
    if (i >= texto.length) clearInterval(timer);
  }, 22);
}

const escapar = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function rotulo(nome, hora) {
  return `<div class="rotulo"><span>${nome}</span><span>${escapar(hora || "")}</span></div>`;
}

/* ---------------- telemetria ---------------- */
const historico = { cpu: [], gpu: [] };
const PONTOS = 60; // 60 × 1,5 s = 90 s

function medidor(id, valor, quente = 999, critico = 999) {
  const el = $(id);
  const v = Math.max(0, Math.min(100, valor));
  el.style.setProperty("--v", v.toFixed(1));
  el.querySelector("b").textContent = Math.round(valor);
  el.classList.toggle("quente", valor >= quente && valor < critico);
  el.classList.toggle("critico", valor >= critico);
}

function barra(id, usado, total) {
  const el = $(id);
  el.style.setProperty("--v", total ? ((usado / total) * 100).toFixed(1) : 0);
  el.querySelector("em").textContent = `${usado.toFixed(1)} / ${total.toFixed(1)} GB`;
}

let ultimaTelemetria = null;
function atualizarTelemetria(t) {
  ultimaTelemetria = t;
  window.jarvisTelemetria = t; // o holograma 3D mostra os medidores
  medidor("m-cpu", t.cpu, 80, 95);
  barra("b-ram", t.ram_usada, t.ram_total);
  historico.cpu.push(t.cpu);
  if (t.gpu) {
    medidor("m-gpu", t.gpu.uso, 85, 97);
    medidor("m-temp", t.gpu.temp, 75, 85);
    barra("b-vram", t.gpu.vram_usada, t.gpu.vram_total);
    $("gpu-nome").textContent = t.gpu.nome;
    historico.gpu.push(t.gpu.uso);
  }
  for (const k of ["cpu", "gpu"]) while (historico[k].length > PONTOS) historico[k].shift();
  desenharHistorico();
}

const canvasHist = $("historico");
function desenharHistorico() {
  const dpr = window.devicePixelRatio || 1;
  const w = canvasHist.clientWidth, h = canvasHist.clientHeight;
  if (!w || !h) return;
  canvasHist.width = w * dpr; canvasHist.height = h * dpr;
  const c = canvasHist.getContext("2d");
  c.scale(dpr, dpr);
  c.strokeStyle = "rgba(79,216,255,0.08)";
  c.lineWidth = 1;
  for (const p of [0.25, 0.5, 0.75]) {
    c.beginPath(); c.moveTo(0, h * p + 0.5); c.lineTo(w, h * p + 0.5); c.stroke();
  }
  const linha = (dados, cor, preencher) => {
    if (dados.length < 2) return;
    const x = (i) => w - (dados.length - 1 - i) * (w / (PONTOS - 1));
    const y = (v) => h - 2 - (Math.min(100, v) / 100) * (h - 4);
    c.beginPath();
    dados.forEach((v, i) => (i ? c.lineTo(x(i), y(v)) : c.moveTo(x(i), y(v))));
    c.strokeStyle = cor; c.lineWidth = 1.6; c.lineJoin = "round"; c.stroke();
    if (preencher) {
      c.lineTo(x(dados.length - 1), h); c.lineTo(x(0), h); c.closePath();
      const g = c.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0, "rgba(79,216,255,0.22)"); g.addColorStop(1, "rgba(79,216,255,0)");
      c.fillStyle = g; c.fill();
    }
  };
  linha(historico.cpu, "#4fd8ff", true);
  linha(historico.gpu, "#ffb547", false);
}
window.addEventListener("resize", desenharHistorico);

/* ---------------- eventos do Python ---------------- */
function tratar(evento) {
  switch (evento.tipo) {
    case "estado":
      mudarEstado(evento);
      break;
    case "usuario":
      ["diagnostico", "relatorio", "blueprint", "scan", "projetos"].forEach((id) => $(id)?.remove());
      window.jarvisCenas?.fechar();
      adicionar("usuario", rotulo("Você", evento.hora) + `<div class="texto">${escapar(evento.texto)}</div>`);
      $("legenda").textContent = `“${evento.texto}”`;
      break;
    case "resposta":
      adicionar("resposta", rotulo("Jarvis", evento.hora) + '<div class="texto"></div>', evento.texto);
      $("legenda").textContent = evento.texto;
      break;
    case "ferramenta": {
      const args = Object.entries(evento.argumentos || {}).map(([k, v]) => `${k}=${v}`).join(", ");
      adicionar("ferramenta", `⚙ ${escapar(evento.nome)}(${escapar(args)})<br><span>→ ${escapar(evento.resultado)}</span>`);
      if (evento.nome === "modo_holograma" && window.jarvisHolograma) {
        const pedido = (evento.argumentos || {}).ligar;
        window.jarvisHolograma.definir(pedido === undefined ? !window.jarvisHolograma.ligado() : pedido === true || pedido === "true");
      }
      if (evento.nome === "holograma_com_a_mao" && window.jarvisHolograma) {
        const pedido = (evento.argumentos || {}).ligar;
        if (pedido === true || pedido === "true") window.jarvisHolograma.definir(true);
      }
      break;
    }
    case "diagnostico":
      mostrarDiagnostico(evento);
      break;
    case "relatorio":
      mostrarRelatorio(evento.cartoes || []);
      break;
    case "mao":
      atualizarMao(evento);
      break;
    case "scan":
      mostrarScan(evento);
      break;
    case "atualizacao":
      mostrarAtualizacao(evento);
      break;
    case "timers":
      mostrarTimers(evento.lista || []);
      break;
    case "blueprint":
      mostrarBlueprint(evento);
      break;
    case "globo":
    case "pc3d":
      window.jarvisCenas?.mostrar(evento.tipo, evento);
      break;
    case "projetos":
      mostrarProjetos(evento);
      break;
    case "persona":
      document.querySelector(".marca h1, header h1").textContent = evento.titulo;
      document.title = evento.titulo;
      document.body.dataset.persona = evento.titulo.startsWith("F") ? "friday" : "jarvis";
      break;
    case "coach":
      adicionar("coach", rotulo("Coach LoL", evento.hora) + `<div class="texto">${escapar(evento.texto)}</div>`);
      break;
    case "aviso":
      adicionar("aviso", `⚠ ${escapar(evento.texto)}`);
      break;
    case "nivel":
      estado.nivelAlvo = evento.valor;
      estado.ultimoNivelMic = performance.now();
      break;
    case "fala":
      estado.fala = { valores: evento.envelope, passo: evento.passo, inicio: performance.now() };
      break;
    case "telemetria":
      atualizarTelemetria(evento);
      break;
    case "chegada":
      sequenciaDeChegada();
      break;
  }
}

/* ---------------- "estou em casa": sequência de inicialização ---------------- */
function sequenciaDeChegada() {
  if (document.getElementById("chegada")) return;
  const t = ultimaTelemetria || {};
  const linhas = [
    "INICIANDO PROTOCOLO DE CHEGADA",
    `REATOR ............ ${t.cpu != null ? "ONLINE" : "100%"}`,
    `PROCESSADOR ....... ${t.cpu != null ? Math.round(t.cpu) + "%" : "OK"}`,
    `PLACA DE VÍDEO .... ${t.gpu ? Math.round(t.gpu.temp) + " °C" : "OK"}`,
    "CASA .............. CONECTADA",
    "TODOS OS SISTEMAS ONLINE",
  ];
  const tela = document.createElement("div");
  tela.id = "chegada";
  tela.setAttribute("aria-hidden", "true");
  tela.innerHTML = `<div class="chegada-anel"></div><pre class="chegada-texto"></pre>
    <div class="chegada-titulo">BEM-VINDO DE VOLTA</div>`;
  document.body.appendChild(tela);
  const pre = tela.querySelector(".chegada-texto");
  const rapido = matchMedia("(prefers-reduced-motion: reduce)").matches;
  linhas.forEach((linha, i) => setTimeout(() => { pre.textContent += linha + "\n"; }, rapido ? 0 : 250 + i * 330));
  setTimeout(() => tela.classList.add("pronto"), rapido ? 0 : 250 + linhas.length * 330);
  setTimeout(() => tela.classList.add("saindo"), rapido ? 2500 : 4600);
  setTimeout(() => tela.remove(), rapido ? 2800 : 5400);
}

/* ---------------- diagnóstico completo: varredura animada ---------------- */
const NOMES_ESTADO = { ok: "NOMINAL", atencao: "ATENÇÃO", falha: "FALHA" };
let fecharDiagnostico = null;
function mostrarDiagnostico(evento) {
  let painel = $("diagnostico");
  if (evento.fase === "inicio" || !painel) {
    painel?.remove();
    $("relatorio")?.remove();
    painel = document.createElement("section");
    painel.id = "diagnostico";
    painel.className = "painel-holo";
    painel.setAttribute("aria-live", "polite");
    painel.innerHTML = `<h2>${escapar(evento.titulo || "Diagnóstico dos sistemas")}</h2><div class="varredura"></div><ol class="itens-diag"></ol><p class="resumo-diag">Varrendo...</p>`;
    document.body.appendChild(painel);
    clearTimeout(fecharDiagnostico);
  }
  if (evento.fase === "item" && evento.item) {
    const i = evento.item;
    const li = document.createElement("li");
    li.className = `diag-${i.estado}`;
    const valor = typeof i.valor === "number" ? Math.max(4, Math.min(100, i.valor)) : 100;
    li.innerHTML = `<span class="diag-nome">${escapar(i.nome)}</span><span class="diag-estado">${NOMES_ESTADO[i.estado] || i.estado}</span>
      <div class="barra-diag"><i style="--v:${valor}%"></i></div><small>${escapar(i.detalhe)}</small>`;
    painel.querySelector(".itens-diag").appendChild(li);
  }
  if (evento.fase === "fim") {
    painel.querySelector(".resumo-diag").textContent = evento.resumo || "";
    painel.classList.add("concluido");
    fecharDiagnostico = setTimeout(() => painel.remove(), 14000);
    painel.addEventListener("click", () => painel.remove());
  }
}

/* ---------------- relatório: cartões holográficos ---------------- */
function mostrarRelatorio(cartoes) {
  $("relatorio")?.remove();
  $("diagnostico")?.remove();
  if (!cartoes.length) return;
  const painel = document.createElement("section");
  painel.id = "relatorio";
  painel.className = "painel-holo largo";
  painel.innerHTML = `<h2>Relatório · Stark Industries</h2><div class="cartoes"></div><button type="button" class="fechar-holo">Fechar</button>`;
  cartoes.forEach((c, n) => {
    const cartao = document.createElement("article");
    cartao.className = "cartao-holo";
    cartao.style.animationDelay = `${n * 0.18}s`;
    cartao.innerHTML = `<h3>${escapar(c.titulo)}</h3>` + c.linhas.map((l) => `<p>${escapar(l)}</p>`).join("");
    painel.querySelector(".cartoes").appendChild(cartao);
  });
  document.body.appendChild(painel);
  painel.querySelector(".fechar-holo").addEventListener("click", () => painel.remove());
  setTimeout(() => painel.remove(), 45000);
}

/* ---------------- status dos projetos (GitHub) ---------------- */
const CI_TEXTO = { ok: "CI passando", falhou: "CI falhou", rodando: "CI rodando", "": "sem CI" };
function mostrarProjetos(evento) {
  ["projetos", "relatorio", "diagnostico", "blueprint", "scan"].forEach((id) => $(id)?.remove());
  window.jarvisCenas?.fechar();
  const lista = evento.projetos || [];
  const painel = document.createElement("section");
  painel.id = "projetos";
  painel.className = "painel-holo largo";
  painel.innerHTML = `<h2>Projetos · github.com/${escapar(evento.usuario || "")}</h2><div class="cartoes"></div>
    <button type="button" class="fechar-holo">Fechar</button>`;
  lista.forEach((p, n) => {
    const cartao = document.createElement("article");
    cartao.className = `cartao-holo projeto ci-${p.erro ? "erro" : p.ci || "nenhum"}`;
    cartao.style.animationDelay = `${n * 0.18}s`;
    cartao.innerHTML = p.erro
      ? `<h3>${escapar(p.nome)}</h3><p>${escapar(p.erro)}</p>`
      : `<h3><i class="luz-ci" aria-hidden="true"></i>${escapar(p.nome)}${p.versao ? ` <small>${escapar(p.versao)}</small>` : ""}</h3>
         <p class="ci">${escapar(CI_TEXTO[p.ci] || p.ci)}${p.ci_nome ? ` · ${escapar(p.ci_nome)}` : ""}</p>
         <p>“${escapar(p.commit)}”</p>
         <p class="meta">${escapar(p.quando)}${p.linguagem ? ` · ${escapar(p.linguagem)}` : ""} · ★ ${escapar(p.estrelas)}</p>`;
    painel.querySelector(".cartoes").appendChild(cartao);
  });
  document.body.appendChild(painel);
  painel.querySelector(".fechar-holo").addEventListener("click", () => painel.remove());
  setTimeout(() => painel.remove(), 45000);
}

/* ---------------- timers holográficos ---------------- */
let timersAtivos = [];
let laçoTimers = null;
function mostrarTimers(lista) {
  timersAtivos = lista;
  let caixa = $("timers");
  if (!lista.length) {
    caixa?.remove();
    clearInterval(laçoTimers);
    laçoTimers = null;
    return;
  }
  if (!caixa) {
    caixa = document.createElement("div");
    caixa.id = "timers";
    caixa.setAttribute("aria-live", "off");
    document.querySelector(".centro").appendChild(caixa);
  }
  desenharTimers();
  if (!laçoTimers) laçoTimers = setInterval(desenharTimers, 250);
}
function desenharTimers() {
  const caixa = $("timers");
  if (!caixa) return;
  const agora = Date.now() / 1000;
  caixa.innerHTML = timersAtivos.map((t) => {
    const falta = Math.max(0, t.fim - agora);
    const fracao = t.total ? falta / t.total : 0;
    const m = Math.floor(falta / 60), s = Math.floor(falta % 60);
    const perto = falta <= 10 ? " perto" : "";
    return `<div class="timer${perto}" style="--p:${(fracao * 100).toFixed(1)}">
      <div class="timer-anel"><span>${m}:${String(s).padStart(2, "0")}</span></div><small>${escapar(t.nome)}</small></div>`;
  }).join("");
}

/* ---------------- versão nova do Jarvis ---------------- */
function mostrarAtualizacao(evento) {
  $("atualizacao")?.remove();
  const aviso = document.createElement("section");
  aviso.id = "atualizacao";
  aviso.setAttribute("role", "alertdialog");
  aviso.setAttribute("aria-label", `Versão ${evento.versao} disponível`);
  const itens = (evento.novidades || []).map((n) => `<li>${escapar(n)}</li>`).join("");
  aviso.innerHTML = `<h2>Atualização disponível <b>v${escapar(evento.versao)}</b></h2>
    ${itens ? `<ul>${itens}</ul>` : ""}
    <div class="botoes"><button type="button" data-r="sim">Atualizar agora</button>
    <button type="button" data-r="não" class="secundario">Depois</button></div>`;
  aviso.querySelectorAll("button").forEach((botao) => botao.addEventListener("click", async () => {
    aviso.querySelectorAll("button").forEach((b) => (b.disabled = true));
    try {
      await fetch("/comando", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texto: botao.dataset.r }) });
    } catch { /* o aviso some de qualquer jeito */ }
    aviso.remove();
  }));
  document.body.appendChild(aviso);
  setTimeout(() => aviso.remove(), 120000);
}

/* ---------------- scanner de objetos pela webcam ---------------- */
function mostrarScan(evento) {
  let painel = $("scan");
  if (evento.fase === "inicio") {
    painel?.remove();
    ["relatorio", "diagnostico", "blueprint"].forEach((id) => $(id)?.remove());
    painel = document.createElement("section");
    painel.id = "scan";
    painel.className = "painel-holo";
    painel.innerHTML = `<h2></h2><div class="scan-foto"><img alt="Imagem da webcam sendo escaneada">
      <i class="scan-linha"></i><b class="canto c1"></b><b class="canto c2"></b><b class="canto c3"></b><b class="canto c4"></b></div>
      <p class="resumo-diag">Analisando o objeto...</p>`;
    painel.querySelector("h2").textContent = evento.titulo || "Escaneando";
    painel.querySelector("img").src = evento.imagem;
    document.body.appendChild(painel);
    return;
  }
  if (!painel) return;
  painel.classList.add("concluido");
  painel.querySelector("h2").textContent = evento.titulo || "Escaneamento concluído";
  painel.querySelector(".resumo-diag").textContent = evento.texto || "";
  painel.addEventListener("click", () => painel.remove());
  setTimeout(() => painel.remove(), evento.titulo ? 35000 : 20000);
}

/* ---------------- blueprint do PC montado ---------------- */
const moeda = (v) => "R$ " + Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const POSICOES_PECA = {
  "gabinete": [36, 72], "placa-mãe": [50, 46], "processador": [50, 34], "memória": [64, 34],
  "placa de vídeo": [50, 62], "armazenamento": [38, 52], "fonte": [50, 80],
};
function mostrarBlueprint(evento) {
  ["blueprint", "relatorio", "diagnostico", "scan"].forEach((id) => $(id)?.remove());
  const painel = document.createElement("section");
  painel.id = "blueprint";
  painel.className = "painel-holo largo";
  const pecas = evento.pecas || [];
  const lados = pecas.map((p, n) => ({ ...p, lado: n % 2 ? "dir" : "esq", ordem: Math.floor(n / 2) }));
  const linhas = lados.map((p) => {
    const [x, y] = POSICOES_PECA[p.peca] || [50, 50];
    const lx = p.lado === "esq" ? 30 : 70;
    const ly = 14 + p.ordem * 22;
    return `<line x1="${x}" y1="${y}" x2="${lx}" y2="${ly}" class="bp-linha"/>`;
  }).join("");
  const pontos = lados.map((p) => {
    const [x, y] = POSICOES_PECA[p.peca] || [50, 50];
    return `<i class="bp-ponto" style="left:${x}%;top:${y}%"></i>`;
  }).join("");
  const rotulos = lados.map((p) => {
    const ly = 14 + p.ordem * 22;
    return `<div class="bp-rotulo ${p.lado}" style="top:${ly}%"><small>${escapar(p.peca)}</small>
      <span>${escapar(p.nome)}</span><b>${moeda(p.preco)}</b></div>`;
  }).join("");
  painel.innerHTML = `<h2>Blueprint · PC ${evento.uso === "trabalho" ? "de trabalho" : "gamer"}</h2>
    <div class="bp-area">
      <svg class="bp-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <rect x="36" y="18" width="28" height="70" class="bp-gabinete"/>
        <rect x="40" y="26" width="20" height="30" class="bp-placa"/>
        <rect x="45" y="30" width="10" height="8" class="bp-cpu"/>
        <rect x="41" y="58" width="18" height="7" class="bp-gpu"/>
        <rect x="40" y="75" width="20" height="9" class="bp-fonte"/>
        ${linhas}
      </svg>${pontos}${rotulos}
    </div>
    <p class="resumo-diag">Total ${moeda(evento.total)} · limite ${moeda(evento.limite)}</p>
    <button type="button" class="fechar-holo">Fechar</button>`;
  document.body.appendChild(painel);
  painel.querySelector(".fechar-holo").addEventListener("click", () => painel.remove());
  setTimeout(() => painel.remove(), 60000);
}

/* ---------------- holograma com a mão: cursor ---------------- */
function atualizarMao(evento) {
  window.jarvisMao = { ...evento, quando: performance.now() };
  let cursor = $("cursor-mao");
  if (evento.pose === "fora" || evento.x === undefined) {
    cursor?.remove();
    return;
  }
  if (!cursor) {
    cursor = document.createElement("div");
    cursor.id = "cursor-mao";
    cursor.setAttribute("aria-hidden", "true");
    document.querySelector(".centro").appendChild(cursor);
  }
  cursor.style.left = `${evento.x * 100}%`;
  cursor.style.top = `${evento.y * 100}%`;
  cursor.dataset.pose = evento.pose;
}

function conectar() {
  const fonte = new EventSource("/eventos");
  fonte.onopen = () => {
    document.body.classList.remove("desconectado");
    limparRegistro(); // o servidor reenvia a conversa toda ao conectar
  };
  fonte.onmessage = (m) => {
    try { tratar(JSON.parse(m.data)); } catch (e) { console.error(e); }
  };
  fonte.onerror = () => {
    document.body.classList.add("desconectado");
    $("pilula-texto").textContent = "Reconectando";
  };
}
conectar();

/* ---------------- comando digitado ---------------- */
$("form-comando").addEventListener("submit", async (e) => {
  e.preventDefault();
  const campo = $("comando");
  const texto = campo.value.trim();
  if (!texto) return;
  campo.value = "";
  try {
    await fetch("/comando", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ texto }) });
  } catch {
    adicionar("aviso", "⚠ Não consegui enviar o comando.");
  }
});

/* ---------------- conectar o celular (só no PC) ---------------- */
const DEMO = !!window.JARVIS_DEMO; // versão de demonstração no site (demo-web.js): sem PC por trás
const noPC = ["127.0.0.1", "localhost"].includes(location.hostname);
if (noPC) {
  const TEXTOS_QR = {
    casa: "Com o celular <strong>no mesmo Wi-Fi</strong> do PC, abra a câmera e aponte pro código.",
    fora: "Funciona <strong>em qualquer lugar</strong>, com o app do Tailscale ligado no celular. " +
          "Depois de abrir, instale na tela inicial para receber os avisos.",
  };
  const mostrarQR = (tipo) => {
    $("qr-celular").src = "/celular/qr.png?" + (tipo === "fora" ? "fora=1&" : "") + Date.now();
    $("texto-qr").innerHTML = TEXTOS_QR[tipo];
    document.querySelectorAll("#abas-qr button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.qr === tipo)));
  };
  fetch("/celular").then((r) => r.json()).then((info) => {
    if (!info.ativo) return;
    $("btn-celular").hidden = false;
    $("abas-qr").hidden = !info.fora;
    document.querySelectorAll("#abas-qr button").forEach((b) => b.addEventListener("click", () => mostrarQR(b.dataset.qr)));
    $("btn-celular").addEventListener("click", () => {
      mostrarQR(info.fora ? "fora" : "casa");
      $("modal-celular").hidden = false;
    });
  }).catch(() => {});
  prepararMicrofones();
  $("fechar-celular").addEventListener("click", () => ($("modal-celular").hidden = true));
  $("modal-celular").addEventListener("click", (e) => { if (e.target.id === "modal-celular") e.currentTarget.hidden = true; });
} else {
  $("btn-falar").title = "Fazer o Jarvis ouvir pelo microfone do PC";
  $("comando").placeholder = "Digite ou dite";
  prepararApp();
}

/* ---------------- escolher o microfone (só no PC) ---------------- */
function prepararMicrofones() {
  const modal = $("modal-mic"), lista = $("lista-mic");
  async function mostrar() {
    modal.hidden = false;
    lista.innerHTML = '<li class="modal-dica">Procurando microfones...</li>';
    try {
      const dados = await (await fetch("/microfones")).json();
      if (!dados.microfones.length) {
        lista.innerHTML = '<li class="modal-dica">Nenhum microfone encontrado.</li>';
        return;
      }
      lista.innerHTML = "";
      for (const m of dados.microfones) {
        const item = document.createElement("li");
        const botao = document.createElement("button");
        botao.type = "button";
        botao.setAttribute("aria-current", String(m.em_uso));
        botao.innerHTML = `<span>${escapar(m.nome)}</span>${m.em_uso ? "<small>EM USO</small>" : ""}`;
        botao.addEventListener("click", async () => {
          modal.hidden = true;
          await fetch("/comando", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ texto: `usa o microfone ${m.numero}` }) });
        });
        item.appendChild(botao);
        lista.appendChild(item);
      }
    } catch {
      lista.innerHTML = '<li class="modal-dica">Não consegui listar os microfones.</li>';
    }
  }
  $("btn-mic").hidden = false;
  $("btn-mic").addEventListener("click", mostrar);
  $("fechar-mic").addEventListener("click", () => (modal.hidden = true));
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.hidden = true; });
}

/* ---------------- app no celular: instalar e receber avisos ---------------- */
function base64ParaBytes(texto) {
  const b64 = (texto + "=".repeat((4 - (texto.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  return Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
}

async function ativarAvisos() {
  const instalado = matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  const iPhone = /iPhone|iPad/.test(navigator.userAgent);
  if (iPhone && !instalado) {
    adicionar("aviso", "No iPhone, primeiro toque em Compartilhar → “Adicionar à Tela de Início” e abra o Jarvis por lá.");
    return;
  }
  try {
    if ((await Notification.requestPermission()) !== "granted") {
      adicionar("aviso", "Sem permissão de notificação: libere nas configurações do navegador.");
      return;
    }
    const registro = await navigator.serviceWorker.ready;
    const { chave } = await (await fetch("/push/chave")).json();
    const inscricao = await registro.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: base64ParaBytes(chave) });
    const r = await fetch("/push/inscrever", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(inscricao) });
    if (!r.ok) throw new Error("o PC recusou");
    $("btn-avisos").classList.add("ativo");
    adicionar("aviso", "Avisos ligados: lembretes e alertas do PC chegam neste celular, mesmo com o app fechado.");
  } catch (erro) {
    adicionar("aviso", "Não consegui ligar os avisos: " + erro.message);
  }
}

function prepararApp() {
  // App instalável e notificações só existem em conexão segura (o endereço HTTPS do Tailscale)
  if (DEMO || !window.isSecureContext || !("serviceWorker" in navigator)) return;
  navigator.serviceWorker.register("/sw.js").catch(() => {});
  if (!("PushManager" in window) && !/iPhone|iPad/.test(navigator.userAgent)) return;
  $("btn-avisos").hidden = false;
  if ("Notification" in window && Notification.permission === "granted") $("btn-avisos").classList.add("ativo");
  $("btn-avisos").addEventListener("click", ativarAvisos);
}

/* ---------------- falar pelo celular: grava aqui e o PC transcreve ---------------- */
const NO_CELULAR = !noPC;
const PODE_GRAVAR = !DEMO && NO_CELULAR && window.isSecureContext && !!navigator.mediaDevices?.getUserMedia && "MediaRecorder" in window;
let gravador = null;
let limiteGravacao = null;

async function comecarGravacao() {
  let fluxo;
  try {
    fluxo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch {
    adicionar("aviso", "Sem acesso ao microfone do celular: libere nas permissões do navegador.");
    return;
  }
  const pedacos = [];
  gravador = new MediaRecorder(fluxo);
  gravador.addEventListener("dataavailable", (e) => e.data.size && pedacos.push(e.data));
  gravador.addEventListener("stop", async () => {
    fluxo.getTracks().forEach((t) => t.stop());
    document.body.classList.remove("gravando");
    clearTimeout(limiteGravacao);
    gravador = null;
    const audio = new Blob(pedacos, { type: pedacos[0]?.type || "audio/webm" });
    if (audio.size < 2000) return adicionar("aviso", "Áudio curto demais. Toque, fale e toque de novo.");
    try {
      const r = await fetch("/audio", { method: "POST", headers: { "Content-Type": audio.type }, body: audio });
      if (r.status === 503) adicionar("aviso", "O Jarvis do PC está no modo texto: abra o modo voz para falar pelo celular.");
      else if (!r.ok) throw new Error(r.status);
    } catch {
      adicionar("aviso", "⚠ Não consegui mandar o áudio para o PC.");
    }
  });
  gravador.start();
  document.body.classList.add("gravando");
  limiteGravacao = setTimeout(() => gravador?.state === "recording" && gravador.stop(), 20000);
}

if (PODE_GRAVAR) {
  $("btn-falar").title = "Toque, fale e toque de novo para enviar";
  $("btn-falar").setAttribute("aria-label", "Gravar um comando de voz");
}

$("btn-falar").addEventListener("click", () => {
  if (PODE_GRAVAR) {
    if (gravador?.state === "recording") gravador.stop();
    else comecarGravacao();
    return;
  }
  fetch("/ativar", { method: "POST" }).catch(() => adicionar("aviso", "⚠ Não consegui ativar o microfone."));
});

document.addEventListener("keydown", (e) => {
  if (e.key === "F11") {
    e.preventDefault();
    if (window.pywebview?.api?.tela_cheia) window.pywebview.api.tela_cheia();
    else if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
    else document.exitFullscreen?.();
  } else if (e.key === "/" && document.activeElement !== $("comando")) {
    e.preventDefault();
    $("comando").focus();
  }
});

/* =========================================================
   Reator
   ========================================================= */
const reator = $("reator");
const ctx = reator.getContext("2d");
const reduzirMovimento = matchMedia("(prefers-reduced-motion: reduce)").matches;

function ajustarReator() {
  const dpr = window.devicePixelRatio || 1;
  reator.width = reator.clientWidth * dpr;
  reator.height = reator.clientHeight * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
window.addEventListener("resize", ajustarReator);
ajustarReator();

const rgba = (a) => `rgba(${estado.cor[0]},${estado.cor[1]},${estado.cor[2]},${a})`;
const ruido = (i, t) => 0.5 + 0.5 * Math.sin(i * 12.9898 + t * 3.1) * Math.cos(i * 4.1414 - t * 2.3);

function nivelDaFala(agora) {
  const f = estado.fala;
  if (!f) return null;
  const i = Math.floor((agora - f.inicio) / 1000 / f.passo);
  if (i >= f.valores.length) { estado.fala = null; return 0; }
  return f.valores[Math.max(0, i)];
}

function arco(r, a0, a1, largura, alfa) {
  ctx.beginPath();
  ctx.arc(0, 0, r, a0, a1);
  ctx.lineWidth = largura;
  ctx.strokeStyle = rgba(alfa);
  ctx.stroke();
}

function desenhar(agora) {
  const t = reduzirMovimento ? 0 : agora / 1000;
  const w = reator.clientWidth, h = reator.clientHeight;
  const R = Math.min(w, h) * 0.45;

  // cor muda suavemente entre estados
  const alvo = corDoEstado(document.body.dataset.estado);
  estado.cor = estado.cor.map((c, i) => c + (alvo[i] - c) * 0.08);

  // nível: fala > microfone > respiração
  let alvoNivel = 0;
  const falaAgora = estado.fala ? nivelDaFala(agora) : null; // inclui avisos do coach
  if (falaAgora !== null) alvoNivel = falaAgora;
  else if (estado.atual === "ouvindo" && agora - estado.ultimoNivelMic < 400) alvoNivel = estado.nivelAlvo;
  estado.nivel += (alvoNivel - estado.nivel) * (alvoNivel > estado.nivel ? 0.45 : 0.12);
  const n = estado.nivel;

  const ocupado = estado.atual === "pensando" || estado.atual === "transcrevendo";
  const velocidade = ocupado ? 4 : estado.atual === "iniciando" ? 2 : 1;
  const respiracao = 0.5 + 0.5 * Math.sin(t * 1.4);
  const energia = estado.atual === "aguardando" ? 0.35 + respiracao * 0.1
    : ocupado ? 0.6 + 0.15 * Math.sin(t * 6)
    : estado.atual === "iniciando" ? 0.3 + 0.2 * Math.abs(Math.sin(t * 3))
    : 0.45 + n * 0.55;

  estado.energia = energia;
  ctx.clearRect(0, 0, w, h);
  if (document.body.classList.contains("modo-3d")) { // o holograma desenha no lugar
    requestAnimationFrame(desenhar);
    return;
  }
  ctx.save();
  ctx.translate(w / 2, h / 2);
  ctx.globalCompositeOperation = "lighter";

  // halo
  const halo = ctx.createRadialGradient(0, 0, R * 0.1, 0, 0, R * 1.15);
  halo.addColorStop(0, rgba(0.16 * energia + 0.05));
  halo.addColorStop(0.5, rgba(0.05 * energia));
  halo.addColorStop(1, rgba(0));
  ctx.fillStyle = halo;
  ctx.beginPath(); ctx.arc(0, 0, R * 1.15, 0, Math.PI * 2); ctx.fill();

  // 1) régua externa
  ctx.save();
  ctx.rotate(t * 0.04 * velocidade);
  for (let i = 0; i < 180; i++) {
    const a = (i / 180) * Math.PI * 2;
    const longo = i % 15 === 0;
    const r0 = R * (longo ? 0.95 : 0.975);
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * r0, Math.sin(a) * r0);
    ctx.lineTo(Math.cos(a) * R, Math.sin(a) * R);
    ctx.lineWidth = longo ? 2 : 1;
    ctx.strokeStyle = rgba(longo ? 0.55 : 0.25);
    ctx.stroke();
  }
  ctx.restore();

  // 2) arcos que giram ao contrário
  ctx.save();
  ctx.rotate(-t * 0.15 * velocidade);
  for (let i = 0; i < 3; i++) {
    const a = (i / 3) * Math.PI * 2;
    arco(R * 0.9, a, a + 1.25, 2, 0.6);
    arco(R * 0.885, a + 1.4, a + 1.55, 6, 0.5);
  }
  ctx.restore();

  // 3) anel segmentado com varredura
  const segs = 60;
  const varredura = (t * 0.9 * velocidade) % (Math.PI * 2);
  for (let i = 0; i < segs; i++) {
    const a0 = (i / segs) * Math.PI * 2;
    const a1 = a0 + (Math.PI * 2) / segs * 0.7;
    let dist = Math.abs(((a0 - varredura + Math.PI * 3) % (Math.PI * 2)) - Math.PI);
    const brilho = Math.max(0, 1 - dist / 0.9);
    arco(R * 0.8, a0, a1, R * 0.035, 0.12 + brilho * 0.5 * energia);
  }

  // 4) barras de áudio
  const barras = 128;
  const base = R * 0.62;
  for (let i = 0; i < barras; i++) {
    const a = (i / barras) * Math.PI * 2 - Math.PI / 2;
    const parado = 0.04 + 0.03 * Math.sin(i * 0.4 + t * 2);
    const v = Math.max(parado, n * (0.35 + 0.65 * ruido(i, t)));
    const len = R * 0.018 + v * R * 0.13;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * base, Math.sin(a) * base);
    ctx.lineTo(Math.cos(a) * (base + len), Math.sin(a) * (base + len));
    ctx.lineWidth = 2;
    ctx.strokeStyle = rgba(0.35 + v * 0.6);
    ctx.stroke();
  }

  // 5) anéis internos
  arco(R * 0.56, 0, Math.PI * 2, 1, 0.35);
  ctx.save();
  ctx.rotate(t * (ocupado ? 2.4 : 0.5));
  arco(R * 0.5, 0, Math.PI * 0.7, 3, 0.75);
  arco(R * 0.5, Math.PI, Math.PI * 1.7, 3, 0.75);
  ctx.restore();
  ctx.save();
  ctx.rotate(-t * (ocupado ? 1.6 : 0.3));
  arco(R * 0.455, 0.3, 1.2, 1.5, 0.5);
  arco(R * 0.455, 2.4, 3.6, 1.5, 0.5);
  arco(R * 0.455, 4.5, 5.6, 1.5, 0.5);
  ctx.restore();

  // 6) bobinas ao redor do núcleo
  const bobinas = 10;
  for (let i = 0; i < bobinas; i++) {
    const a = (i / bobinas) * Math.PI * 2 + t * 0.1;
    const larg = (Math.PI * 2) / bobinas * 0.62;
    ctx.beginPath();
    ctx.arc(0, 0, R * 0.4, a, a + larg);
    ctx.arc(0, 0, R * 0.28, a + larg, a, true);
    ctx.closePath();
    ctx.fillStyle = rgba(0.1 + energia * 0.28);
    ctx.fill();
    ctx.lineWidth = 1;
    ctx.strokeStyle = rgba(0.45 + energia * 0.3);
    ctx.stroke();
  }

  // 7) núcleo
  const raioNucleo = R * (0.22 + n * 0.035);
  const nucleo = ctx.createRadialGradient(0, 0, 0, 0, 0, raioNucleo * 1.5);
  nucleo.addColorStop(0, `rgba(255,255,255,${0.75 + energia * 0.25})`);
  nucleo.addColorStop(0.25, rgba(0.85));
  nucleo.addColorStop(0.6, rgba(0.25 * energia + 0.1));
  nucleo.addColorStop(1, rgba(0));
  ctx.fillStyle = nucleo;
  ctx.beginPath(); ctx.arc(0, 0, raioNucleo * 1.5, 0, Math.PI * 2); ctx.fill();
  arco(raioNucleo * 0.78, 0, Math.PI * 2, 2, 0.8);

  ctx.restore();
  requestAnimationFrame(desenhar);
}
requestAnimationFrame(desenhar);
