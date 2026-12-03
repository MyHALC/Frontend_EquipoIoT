/*
 * Capacidades todavía no ofrecidas por el backend general.
 * Conserva la presentación y los formularios, pero impide enviar operaciones inexistentes.
 * Cuando backend publique cada operación cifrada, retirar la marca correspondiente.
 */
document.addEventListener("DOMContentLoaded", () => {
  const deshabilitar = (selector, motivo) => {
    document.querySelectorAll(selector).forEach(el => {
      el.disabled = true;
      el.setAttribute("aria-disabled", "true");
      el.title = motivo;
      el.dataset.backendPendiente = "true";
    });
  };

  // Los controles de cambio de estado de usuarios/dispositivos no tienen acción equivalente.
  // Los scripts de tabla actuales crean botones dinámicamente; se bloquean por delegación.
  document.addEventListener("click", event => {
    const boton = event.target.closest("[data-accion='estado-usuario'], [data-accion='estado-dispositivo']");
    if (boton) {
      event.preventDefault();
      event.stopImmediatePropagation();
      alert("Función pendiente: el backend general todavía no ofrece esta operación.");
    }
  }, true);

  // Formularios que dependen de capacidades no existentes se conservan visualmente.
  deshabilitar("[data-backend-pendiente='true']", "Pendiente de implementación en el backend general.");
});
