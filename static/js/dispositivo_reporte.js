// Vista 2 del dispositivo (/dispositivo/reporte): solo el envío de lecturas.
// POST /api/dispositivo/lectura -> el mini backend consume POST /api/dispositivos/lecturas/ (cifrado).
// POST /api/dispositivo/salir   -> cierra la sesión del dispositivo en el backend.
// Si la sesión del dispositivo termina, se regresa a /dispositivo/login.

const porId = id => document.getElementById(id);
const resultado = porId("resultado");
const historial = porId("historial");

async function enviar(url, cuerpo) {
    try {
        const respuesta = await fetch(url, {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(cuerpo || {})
        });
        let datos = {};
        try {
            datos = await respuesta.json();
        } catch (error) {
            // Sin JSON en la respuesta.
        }
        return { ok: respuesta.ok, estado: respuesta.status, datos };
    } catch (error) {
        return { ok: false, datos: { detail: "No se pudo conectar con el mini backend." } };
    }
}

porId("formLectura").addEventListener("submit", async evento => {
    evento.preventDefault();

    const payload = {};
    const temperatura = porId("temperatura").value;
    const humedad = porId("humedad").value;
    const campo = porId("campoExtra").value.trim();
    const valor = porId("valorExtra").value;
    if (temperatura !== "") payload.temperatura = Number(temperatura);
    if (humedad !== "") payload.humedad = Number(humedad);
    if (campo && valor !== "") payload[campo] = Number(valor);

    if (Object.keys(payload).length === 0) {
        resultado.textContent = "Escribe al menos un valor.";
        resultado.hidden = false;
        return;
    }

    const boton = evento.target.querySelector("button");
    boton.disabled = true;
    const { ok, estado, datos } = await enviar("/api/dispositivo/lectura", { payload });
    boton.disabled = false;

    if (!ok) {
        if (estado === 401) {
            window.location.href = "/dispositivo/login";
            return;
        }
        resultado.textContent = `✖ ${datos.detail || "El backend rechazó la lectura."}`;
        resultado.hidden = false;
        return;
    }

    const valores = Object.entries(datos.payload || {}).map(([k, v]) => `${k}: ${v}`).join(" · ");
    resultado.textContent = `✔ Lectura guardada (POST /api/dispositivos/lecturas/) · ${valores}`;
    resultado.hidden = false;

    // Registro de lo enviado en esta sesión.
    const li = document.createElement("li");
    li.textContent = `${new Date(datos.fecha_recepcion).toLocaleTimeString()} · ${valores}`;
    historial.prepend(li);
});

porId("btnSalir").addEventListener("click", async () => {
    await enviar("/api/dispositivo/salir");
    window.location.href = "/dispositivo/login";
});
