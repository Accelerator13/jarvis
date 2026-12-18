// Idioma (português / inglês) e a versão mais recente do instalador.
(() => {
  const raiz = document.documentElement;
  const botao = document.getElementById("idioma");

  function ler() { try { return localStorage.getItem("jarvis-site-idioma"); } catch { return null; } }
  function salvar(v) { try { localStorage.setItem("jarvis-site-idioma", v); } catch { /* sem armazenamento */ } }

  function aplicar(lingua) {
    raiz.lang = lingua;
    botao.textContent = lingua === "en" ? "PT" : "EN";
    document.title = lingua === "en"
      ? "J.A.R.V.I.S. · Voice assistant with local AI"
      : "J.A.R.V.I.S. · Assistente por voz com IA local";
  }

  const navegador = (navigator.language || "pt").toLowerCase().startsWith("pt") ? "pt-BR" : "en";
  const inicial = ler() || navegador;
  aplicar(inicial);
  botao.addEventListener("click", () => {
    const nova = raiz.lang === "en" ? "pt-BR" : "en";
    aplicar(nova);
    salvar(nova);
  });

  // Mostra "v1.2.0 · 3,8 MB" e aponta o botão direto para o .exe
  fetch("https://api.github.com/repos/Accelerator13/jarvis/releases/latest")
    .then((r) => (r.ok ? r.json() : null))
    .then((dados) => {
      if (!dados) return;
      const exe = (dados.assets || []).find((a) => a.name.endsWith(".exe"));
      if (!exe) return;
      const mb = (exe.size / 1048576).toLocaleString(raiz.lang, { maximumFractionDigits: 1 });
      document.getElementById("baixar").href = exe.browser_download_url;
      document.getElementById("versao").innerHTML =
        `<span lang="pt-BR">${dados.tag_name} · ${mb} MB · Windows 10/11 · grátis</span>` +
        `<span lang="en">${dados.tag_name} · ${mb} MB · Windows 10/11 · free</span>`;
    })
    .catch(() => {});
})();
