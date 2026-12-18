/* Service worker do Jarvis: deixa o HUD instalável no celular e mostra as notificações
   (lembretes e avisos do PC) mesmo com o app fechado. Não guarda conversa nenhuma. */

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

// Sem cache de propósito: o Jarvis é sempre "ao vivo", e o PC é quem responde.
self.addEventListener("fetch", () => {});

self.addEventListener("push", (evento) => {
  let dados = { titulo: "J.A.R.V.I.S.", texto: "" };
  try { dados = { ...dados, ...evento.data.json() }; } catch { if (evento.data) dados.texto = evento.data.text(); }
  evento.waitUntil(self.registration.showNotification(dados.titulo, {
    body: dados.texto,
    icon: "/icone-192.png",
    badge: "/icone-192.png",
    tag: "jarvis-" + Date.now(),
    lang: "pt-BR",
  }));
});

self.addEventListener("notificationclick", (evento) => {
  evento.notification.close();
  evento.waitUntil((async () => {
    const janelas = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    if (janelas.length) return janelas[0].focus();
    return self.clients.openWindow("/");
  })());
});
