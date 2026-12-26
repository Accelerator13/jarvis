/* =========================================================
   J.A.R.V.I.S. · versão de demonstração no navegador
   Carregado ANTES do app.js só na página do site (accelerator13.github.io/jarvis/demo/).
   Não tem IA nem PC por trás: este arquivo faz o papel do servidor Python, trocando o
   EventSource e o fetch por uma simulação. O clima (Open-Meteo) e o GitHub são de verdade.
   ========================================================= */
(() => {
  "use strict";
  window.JARVIS_DEMO = true;

  /* ---------- o "servidor": eventos para o app.js ---------- */
  let fonte = null;
  const fila = [];
  const hora = () => new Date().toTimeString().slice(0, 8);
  function emitir(evento) {
    const e = { hora: hora(), ...evento };
    if (!fonte || !fonte.onmessage) return void fila.push(e);
    fonte.onmessage({ data: JSON.stringify(e) });
  }
  window.EventSource = class {
    constructor() {
      fonte = this;
      setTimeout(() => {
        this.onopen?.();
        fila.splice(0).forEach(emitir);
      }, 30);
    }
    close() {}
  };

  const fetchReal = window.fetch.bind(window);
  const json = (dados) => new Response(JSON.stringify(dados), { status: 200, headers: { "content-type": "application/json" } });
  window.fetch = (url, opcoes = {}) => {
    const caminho = typeof url === "string" ? url : url.url;
    if (caminho === "/comando") {
      try { pedir(JSON.parse(opcoes.body || "{}").texto || ""); } catch { /* corpo inválido */ }
      return Promise.resolve(json({ ok: true }));
    }
    if (caminho === "/ativar") {
      emitir({ tipo: "aviso", texto: "Na demonstração não tem microfone: digite um comando ou toque numa sugestão." });
      return Promise.resolve(json({ ok: true }));
    }
    if (caminho.startsWith("/")) return Promise.resolve(json({ ativo: false }));
    return fetchReal(url, opcoes);
  };

  const esperar = (ms) => new Promise((r) => setTimeout(r, ms));
  const estado = (e, texto) => emitir({ tipo: "estado", estado: e, texto: texto || { aguardando: "Digite um comando", pensando: "Pensando", falando: "Respondendo", iniciando: "Inicializando sistemas" }[e] });

  function envelope(segundos) {
    const valores = [], fase = Math.random() * 6;
    for (let t = 0; t < segundos; t += 0.03) {
      const silaba = Math.abs(Math.sin(t * 7.5 + fase)) ** 0.6, frase = 0.55 + 0.45 * Math.sin(t * 1.3 + fase);
      valores.push(+(silaba * frase * (t % 2.4 > 2.15 ? 0.15 : 1)).toFixed(3));
    }
    return valores;
  }
  async function falar(texto) {
    emitir({ tipo: "resposta", texto });
    estado("falando");
    const duracao = Math.min(9, Math.max(1.8, texto.length * 0.055));
    emitir({ tipo: "fala", envelope: envelope(duracao), passo: 0.03 });
    await esperar(duracao * 1000 + 250);
  }

  /* ---------- telemetria simulada (a placa esquenta quando o PC em 3D "abre o jogo") ---------- */
  const pc = { cpu: 14, gpu: 9, temp: 46, carga: 0 };
  setInterval(() => {
    const alvoGpu = 8 + pc.carga * 88, alvoTemp = 45 + pc.carga * 39;
    pc.gpu += (alvoGpu - pc.gpu) * 0.25 + (Math.random() - 0.5) * 3;
    pc.temp += (alvoTemp - pc.temp) * 0.15 + (Math.random() - 0.5) * 0.6;
    pc.cpu = Math.max(3, Math.min(99, 12 + pc.carga * 25 + (Math.random() - 0.5) * 8));
    emitir({ tipo: "telemetria", cpu: pc.cpu, ram_usada: 9.4 + pc.carga * 3, ram_total: 31.3, disco: 61, disco_total: 931,
      gpu: { nome: "RTX 3060", uso: Math.max(1, Math.min(99, pc.gpu)), temp: pc.temp, vram_usada: 2.1 + pc.carga * 7, vram_total: 12 } });
  }, 1000);

  /* ---------- dados de verdade (com reserva se não der) ---------- */
  const CIDADES = [
    { nome: "Uberlândia", pais: "BR", lat: -18.92, lon: -48.28, casa: true },
    { nome: "Nova York", pais: "US", lat: 40.71, lon: -74.0 },
    { nome: "Londres", pais: "GB", lat: 51.51, lon: -0.13 },
    { nome: "Tóquio", pais: "JP", lat: 35.68, lon: 139.69 },
  ];
  const CLIMA = { 0: "céu limpo", 1: "quase limpo", 2: "parcialmente nublado", 3: "nublado", 45: "neblina", 51: "garoa", 61: "chuva fraca",
    63: "chuva", 65: "chuva forte", 71: "neve fraca", 73: "neve", 80: "pancadas de chuva", 95: "tempestade" };
  async function clima() {
    try {
      const r = await fetchReal(`https://api.open-meteo.com/v1/forecast?latitude=${CIDADES.map((c) => c.lat)}&longitude=${CIDADES.map((c) => c.lon)}&current=temperature_2m,weather_code&timezone=auto&forecast_days=1`);
      const dados = [].concat(await r.json());
      return CIDADES.map((c, i) => {
        const atual = dados[i]?.current || {};
        const horaLocal = new Date(Date.now() + (dados[i]?.utc_offset_seconds || 0) * 1000).toISOString().slice(11, 16);
        return { ...c, casa: !!c.casa, temp: atual.temperature_2m == null ? null : Math.round(atual.temperature_2m), condicao: CLIMA[atual.weather_code] || "", hora: horaLocal };
      });
    } catch {
      return CIDADES.map((c, i) => ({ ...c, casa: !!c.casa, temp: [24, -2, 6, 3][i], condicao: ["céu limpo", "nublado", "chuva fraca", "nublado"][i], hora: "" }));
    }
  }
  const quando = (iso) => {
    const s = (Date.now() - new Date(iso)) / 1000;
    return s < 3600 ? `há ${Math.max(1, Math.round(s / 60))} min` : s < 86400 ? `há ${Math.round(s / 3600)} h` : `há ${Math.round(s / 86400)} dias`;
  };
  async function projetos() {
    const nomes = ["jarvis", "coach-lol", "jarvis-painel"];
    return Promise.all(nomes.map(async (nome) => {
      try {
        const api = (c) => fetchReal(`https://api.github.com/repos/Accelerator13/${nome}${c}`).then((r) => (r.ok ? r.json() : Promise.reject(r.status)));
        const [repo, commits, runs] = await Promise.all([api(""), api("/commits?per_page=1"), api("/actions/runs?per_page=3")]);
        const run = (runs.workflow_runs || [])[0];
        const ci = !run ? "" : run.status !== "completed" ? "rodando" : run.conclusion === "success" ? "ok" : "falhou";
        return { nome, ci, ci_nome: run?.name || "", commit: commits[0]?.commit.message.split("\n")[0].slice(0, 80) || "", quando: quando(commits[0]?.commit.committer.date),
          linguagem: repo.language || "", estrelas: repo.stargazers_count || 0, versao: "" };
      } catch {
        return { nome, erro: "sem resposta do GitHub agora" };
      }
    }));
  }

  /* ---------- os comandos que a demonstração entende ---------- */
  const normal = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/^(ok |ei |hey )?jarvis[,!. ]*/, "").replace(/[?!.]+$/, "").trim();
  const SUGESTOES = ["mostra o globo", "mostra o PC em 3D", "status dos projetos", "liga o holograma", "timer de 1 minuto", "aceita a partida", "o que você faz?"];
  let ocupado = Promise.resolve();
  function pedir(texto) {
    ocupado = ocupado.then(() => executar(texto)).catch(console.error);
  }
  async function ferramenta(nome, argumentos, resultado) {
    estado("pensando");
    await esperar(700);
    emitir({ tipo: "ferramenta", nome, argumentos, resultado: String(resultado) });
  }
  async function executar(textoOriginal) {
    const t = normal(textoOriginal);
    if (!t) return;
    emitir({ tipo: "usuario", texto: textoOriginal });
    if (/globo|terra|mundo|planeta/.test(t)) {
      await ferramenta("mostrar_globo", {}, "4 cidades");
      const cidades = await clima();
      emitir({ tipo: "globo", cidades });
      const [casa, ny] = cidades;
      await falar(`Globo na tela, senhor. ${casa.temp != null ? `Em Uberlândia faz ${casa.temp} graus` : "Uberlândia em destaque"}${ny.temp != null ? `; em Nova York, ${ny.temp}` : ""}. Arraste para girar.`);
    } else if (/(pc|computador).*(3d|desmont)|raio.?x|diagnostico da armadura/.test(t)) {
      await ferramenta("mostrar_pc_3d", {}, "RTX 3060 a 9%");
      emitir({ tipo: "pc3d", pecas: { cpu: "AMD Ryzen 5 8500G", gpu: "RTX 3060", ram: "32 GB", vram: "12 GB", disco: "931 GB", gabinete: "Hayom GB1710", cooler: "DeepCool LP240" } });
      await falar("Sistemas na tela. Vou simular o League of Legends abrindo para o senhor ver a placa de vídeo esquentar.");
      pc.carga = 1;
      setTimeout(() => (pc.carga = 0), 22000);
    } else if (/projeto|github|\bci\b/.test(t)) {
      await ferramenta("status_dos_projetos", {}, "3 projetos");
      const lista = await projetos();
      emitir({ tipo: "projetos", usuario: "Accelerator13", projetos: lista });
      const falhou = lista.filter((p) => p.ci === "falhou").map((p) => p.nome);
      const lidos = lista.filter((p) => !p.erro);
      await falar(!lidos.length ? "Não consegui falar com o GitHub agora. Tente de novo daqui a pouco."
        : falhou.length ? `Atenção: o CI de ${falhou.join(", ")} falhou. Dados do GitHub, ao vivo.`
        : `${lidos.length === lista.length ? "Todos os projetos" : "Os projetos que consegui ler"} com o CI passando, senhor. Dados do GitHub, ao vivo.`);
    } else if (/holograma|reator|\b3d\b/.test(t)) {
      const ligar = !/desliga|fecha|tira/.test(t);
      await ferramenta("modo_holograma", { ligar }, ligar ? "ligado" : "desligado");
      await falar(ligar ? "Holograma ligado. Aperte H para alternar." : "Holograma desligado.");
    } else if (/timer|cronometro|temporizador/.test(t)) {
      const minutos = Math.min(60, +(t.match(/(\d+)/) || [0, 1])[1] || 1);
      await ferramenta("criar_timer", { minutos }, "ok");
      const agora = Date.now() / 1000;
      emitir({ tipo: "timers", lista: [{ id: 1, nome: `${minutos} min`, fim: agora + minutos * 60, total: minutos * 60 }] });
      await falar(`Timer de ${minutos} minuto${minutos > 1 ? "s" : ""} rodando.`);
    } else if (/aceita|partida|escolhe|bane|lol|league/.test(t)) {
      await ferramenta("aceitar_partida", {}, "Partida aceita.");
      await falar("Partida aceita, senhor. No PC de verdade eu também escolho e bano campeões pela voz.");
    } else if (/hora|horas|data|dia e hoje/.test(t)) {
      await ferramenta("data_e_hora", {}, new Date().toLocaleString("pt-BR"));
      await falar(`São ${new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }).replace(":", "h")}, senhor.`);
    } else if (/clima|tempo|chover|temperatura/.test(t)) {
      await ferramenta("clima", { cidade: "Uberlândia" }, "ok");
      const [casa] = await clima();
      await falar(casa.temp != null ? `Em Uberlândia agora: ${casa.temp} graus, ${casa.condicao}.` : "Não consegui o clima agora.");
    } else if (/o que voce faz|ajuda|quem e voce|ola|oi\b|bom dia|boa noite|boa tarde/.test(t)) {
      await falar("Sou o J.A.R.V.I.S., um assistente por voz para Windows com IA rodando no próprio PC. Lá eu tenho 124 ferramentas: abro programas, controlo a casa, leio a tela, toco música e muito mais. Aqui é só uma demonstração: experimente as sugestões abaixo.");
    } else {
      await falar("Nesta demonstração eu entendo só alguns comandos. Experimente: mostra o globo, mostra o PC em 3D ou status dos projetos. No PC de verdade, a IA entende qualquer pedido.");
    }
    estado("aguardando");
  }

  /* ---------- sugestões clicáveis e aviso de demonstração ---------- */
  function montarTela() {
    const estilo = document.createElement("style");
    estilo.textContent = `
      #demo-aviso { position: fixed; top: 64px; left: 50%; transform: translateX(-50%); z-index: 30; max-width: calc(100vw - 32px);
        padding: 6px 14px; border: 1px solid var(--ambar, #ffb547); border-radius: 999px; background: rgba(2,10,16,.85);
        color: var(--ambar, #ffb547); font: 13px/1.3 "Share Tech Mono", monospace; text-align: center; }
      #demo-aviso a { color: inherit; }
      #demo-sugestoes { display: flex; flex-wrap: wrap; gap: 6px; justify-content: center; padding: 6px 16px 0; position: relative; z-index: 5; }
      #demo-sugestoes button { font: 13px "Share Tech Mono", monospace; color: var(--ciano, #4fd8ff); background: rgba(79,216,255,.08);
        border: 1px solid rgba(79,216,255,.4); border-radius: 999px; padding: 5px 12px; cursor: pointer; }
      #demo-sugestoes button:hover, #demo-sugestoes button:focus-visible { background: rgba(79,216,255,.2); outline: none; }
      @media (max-width: 700px) {
        #demo-aviso { top: auto; bottom: 122px; font-size: 11px; border-radius: 8px; padding: 4px 10px; }
        #demo-sugestoes { position: fixed; left: 0; right: 0; bottom: 78px; z-index: 20; flex-wrap: nowrap; overflow-x: auto;
          justify-content: flex-start; padding: 6px 16px; background: linear-gradient(transparent, rgba(2,6,11,.95) 40%); }
        #demo-sugestoes button { flex: none; }
      }`;
    document.head.appendChild(estilo);
    const aviso = document.createElement("p");
    aviso.id = "demo-aviso";
    aviso.innerHTML = 'Demonstração no navegador: comandos simulados. <a href="https://github.com/Accelerator13/jarvis" target="_blank" rel="noopener">O Jarvis de verdade está no GitHub</a>';
    document.body.appendChild(aviso);
    const caixa = document.createElement("div");
    caixa.id = "demo-sugestoes";
    caixa.setAttribute("aria-label", "Comandos para testar");
    SUGESTOES.forEach((s) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = s;
      b.addEventListener("click", () => {
        const campo = document.getElementById("comando");
        campo.value = s;
        document.getElementById("form-comando").requestSubmit();
      });
      caixa.appendChild(b);
    });
    const rodape = document.querySelector("footer");
    rodape?.parentNode.insertBefore(caixa, rodape);
    document.getElementById("comando").placeholder = "Digite um comando (ex.: mostra o globo)";
  }
  document.addEventListener("DOMContentLoaded", montarTela);

  /* ---------- abertura ---------- */
  (async () => {
    estado("iniciando");
    await esperar(1800);
    await falar("Sistemas online. Bem-vindo à demonstração do J.A.R.V.I.S. Toque numa sugestão ou digite um comando.");
    estado("aguardando");
  })();
})();
