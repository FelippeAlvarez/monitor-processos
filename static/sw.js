// Monitor de Processos — service worker mínimo (v0.8.7). Só existe para permitir "instalar" o app no celular/computador.
// NÃO guarda nada em cache: processos e publicações nunca ficam gravados no aparelho por este arquivo.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
