/* =========================================================
   J.A.R.V.I.S. · Holograma 3D
   O reator vira um holograma em Three.js: núcleo brilhante, anéis de giroscópio,
   o anel segmentado do reator, um globo de arame e partículas.
   Usa as mesmas informações do reator 2D (window.jarvisEstado): cor do estado,
   nível da voz e "energia". Liga e desliga pelo botão 3D, pela tecla H ou pedindo
   "Jarvis, modo holograma".
   ========================================================= */

import * as THREE from "./vendor/three.module.min.js";

const est = window.jarvisEstado;
const area = document.querySelector(".centro");
const tela = document.createElement("canvas");
tela.id = "holograma";
tela.setAttribute("aria-hidden", "true");
area.insertBefore(tela, area.firstChild);

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas: tela, antialias: true, alpha: true, powerPreference: "high-performance" });
} catch {
  renderer = null; // sem WebGL: fica só o reator 2D
}

const cena = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
camera.position.set(0, 0.9, 7.2);
camera.lookAt(0, 0, 0);

const cor = new THREE.Color(0x4fd8ff);
const materiais = [];
const aditivo = (props) => {
  const m = new THREE.MeshBasicMaterial({ transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, ...props });
  materiais.push(m);
  return m;
};

// textura de brilho (degradê radial) para o "bloom" barato
function texturaBrilho() {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d");
  const d = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  d.addColorStop(0, "rgba(255,255,255,1)");
  d.addColorStop(0.25, "rgba(255,255,255,0.55)");
  d.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = d;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}
const brilho = texturaBrilho();

const grupo = new THREE.Group();
cena.add(grupo);

// núcleo
const nucleo = new THREE.Mesh(new THREE.IcosahedronGeometry(0.42, 3), aditivo({ color: 0xffffff, opacity: 0.95 }));
grupo.add(nucleo);
const aura = new THREE.Sprite(new THREE.SpriteMaterial({ map: brilho, color: cor, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
aura.scale.set(3.2, 3.2, 1);
grupo.add(aura);
materiais.push(aura.material);

// globo de arame
const globo = new THREE.Mesh(new THREE.IcosahedronGeometry(1.15, 2), aditivo({ color: cor, wireframe: true, opacity: 0.18 }));
grupo.add(globo);

// anel segmentado do reator (10 blocos)
const reator = new THREE.Group();
for (let i = 0; i < 10; i++) {
  const bloco = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.16, 0.08), aditivo({ color: cor, opacity: 0.85 }));
  const a = (i / 10) * Math.PI * 2;
  bloco.position.set(Math.cos(a) * 1.55, Math.sin(a) * 1.55, 0);
  bloco.rotation.z = a + Math.PI / 2;
  reator.add(bloco);
}
grupo.add(reator);

// anéis de giroscópio
const aneis = [
  { raio: 2.05, espessura: 0.012, inclinacao: [0.0, 0.0], vel: 0.25, opacidade: 0.75 },
  { raio: 2.35, espessura: 0.008, inclinacao: [1.1, 0.3], vel: -0.4, opacidade: 0.5 },
  { raio: 2.55, espessura: 0.006, inclinacao: [0.5, 1.2], vel: 0.55, opacidade: 0.45 },
  { raio: 2.9, espessura: 0.01, inclinacao: [Math.PI / 2, 0], vel: -0.15, opacidade: 0.3 },
].map((a) => {
  const m = new THREE.Mesh(new THREE.TorusGeometry(a.raio, a.espessura, 8, 160), aditivo({ color: cor, opacity: a.opacidade }));
  m.rotation.set(a.inclinacao[0], a.inclinacao[1], 0);
  grupo.add(m);
  return { malha: m, ...a };
});

// marcações em arco (como no reator 2D)
const marcas = new THREE.Group();
for (let i = 0; i < 6; i++) {
  const arco = new THREE.Mesh(new THREE.TorusGeometry(1.85, 0.03, 6, 48, Math.PI / 5), aditivo({ color: cor, opacity: 0.7 }));
  arco.rotation.z = (i / 6) * Math.PI * 2;
  marcas.add(arco);
}
grupo.add(marcas);

// partículas
const QTD = 1400;
const posicoes = new Float32Array(QTD * 3);
const base = [];
for (let i = 0; i < QTD; i++) {
  const r = 1.3 + Math.random() * 2.2;
  const th = Math.random() * Math.PI * 2;
  const ph = Math.acos(2 * Math.random() - 1);
  base.push([r, th, ph, 0.2 + Math.random() * 0.8]);
}
const geoParticulas = new THREE.BufferGeometry();
geoParticulas.setAttribute("position", new THREE.BufferAttribute(posicoes, 3));
const matParticulas = new THREE.PointsMaterial({ color: cor, size: 0.035, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false, map: brilho });
materiais.push(matParticulas);
const particulas = new THREE.Points(geoParticulas, matParticulas);
grupo.add(particulas);

// projetor: disco no chão e feixe de luz
const disco = new THREE.Mesh(new THREE.RingGeometry(1.2, 2.6, 96, 1), aditivo({ color: cor, opacity: 0.12, side: THREE.DoubleSide }));
disco.rotation.x = -Math.PI / 2;
disco.position.y = -2.4;
cena.add(disco);
const feixe = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 1.2, 2.4, 64, 1, true), aditivo({ color: cor, opacity: 0.05, side: THREE.DoubleSide }));
feixe.position.y = -1.2;
cena.add(feixe);

/* ---------------- telemetria do PC em volta do holograma ---------------- */
// Três medidores holográficos (CPU, GPU, temperatura da placa) que acompanham o PC ao vivo.
// A cor segue o estado do Jarvis e vira âmbar/vermelho quando o valor passa do limite.
const AMBAR = new THREE.Color(0xffb547), VERMELHO = new THREE.Color(0xff4d6d);
const painel = new THREE.Group();
let painelCabe = true;
cena.add(painel);

function texturaTexto() {
  const c = document.createElement("canvas");
  c.width = 256; c.height = 128;
  const textura = new THREE.CanvasTexture(c);
  return { c, g: c.getContext("2d"), textura };
}

function criarMedidor(rotulo, max, alerta, perigo, unidade) {
  const m = { rotulo, max, alerta, perigo, unidade, valor: null, mostrado: -1, grupo: new THREE.Group() };
  m.fundo = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.025, 6, 96), aditivo({ color: cor, opacity: 0.18 }));
  m.grupo.add(m.fundo);
  m.matPreenche = new THREE.MeshBasicMaterial({ color: cor, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false });
  m.preenche = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.05, 6, 96, 0.001), m.matPreenche);
  m.preenche.rotation.z = Math.PI / 2; // começa no topo
  m.preenche.scale.x = -1;             // e enche no sentido horário
  m.grupo.add(m.preenche);
  for (let i = 0; i < 24; i++) { // risquinhos
    const a = (i / 24) * Math.PI * 2;
    const risco = new THREE.Mesh(new THREE.BoxGeometry(0.012, i % 6 ? 0.05 : 0.1, 0.01), aditivo({ color: cor, opacity: 0.35 }));
    risco.position.set(Math.cos(a) * 0.78, Math.sin(a) * 0.78, 0);
    risco.rotation.z = a + Math.PI / 2;
    m.grupo.add(risco);
  }
  m.txt = texturaTexto();
  m.matTexto = new THREE.SpriteMaterial({ map: m.txt.textura, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  m.texto = new THREE.Sprite(m.matTexto);
  m.texto.scale.set(1.2, 0.6, 1);
  m.grupo.add(m.texto);
  painel.add(m.grupo);
  return m;
}

const medidores = {
  cpu: criarMedidor("CPU", 100, 80, 95, "%"),
  gpu: criarMedidor("GPU", 100, 85, 97, "%"),
  temp: criarMedidor("TEMP", 100, 75, 85, "°"),
};

function desenharTexto(m, corTexto) {
  const { g, c, textura } = m.txt;
  g.clearRect(0, 0, c.width, c.height);
  g.fillStyle = corTexto;
  g.textAlign = "center";
  g.font = "600 56px 'Share Tech Mono', monospace";
  g.fillText(m.valor == null ? "--" : `${Math.round(m.valor)}${m.unidade}`, 128, 62);
  g.font = "26px 'Share Tech Mono', monospace";
  g.globalAlpha = 0.75;
  g.fillText(m.rotulo, 128, 102);
  g.globalAlpha = 1;
  textura.needsUpdate = true;
}

function atualizarMedidor(m, corBase) {
  const alvo = m.valor == null ? 0 : Math.max(0, Math.min(1, m.valor / m.max));
  m.mostrado = m.mostrado < 0 ? alvo : m.mostrado + (alvo - m.mostrado) * 0.08; // anda suave
  const arco = Math.max(0.001, m.mostrado * Math.PI * 2);
  if (Math.abs(arco - (m.preenche.userData.arco || 0)) > 0.01) {
    m.preenche.geometry.dispose();
    m.preenche.geometry = new THREE.TorusGeometry(0.62, 0.05, 6, 96, arco);
    m.preenche.userData.arco = arco;
  }
  const c = m.valor >= m.perigo ? VERMELHO : m.valor >= m.alerta ? AMBAR : corBase;
  m.matPreenche.color.copy(c);
  const chave = `${m.valor == null ? "-" : Math.round(m.valor)}|${c.getHexString()}`;
  if (chave !== m.chave) { m.chave = chave; desenharTexto(m, `#${c.getHexString()}`); }
}

function posicionarPainel() {
  // Fileira em cima do reator: embaixo fica o texto da resposta, então os medidores não podem ir lá.
  const dist = camera.position.z - 0.4;
  const meiaAltura = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * dist;
  const meiaLargura = meiaAltura * camera.aspect;
  const escala = Math.min(0.72, meiaLargura / 3.6);
  const passo = Math.min(1.9, meiaLargura * 0.62);
  Object.values(medidores).forEach((m, i) => {
    m.grupo.position.set((i - 1) * passo, meiaAltura - 0.95 * escala + 0.9 * 0.15, 0.4);
    m.grupo.scale.setScalar(escala);
  });
}

/* ---------------- liga / desliga ---------------- */
let ligado = false;
function ler() { try { return localStorage.getItem("jarvis-holograma") === "1"; } catch { return false; } }
function salvar(v) { try { localStorage.setItem("jarvis-holograma", v ? "1" : "0"); } catch { /* sem armazenamento */ } }

export function definir(v) {
  ligado = Boolean(v) && Boolean(renderer);
  document.body.classList.toggle("modo-3d", ligado);
  const botao = document.getElementById("btn-3d");
  if (botao) botao.setAttribute("aria-pressed", String(ligado));
  salvar(ligado);
  if (ligado) ajustar();
}
window.jarvisHolograma = { definir, ligado: () => ligado };

function ajustar() {
  const w = tela.clientWidth || area.clientWidth, h = tela.clientHeight || area.clientHeight;
  if (!renderer || !w || !h) return;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.position.z = w < h ? 9.5 : 7.2; // celular em pé: afasta um pouco
  camera.updateProjectionMatrix();
  posicionarPainel();
  painelCabe = w >= 480; // no celular os medidores já aparecem no painel "Sistema"
}
window.addEventListener("resize", ajustar);

/* ---------------- mão controlando o holograma ---------------- */
// Pinça + arrastar = gira; mão aberta mais perto/longe da câmera = zoom; punho = volta ao centro.
const controle = { giroX: 0, giroY: 0, zoom: 1, alvoZoom: 1, anterior: null, tamanhoBase: null };
function lerMao() {
  const m = window.jarvisMao;
  if (!m || m.pose === "fora" || performance.now() - m.quando > 600) {
    controle.anterior = null;
    controle.tamanhoBase = null;
    return;
  }
  if (m.pose === "pinca") {
    if (controle.anterior) {
      controle.giroY += (m.x - controle.anterior.x) * 6;
      controle.giroX += (m.y - controle.anterior.y) * 4;
      controle.giroX = Math.max(-1.2, Math.min(1.2, controle.giroX));
    }
    controle.anterior = { x: m.x, y: m.y };
  } else {
    controle.anterior = null;
  }
  if (m.pose === "aberta") {
    controle.tamanhoBase = controle.tamanhoBase || m.tamanho;
    controle.alvoZoom = Math.max(0.6, Math.min(1.8, m.tamanho / controle.tamanhoBase));
  } else {
    controle.tamanhoBase = null;
  }
  if (m.pose === "punho") {
    controle.giroX *= 0.85;
    controle.giroY *= 0.85;
    controle.alvoZoom = 1;
  }
}

/* ---------------- animação ---------------- */
const parado = matchMedia("(prefers-reduced-motion: reduce)").matches;
let ultimo = performance.now(), giro = 0;
function animar(agora) {
  requestAnimationFrame(animar);
  if (!ligado || !renderer) return;
  const dt = Math.min(0.05, (agora - ultimo) / 1000);
  ultimo = agora;
  const t = parado ? 0 : agora / 1000;

  const nivel = est.nivel || 0;
  const energia = est.energia ?? 0.4;
  const ocupado = est.atual === "pensando" || est.atual === "transcrevendo";
  const velocidade = ocupado ? 3.2 : est.atual === "iniciando" ? 1.8 : 1;
  giro += parado ? 0 : dt * velocidade;

  cor.setRGB(est.cor[0] / 255, est.cor[1] / 255, est.cor[2] / 255);
  for (const m of materiais) m.color.copy(cor);
  nucleo.material.color.setRGB(1, 1, 1).lerp(cor, 0.35);

  const pulso = 1 + nivel * 0.35 + (ocupado ? 0.05 * Math.sin(t * 8) : 0);
  nucleo.scale.setScalar(pulso);
  aura.scale.setScalar(2.4 + energia * 2.2 + nivel * 1.8);
  aura.material.opacity = 0.35 + energia * 0.5;

  globo.rotation.y = giro * 0.25;
  globo.rotation.x = Math.sin(t * 0.3) * 0.25;
  globo.material.opacity = 0.1 + energia * 0.15;
  reator.rotation.z = -giro * 0.6;
  reator.children.forEach((b, i) => { b.material.opacity = 0.45 + 0.5 * Math.max(0, Math.sin(t * 3 + i * 0.63)) * (0.4 + energia); });
  marcas.rotation.z = giro * 0.9;
  for (const a of aneis) {
    a.malha.rotation.z += dt * a.vel * velocidade;
    a.malha.rotation.x = a.inclinacao[0] + Math.sin(t * 0.4 + a.raio) * 0.12;
  }

  // partículas orbitando; a voz "empurra" para fora
  const arr = geoParticulas.attributes.position.array;
  for (let i = 0; i < QTD; i++) {
    const [r, th, ph, v] = base[i];
    const raio = r + nivel * 0.6 * v + Math.sin(t * v * 2 + i) * 0.05;
    const ang = th + giro * 0.15 * v;
    arr[i * 3] = raio * Math.sin(ph) * Math.cos(ang);
    arr[i * 3 + 1] = raio * Math.cos(ph) * 0.85;
    arr[i * 3 + 2] = raio * Math.sin(ph) * Math.sin(ang);
  }
  geoParticulas.attributes.position.needsUpdate = true;
  matParticulas.size = 0.03 + nivel * 0.03;

  // medidores do PC: valores vindos da telemetria do HUD
  const tel = window.jarvisTelemetria;
  medidores.cpu.valor = tel?.cpu ?? null;
  medidores.gpu.valor = tel?.gpu?.uso ?? null;
  medidores.temp.valor = tel?.gpu?.temp ?? null;
  painel.visible = Boolean(tel) && painelCabe;
  for (const m of Object.values(medidores)) {
    atualizarMedidor(m, cor);
    m.grupo.rotation.y = Math.sin(t * 0.5 + m.grupo.position.x) * 0.18; // leve balanço
    m.fundo.rotation.z = giro * 0.3;
  }

  disco.rotation.z = giro * 0.2;
  disco.material.opacity = 0.08 + energia * 0.1;
  grupo.position.y = Math.sin(t * 0.8) * 0.08; // flutuando

  lerMao();
  controle.zoom += (controle.alvoZoom - controle.zoom) * 0.15;
  grupo.rotation.x += (controle.giroX - grupo.rotation.x) * 0.25;
  grupo.rotation.y += (controle.giroY - grupo.rotation.y) * 0.25;
  grupo.scale.setScalar(controle.zoom);

  renderer.render(cena, camera);
}
requestAnimationFrame(animar);

/* ---------------- controles ---------------- */
const botao = document.getElementById("btn-3d");
if (botao) {
  if (!renderer) botao.hidden = true;
  botao.addEventListener("click", () => definir(!ligado));
}
document.addEventListener("keydown", (e) => {
  if ((e.key === "h" || e.key === "H") && !/input|textarea/i.test(e.target.tagName)) definir(!ligado);
});
definir(ler());
