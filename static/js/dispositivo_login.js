// Vista 1 del dispositivo (/dispositivo/login): igual que el login de aplicación.
// 1. POST /api/dispositivo/login -> el mini backend consume /api/dispositivos/reto/ y /autenticar/.
// 2. Muestra los pasos reales que se hicieron.
// 3. Si todo salió bien, continúa sola a /dispositivo/reporte (esta pantalla ya no se vuelve a ver).
// El navegador nunca recibe la llave del dispositivo: solo los pasos.

const SEGUNDOS_PARA_CONTINUAR = 4;
const DESTINO = "/dispositivo/reporte";

const porId = id => document.getElementById(id);
const formLogin = porId("formLogin");
const estadoGeneral = porId("estadoGeneral");
const listaPasos = porId("listaPasos");
const resumen = porId("resumen");
const btnContinuar = porId("btnContinuar");
const btnReintentar = porId("btnReintentar");

function esperar(ms) {
    return new Promise(resolver => setTimeout(resolver, ms));
}

async function mostrarPasos(pasos) {
    listaPasos.innerHTML = "";
    for (const paso of pasos || []) {
        const li = document.createElement("li");
        const icono = document.createElement("span");
        icono.className = paso.ok ? "ok" : "falla";
        icono.textContent = paso.ok ? "✔ " : "✖ ";
        li.appendChild(icono);
        li.appendChild(document.createTextNode(paso.paso));

        const detalle = document.createElement("span");
        detalle.className = "endpoint";
        detalle.textContent = paso.tipo === "http"
            ? `${paso.metodo} ${paso.endpoint} → ${paso.ok ? "aceptado" : "rechazado"}`
            : "Paso local en el mini backend (Flask)";
        li.appendChild(detalle);

        listaPasos.appendChild(li);
        await esperar(350);
    }
}

function continuar() {
    window.location.href = DESTINO;
}

function reiniciar() {
    formLogin.hidden = false;
    estadoGeneral.hidden = true;
    listaPasos.innerHTML = "";
    resumen.hidden = true;
    btnReintentar.hidden = true;
    porId("idDispositivo").focus();
}

formLogin.addEventListener("submit", async evento => {
    evento.preventDefault();
    const idPub = porId("idDispositivo").value.trim();

    // A partir de aquí solo se ve el proceso de autenticación.
    formLogin.hidden = true;
    estadoGeneral.hidden = false;
    estadoGeneral.textContent = `Autenticando el dispositivo ${idPub}…`;
    resumen.hidden = true;

    let datos = {};
    let ok = false;
    try {
        const respuesta = await fetch("/api/dispositivo/login", {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id_pub: idPub })
        });
        ok = respuesta.ok;
        datos = await respuesta.json();
    } catch (error) {
        datos = { detail: "No se pudo conectar con el mini backend." };
    }

    await mostrarPasos(datos.pasos);

    if (!ok) {
        estadoGeneral.textContent = "✖ El dispositivo no pudo iniciar sesión.";
        resumen.textContent = datos.detail || "Error desconocido.";
        resumen.hidden = false;
        btnReintentar.hidden = false;
        return;
    }

    const disp = datos.dispositivo;
    const minutos = Math.floor((disp.expira_en || 0) / 60);
    estadoGeneral.textContent = "✔ Dispositivo autenticado";
    resumen.textContent =
        `Dispositivo ${disp.id_pub} · sesión activa por ${minutos} minutos · ` +
        `canal cifrado ${disp.canal_verificado ? "verificado" : "sin verificar"}.`;
    resumen.hidden = false;
    btnContinuar.hidden = false;

    for (let s = SEGUNDOS_PARA_CONTINUAR; s > 0; s--) {
        btnContinuar.textContent = `Continuar (${s})`;
        await esperar(1000);
    }
    continuar();
});

btnContinuar.addEventListener("click", continuar);
btnReintentar.addEventListener("click", reiniciar);
