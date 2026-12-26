/* =========================================================
   J.A.R.V.I.S. · Cenas 3D (Three.js)
   - Globo holográfico: a Terra em pontos de luz, girando até a cidade do usuário, com
     o clima e a hora das cidades e arcos saindo de casa ("mostra o globo").
   - PC em 3D: o PC desmontado em vista explodida, com uso e temperatura ao vivo em
     cada peça; as ventoinhas giram conforme o uso ("mostra o PC em 3D").
   O app.js chama window.jarvisCenas.mostrar("globo" | "pc3d", evento).
   ========================================================= */

import * as THREE from "./vendor/three.module.min.js";
import { TERRA } from "./terra.js";

const CIANO = new THREE.Color(0x4fd8ff), AMBAR = new THREE.Color(0xffb547), VERMELHO = new THREE.Color(0xff5468);
const reduzir = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const escapar = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let atual = null;

function texturaBrilho() {
  const c = document.createElement("canvas");
  c.width = c.height = 64;
  const g = c.getContext("2d");
  const d = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  d.addColorStop(0, "rgba(255,255,255,1)");
  d.addColorStop(0.3, "rgba(255,255,255,0.5)");
  d.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = d;
  g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}
const brilho = texturaBrilho();
const aditivo = (props) => new THREE.MeshBasicMaterial({ transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, ...props });
const linhaMat = (props) => new THREE.LineBasicMaterial({ transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, ...props });

function fechar() {
  if (!atual) return;
  atual.parar = true;
  cancelAnimationFrame(atual.quadro);
  atual.observador?.disconnect();
  atual.cena.traverse((o) => {
    o.geometry?.dispose();
    (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => m?.dispose());
  });
  atual.renderer.dispose();
  atual.painel.remove();
  clearTimeout(atual.tempo);
  atual = null;
}

/* Painel com canvas, camada de rótulos e botão fechar; devolve o que a cena precisa. */
function abrir(id, titulo, duracao) {
  fechar();
  ["blueprint", "relatorio", "diagnostico", "scan", "projetos"].forEach((n) => document.getElementById(n)?.remove());
  const painel = document.createElement("section");
  painel.id = id;
  painel.className = "painel-holo largo cena-3d";
  painel.innerHTML = `<h2>${escapar(titulo)}</h2>
    <div class="cena-area"><canvas aria-hidden="true"></canvas><svg class="cena-linhas" aria-hidden="true"></svg><div class="cena-rotulos"></div></div>
    <p class="resumo-diag"></p>
    <button type="button" class="fechar-holo">Fechar</button>`;
  document.body.appendChild(painel);
  const area = painel.querySelector(".cena-area");
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas: painel.querySelector("canvas"), antialias: true, alpha: true });
  } catch {
    painel.querySelector(".resumo-diag").textContent = "Este navegador não tem WebGL para desenhar em 3D.";
    painel.querySelector(".fechar-holo").addEventListener("click", () => painel.remove());
    return null;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const cena = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
  const ctx = { painel, area, renderer, cena, camera, rotulos: painel.querySelector(".cena-rotulos"),
    linhas: painel.querySelector(".cena-linhas"), resumo: painel.querySelector(".resumo-diag"), largura: 1, altura: 1 };
  const ajustar = () => {
    const w = area.clientWidth || 600, h = area.clientHeight || 400;
    ctx.largura = w; ctx.altura = h;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    ctx.enquadrar?.();
    camera.updateProjectionMatrix();
    ctx.linhas.setAttribute("viewBox", `0 0 ${w} ${h}`);
  };
  ajustar();
  ctx.observador = new ResizeObserver(ajustar);
  ctx.observador.observe(area);
  painel.querySelector(".fechar-holo").addEventListener("click", fechar);
  document.addEventListener("keydown", function esc(e) {
    if (e.key === "Escape" && atual === ctx) { fechar(); document.removeEventListener("keydown", esc); }
  });
  ctx.tempo = setTimeout(fechar, duracao);
  atual = ctx;
  return ctx;
}

/* Arrastar com o mouse (ou o dedo) gira a cena. */
function arrastavel(ctx, alvo) {
  let ultimo = null;
  ctx.area.addEventListener("pointerdown", (e) => { ultimo = [e.clientX, e.clientY]; ctx.area.setPointerCapture(e.pointerId); ctx.arrastou = performance.now(); });
  ctx.area.addEventListener("pointermove", (e) => {
    if (!ultimo) return;
    alvo.y += (e.clientX - ultimo[0]) * 0.008;
    alvo.x = Math.max(-1.2, Math.min(1.2, alvo.x + (e.clientY - ultimo[1]) * 0.006));
    ultimo = [e.clientX, e.clientY];
    ctx.arrastou = performance.now();
  });
  ctx.area.addEventListener("pointerup", () => (ultimo = null));
}

/* A mão pela webcam ("controla o holograma com a mão"): pinça e arrastar gira, mão aberta
   aproximando ou afastando dá zoom, punho volta ao normal. Os dados chegam em window.jarvisMao. */
function aplicarMao(ctx, alvo) {
  const m = window.jarvisMao, c = (ctx.mao ||= { anterior: null, base: null, zoom: 1, alvoZoom: 1, inicial: { ...alvo } });
  const valida = m && m.pose !== "fora" && performance.now() - m.quando < 600;
  if (valida && m.pose === "pinca") {
    if (c.anterior) {
      alvo.y += (m.x - c.anterior.x) * 6;
      alvo.x = Math.max(-1.2, Math.min(1.2, alvo.x + (m.y - c.anterior.y) * 4));
    }
    c.anterior = { x: m.x, y: m.y };
    ctx.arrastou = performance.now();
  } else c.anterior = null;
  if (valida && m.pose === "aberta") {
    c.base ||= m.tamanho;
    c.alvoZoom = Math.max(0.6, Math.min(2.2, m.tamanho / c.base));
    ctx.arrastou = performance.now();
  } else c.base = null;
  if (valida && m.pose === "punho") {
    c.alvoZoom = 1;
    alvo.x += (c.inicial.x - alvo.x) * 0.15;
  }
  c.zoom += (c.alvoZoom - c.zoom) * 0.12;
  if (Math.abs(ctx.camera.zoom - c.zoom) > 0.001) {
    ctx.camera.zoom = c.zoom;
    ctx.camera.updateProjectionMatrix();
  }
}

function naTela(ctx, vetor) {
  const v = vetor.clone().project(ctx.camera);
  return { x: (v.x * 0.5 + 0.5) * ctx.largura, y: (-v.y * 0.5 + 0.5) * ctx.altura, z: v.z };
}

function animar(ctx, quadro) {
  const inicio = performance.now();
  const laco = (agora) => {
    if (ctx.parar) return;
    if (ctx.alvo) aplicarMao(ctx, ctx.alvo);
    quadro((agora - inicio) / 1000);
    ctx.renderer.render(ctx.cena, ctx.camera);
    ctx.quadro = requestAnimationFrame(laco);
  };
  ctx.quadro = requestAnimationFrame(laco);
}

/* ===================================================== globo ===================================================== */
const RAIO = 2;
function noGlobo(lat, lon, r = RAIO) {
  const la = THREE.MathUtils.degToRad(lat), lo = THREE.MathUtils.degToRad(lon);
  return new THREE.Vector3(r * Math.cos(la) * Math.sin(lo), r * Math.sin(la), r * Math.cos(la) * Math.cos(lo));
}

function mostrarGlobo(evento) {
  const cidades = evento.cidades || [];
  const ctx = abrir("globo", "Globo holográfico", 90000);
  if (!ctx) return;
  const { cena, camera } = ctx;
  const meia = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  ctx.enquadrar = () => camera.position.set(0, 0, Math.max(7.4, 3.5 / (meia * camera.aspect)));
  ctx.enquadrar();

  const inclinar = new THREE.Group(); // gira em x (latitude)
  const girar = new THREE.Group();    // gira em y (longitude)
  inclinar.add(girar);
  cena.add(inclinar);

  // esfera escura por dentro: esconde os pontos do outro lado
  girar.add(new THREE.Mesh(new THREE.SphereGeometry(RAIO * 0.985, 64, 48), new THREE.MeshBasicMaterial({ color: 0x03111c })));
  // continentes em pontos de luz
  const pos = new Float32Array(TERRA.length / 2 * 3);
  for (let i = 0; i < TERRA.length; i += 2) noGlobo(TERRA[i], TERRA[i + 1]).toArray(pos, (i / 2) * 3);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  girar.add(new THREE.Points(geo, new THREE.PointsMaterial({ color: 0x8eeaff, size: 0.085, map: brilho, transparent: true,
    blending: THREE.AdditiveBlending, depthWrite: false, opacity: 0.95 })));
  // paralelos e meridianos
  const grade = [];
  for (let lat = -60; lat <= 60; lat += 30) for (let lon = 0; lon < 360; lon += 4) grade.push(noGlobo(lat, lon, RAIO * 1.002), noGlobo(lat, lon + 4, RAIO * 1.002));
  for (let lon = 0; lon < 360; lon += 30) for (let lat = -80; lat < 80; lat += 4) grade.push(noGlobo(lat, lon, RAIO * 1.002), noGlobo(lat + 4, lon, RAIO * 1.002));
  girar.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(grade), linhaMat({ color: CIANO, opacity: 0.1 })));
  // atmosfera
  const aura = new THREE.Sprite(new THREE.SpriteMaterial({ map: brilho, color: CIANO, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false }));
  aura.scale.set(RAIO * 3.3, RAIO * 3.3, 1);
  cena.add(aura);
  // anéis em volta, com um "satélite"
  const anel = new THREE.Mesh(new THREE.TorusGeometry(RAIO * 1.32, 0.006, 6, 200), aditivo({ color: CIANO, opacity: 0.45 }));
  anel.rotation.x = Math.PI / 2.25;
  cena.add(anel);
  const anel2 = new THREE.Mesh(new THREE.TorusGeometry(RAIO * 1.5, 0.004, 6, 200), aditivo({ color: CIANO, opacity: 0.25 }));
  anel2.rotation.set(Math.PI / 1.8, 0.5, 0);
  cena.add(anel2);
  const satelite = new THREE.Sprite(new THREE.SpriteMaterial({ map: brilho, color: 0xffffff, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
  satelite.scale.set(0.22, 0.22, 1);
  anel.add(satelite);

  // cidades: ponto, onda pulsando e rótulo
  const casa = cidades.find((c) => c.casa) || cidades[0];
  const marcas = cidades.map((c) => {
    const p = noGlobo(c.lat, c.lon, RAIO * 1.01);
    const cor = c.casa ? AMBAR : CIANO;
    const ponto = new THREE.Sprite(new THREE.SpriteMaterial({ map: brilho, color: cor, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    ponto.scale.set(0.28, 0.28, 1);
    ponto.position.copy(p);
    girar.add(ponto);
    const onda = new THREE.Mesh(new THREE.RingGeometry(0.06, 0.08, 40), aditivo({ color: cor, opacity: 0.8, side: THREE.DoubleSide }));
    onda.position.copy(p);
    onda.lookAt(p.clone().multiplyScalar(2));
    girar.add(onda);
    const rotulo = document.createElement("div");
    rotulo.className = "rotulo-cena" + (c.casa ? " casa" : "");
    rotulo.innerHTML = `<b>${escapar(c.nome)}</b><span>${c.temp == null ? "" : escapar(c.temp) + "° · "}${escapar(c.hora)}</span><small>${escapar(c.condicao)}</small>`;
    ctx.rotulos.appendChild(rotulo);
    return { c, p, onda, rotulo };
  });
  // arcos de casa até as outras cidades
  const arcos = casa ? cidades.filter((c) => c !== casa).map((c) => {
    const a = noGlobo(casa.lat, casa.lon, RAIO * 1.01), b = noGlobo(c.lat, c.lon, RAIO * 1.01);
    const meio = a.clone().add(b).multiplyScalar(0.5);
    meio.setLength(RAIO * (1.15 + a.distanceTo(b) * 0.12));
    const pontos = new THREE.QuadraticBezierCurve3(a, meio, b).getPoints(80);
    const linha = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pontos), linhaMat({ color: AMBAR, opacity: 0.75 }));
    linha.geometry.setDrawRange(0, 0);
    girar.add(linha);
    return linha;
  }) : [];

  // gira rápido no começo e para com a cidade de casa de frente
  const alvo = { x: casa ? THREE.MathUtils.degToRad(casa.lat) * 0.55 : 0.3, y: casa ? -THREE.MathUtils.degToRad(casa.lon) : 0 };
  const voltas = reduzir ? 0 : Math.PI * 2;
  arrastavel(ctx, alvo);
  ctx.alvo = alvo;
  ctx.resumo.textContent = cidades.length
    ? cidades.map((c) => `${c.nome} ${c.temp == null ? "" : c.temp + "°"} ${c.hora}`.trim()).join("  ·  ")
    : "Sem dados de clima agora (sem internet?). Arraste para girar.";
  ctx.resumo.textContent += "  ·  arraste ou use a mão para girar";

  animar(ctx, (t) => {
    const entrada = reduzir ? 1 : Math.min(1, t / 2.6);
    const suave = 1 - Math.pow(1 - entrada, 3);
    const parado = performance.now() - (ctx.arrastou || 0) > 6000;
    if (entrada >= 1 && parado && !reduzir) alvo.y -= 0.0008; // depois de parar, segue girando devagar
    girar.rotation.y = alvo.y + voltas * (1 - suave);
    inclinar.rotation.x += (alvo.x - inclinar.rotation.x) * 0.08;
    inclinar.scale.setScalar(0.6 + 0.4 * suave);
    anel.rotation.z = t * 0.25;
    anel2.rotation.z = -t * 0.15;
    satelite.position.set(Math.cos(t * 0.9) * RAIO * 1.32, Math.sin(t * 0.9) * RAIO * 1.32, 0);
    arcos.forEach((l, n) => l.geometry.setDrawRange(0, Math.floor(81 * Math.max(0, Math.min(1, (t - 2.2 - n * 0.35) / 1.2)))));
    const frente = new THREE.Vector3();
    for (const m of marcas) {
      const s = 1 + ((t * 0.8 + (m.c.casa ? 0 : 0.5)) % 1) * 3;
      m.onda.scale.setScalar(s);
      m.onda.material.opacity = 0.8 * (1 - (s - 1) / 3);
      const mundo = m.p.clone().applyMatrix4(girar.matrixWorld);
      frente.copy(mundo).normalize();
      const visivel = frente.dot(camera.position.clone().normalize()) > 0.15 && entrada > 0.7;
      const tela = naTela(ctx, mundo);
      m.rotulo.style.transform = `translate(${tela.x + 12}px, ${tela.y - 14}px)`;
      m.rotulo.style.opacity = visivel ? 1 : 0;
    }
  });
}

/* ===================================================== PC em 3D ===================================================== */
function caixa(w, h, d, cor = CIANO, opacidade = 0.1) {
  const g = new THREE.Group();
  const geo = new THREE.BoxGeometry(w, h, d);
  const face = new THREE.Mesh(geo, aditivo({ color: cor, opacity: opacidade }));
  const borda = new THREE.LineSegments(new THREE.EdgesGeometry(geo), linhaMat({ color: cor, opacity: 0.9 }));
  g.add(face, borda);
  g.userData.materiais = [face.material, borda.material];
  return g;
}

function ventoinha(raio, cor = CIANO) {
  const g = new THREE.Group();
  const aro = new THREE.Mesh(new THREE.TorusGeometry(raio, 0.012, 6, 48), aditivo({ color: cor, opacity: 0.9 }));
  g.add(aro);
  const pas = new THREE.Group();
  for (let i = 0; i < 7; i++) {
    const pa = new THREE.Mesh(new THREE.PlaneGeometry(raio * 0.85, raio * 0.22), aditivo({ color: cor, opacity: 0.35, side: THREE.DoubleSide }));
    pa.position.x = raio * 0.45;
    const braco = new THREE.Group();
    braco.rotation.z = (i / 7) * Math.PI * 2;
    pa.rotation.x = 0.5;
    braco.add(pa);
    pas.add(braco);
  }
  g.add(pas);
  g.userData = { pas, materiais: [aro.material, ...pas.children.map((b) => b.children[0].material)] };
  return g;
}

function corDoValor(v, alerta, perigo) {
  return v == null ? CIANO : v >= perigo ? VERMELHO : v >= alerta ? AMBAR : CIANO;
}

function mostrarPc(evento) {
  const pecas = evento.pecas || {};
  const ctx = abrir("pc3d", `Raio-X · ${pecas.gabinete || "PC"}`, 120000);
  if (!ctx) return;
  const { cena, camera } = ctx;
  const meia = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  ctx.enquadrar = () => {
    camera.position.set(0, 0.7, Math.max(12, 4.6 / (meia * camera.aspect)));
    camera.lookAt(0, 0.35, 0);
  };
  ctx.enquadrar();
  const pc = new THREE.Group();
  pc.rotation.y = -0.45;
  cena.add(pc);

  // gabinete (só as arestas) e chão do projetor
  const gabinete = caixa(4.4, 5, 2.4, CIANO, 0.025);
  pc.add(gabinete);
  const chao = new THREE.Mesh(new THREE.RingGeometry(2.6, 3.9, 96), aditivo({ color: CIANO, opacity: 0.08, side: THREE.DoubleSide }));
  chao.rotation.x = -Math.PI / 2;
  chao.position.y = -3;
  cena.add(chao);

  // peças: [grupo, posição montada, direção da explosão]
  const placaMae = caixa(3.2, 3.6, 0.06, CIANO, 0.06);
  const cpu = caixa(0.6, 0.6, 0.12);
  const bomba = new THREE.Group();
  const corpoBomba = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.34, 0.22, 40), aditivo({ color: CIANO, opacity: 0.2 }));
  corpoBomba.rotation.x = Math.PI / 2;
  const aroBomba = new THREE.Mesh(new THREE.TorusGeometry(0.34, 0.015, 6, 48), aditivo({ color: CIANO, opacity: 0.9 }));
  aroBomba.position.z = 0.11;
  bomba.add(corpoBomba, aroBomba);
  bomba.userData.materiais = [corpoBomba.material, aroBomba.material];
  const radiador = caixa(3, 0.16, 0.9);
  const fansRad = [ventoinha(0.4), ventoinha(0.4)];
  fansRad.forEach((f, n) => { f.rotation.x = Math.PI / 2; f.position.set(n ? 0.72 : -0.72, -0.14, 0); radiador.add(f); });
  const memorias = new THREE.Group();
  for (let i = 0; i < 2; i++) { const m = caixa(0.09, 1.3, 0.12); m.position.x = i * 0.22; memorias.add(m); }
  memorias.userData.materiais = memorias.children.flatMap((m) => m.userData.materiais);
  const gpu = caixa(3, 0.36, 1.1);
  const fansGpu = [ventoinha(0.36), ventoinha(0.36)];
  fansGpu.forEach((f, n) => { f.position.set(n ? 0.65 : -0.65, 0, 0.56); gpu.add(f); });
  const ssd = caixa(0.85, 0.24, 0.04);
  const fonte = caixa(1.6, 0.9, 1.5);
  const fanFonte = ventoinha(0.34);
  fanFonte.rotation.x = Math.PI / 2;
  fanFonte.position.y = 0.46;
  fonte.add(fanFonte);

  const lista = [
    { id: "placa", g: placaMae, pos: [-0.3, 0.55, -1.05], ex: [0, 0, -0.9] },
    { id: "cpu", g: cpu, pos: [-0.5, 1.35, -0.96], ex: [0, 0, 0.6] },
    { id: "cooler", g: bomba, pos: [-0.5, 1.35, -0.78], ex: [0, 0.2, 1.6] },
    { id: "radiador", g: radiador, pos: [0, 2.25, 0], ex: [0, 0.9, 0] },
    { id: "ram", g: memorias, pos: [0.25, 1.25, -0.95], ex: [1.1, 0.3, 0.9] },
    { id: "ssd", g: ssd, pos: [-0.5, 0.35, -0.99], ex: [-1.3, -0.2, 1] },
    { id: "gpu", g: gpu, pos: [-0.2, -0.25, -0.35], ex: [0, -0.5, 1.5] },
    { id: "fonte", g: fonte, pos: [-1.2, -1.95, 0], ex: [-0.6, -0.9, 0.4] },
  ];
  lista.forEach((p) => { p.g.position.set(...p.pos); pc.add(p.g); });
  // mangueiras do water cooler
  const mangueiras = [-0.12, 0.12].map((dx) => {
    const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(new Array(25).fill(0).map(() => new THREE.Vector3())),
      linhaMat({ color: CIANO, opacity: 0.6 }));
    pc.add(l);
    return { l, dx };
  });

  // rótulos (texto em HTML, ligados à peça por uma linha)
  const tele = () => window.jarvisTelemetria || {};
  const fmt = (v, casas = 0) => (v == null || Number.isNaN(v) ? "--" : Number(v).toFixed(casas));
  const rotulos = [
    { id: "radiador", lado: "dir", titulo: pecas.cooler || "Water cooler", valor: (t) => `CPU ${fmt(t.cpu)}% · fans ${t.cpu > 60 ? "rápidas" : "suaves"}`, nivel: (t) => [t.cpu, 80, 95] },
    { id: "cpu", lado: "esq", titulo: pecas.cpu || "Processador", valor: (t) => `uso ${fmt(t.cpu)}%`, nivel: (t) => [t.cpu, 80, 95] },
    { id: "ram", lado: "dir", titulo: `Memória ${pecas.ram || ""}`, valor: (t) => `${fmt(t.ram_usada, 1)} / ${fmt(t.ram_total, 0)} GB`, nivel: (t) => [t.ram_total ? (100 * t.ram_usada) / t.ram_total : null, 85, 94] },
    { id: "ssd", lado: "esq", titulo: `SSD ${pecas.disco || ""}`, valor: (t) => `C: ${fmt(t.disco)}% usado`, nivel: (t) => [t.disco, 85, 95] },
    { id: "gpu", lado: "dir", titulo: pecas.gpu || "Placa de vídeo", valor: (t) => t.gpu ? `${fmt(t.gpu.uso)}% · ${fmt(t.gpu.temp)}°C · ${fmt(t.gpu.vram_usada, 1)}/${fmt(t.gpu.vram_total, 0)} GB` : "sem leitura", nivel: (t) => [t.gpu?.temp, 75, 85] },
    { id: "fonte", lado: "esq", titulo: "Fonte", valor: () => "energia estável", nivel: () => [null, 0, 0] },
  ].map((r, n, todos) => {
    const el = document.createElement("div");
    el.className = `rotulo-cena peca ${r.lado}`;
    el.innerHTML = `<b>${escapar(r.titulo)}</b><span></span>`;
    ctx.rotulos.appendChild(el);
    const linha = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
    ctx.linhas.appendChild(linha);
    const doLado = todos.filter((x) => x.lado === r.lado);
    return { ...r, el, linha, ordem: doLado.indexOf(r), total: doLado.length, peca: lista.find((p) => p.id === r.id) };
  });

  const alvo = { x: 0.12, y: -0.45 };
  arrastavel(ctx, alvo);
  ctx.alvo = alvo;
  let ultimaLeitura = 0;
  const pintar = (grupo, cor) => (grupo.userData.materiais || []).forEach((m) => m.color.copy(cor));

  animar(ctx, (t) => {
    const e = reduzir ? 1 : Math.min(1, Math.max(0, (t - 0.6) / 1.6));
    const explosao = (1 - Math.pow(1 - e, 3)) * (1 + 0.04 * Math.sin(t * 1.4));
    lista.forEach((p) => p.g.position.set(p.pos[0] + p.ex[0] * explosao, p.pos[1] + p.ex[1] * explosao, p.pos[2] + p.ex[2] * explosao));
    gabinete.scale.setScalar(1 + explosao * 0.12);
    gabinete.userData.materiais[1].opacity = 0.9 - explosao * 0.55;
    if (performance.now() - (ctx.arrastou || 0) > 5000 && !reduzir) alvo.y += 0.0025;
    pc.rotation.y += (alvo.y - pc.rotation.y) * 0.08;
    pc.rotation.x += (alvo.x - pc.rotation.x) * 0.08;
    const dados = tele();
    const velCpu = 0.05 + (dados.cpu || 0) / 100 * 0.5, velGpu = 0.05 + (dados.gpu?.uso || 0) / 100 * 0.6;
    fansRad.forEach((f) => (f.userData.pas.rotation.z -= velCpu));
    fansGpu.forEach((f) => (f.userData.pas.rotation.z -= velGpu));
    fanFonte.userData.pas.rotation.z -= 0.08;
    // mangueiras: da bomba até o radiador
    const b = bomba.position, r = radiador.position;
    for (const { l, dx } of mangueiras) {
      const curva = new THREE.CubicBezierCurve3(new THREE.Vector3(b.x + dx, b.y + 0.2, b.z), new THREE.Vector3(b.x + dx, b.y + 1, b.z + 0.3),
        new THREE.Vector3(r.x - 1.1 + dx, r.y - 0.9, r.z), new THREE.Vector3(r.x - 1.3 + dx, r.y - 0.08, r.z));
      const atributo = l.geometry.attributes.position;
      curva.getPoints(24).forEach((ponto, i) => atributo.setXYZ(i, ponto.x, ponto.y, ponto.z));
      atributo.needsUpdate = true;
      l.geometry.computeBoundingSphere();
    }
    // cores e textos a cada meio segundo
    if (t - ultimaLeitura > 0.5) {
      ultimaLeitura = t;
      for (const r2 of rotulos) {
        const [v, alerta, perigo] = r2.nivel(dados);
        const cor = corDoValor(v, alerta, perigo);
        pintar(r2.peca.g, cor);
        if (r2.id === "radiador") { pintar(bomba, cor); fansRad.forEach((f) => pintar(f, cor)); }
        if (r2.id === "gpu") fansGpu.forEach((f) => pintar(f, cor));
        r2.el.querySelector("span").textContent = r2.valor(dados);
        r2.el.dataset.nivel = cor === VERMELHO ? "perigo" : cor === AMBAR ? "alerta" : "";
      }
    }
    // posição dos rótulos nas colunas e das linhas até as peças
    const coluna = Math.min(240, ctx.largura * 0.3);
    for (const r2 of rotulos) {
      const ancora = naTela(ctx, r2.peca.g.getWorldPosition(new THREE.Vector3()));
      const y = ctx.altura * (0.14 + (r2.ordem + 0.5) * (0.74 / r2.total));
      const x = r2.lado === "esq" ? 8 : ctx.largura - coluna - 8;
      r2.el.style.width = `${coluna}px`;
      r2.el.style.transform = `translate(${x}px, ${y - 22}px)`;
      r2.el.style.opacity = e > 0.6 ? 1 : 0;
      const borda = r2.lado === "esq" ? x + coluna : x;
      r2.linha.setAttribute("points", `${borda},${y} ${borda + (r2.lado === "esq" ? 18 : -18)},${y} ${ancora.x},${ancora.y}`);
      r2.linha.setAttribute("class", `linha-peca ${r2.el.dataset.nivel || ""}`);
      r2.linha.style.opacity = e > 0.6 ? 1 : 0;
    }
  });
  ctx.resumo.textContent = "Arraste ou use a mão para girar · as ventoinhas giram conforme o uso · âmbar e vermelho = quente";
}

window.jarvisCenas = {
  mostrar(tipo, evento) {
    if (tipo === "globo") mostrarGlobo(evento);
    else if (tipo === "pc3d") mostrarPc(evento);
  },
  fechar,
};
