// Pantalla del login de aplicación.
// 1. Pide al mini backend que haga el login de aplicación: POST /aplicacion/login.
// 2. Muestra los pasos reales que hizo (llamadas al backend general y pasos locales).
// 3. Si todo salió bien, continúa a la vista solicitada (por defecto, el login de personas).
// El navegador nunca recibe llaves ni el codigo_verificacion: solo la lista de pasos.

const SEGUNDOS_PARA_CONTINUAR = 4;

const estadoGeneral = document.getElementById("estadoGeneral");
const listaPasos = document.getElementById("listaPasos");
const resumen = document.getElementById("resumen");
const btnContinuar = document.getElementById("btnContinuar");
const btnReintentar = document.getElementById("btnReintentar");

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

        if (paso.tipo === "http") {
            const endpoint = document.createElement("span");
            endpoint.className = "endpoint";
            endpoint.textContent = `${paso.metodo} ${paso.endpoint} → ${paso.estado_http}`;
            li.appendChild(endpoint);
        } else {
            const local = document.createElement("span");
            local.className = "endpoint";
            local.textContent = "Paso local en el mini backend (Flask)";
            li.appendChild(local);
        }

        listaPasos.appendChild(li);
        // Pausa corta para que se aprecie el orden de los pasos.
        await esperar(350);
    }
}

function continuar() {
    window.location.href = window.SIGUIENTE || "/";
}

async function loginAplicacion() {
    estadoGeneral.textContent = "Verificando la aplicación…";
    listaPasos.innerHTML = "";
    resumen.hidden = true;
    btnContinuar.hidden = true;
    btnReintentar.hidden = true;

    let datos = null;
    let respuestaOk = false;
    try {
        const respuesta = await fetch("/aplicacion/login", {
            method: "POST",
            credentials: "same-origin"
        });
        respuestaOk = respuesta.ok;
        datos = await respuesta.json();
    } catch (error) {
        estadoGeneral.textContent = "✖ No se pudo conectar con el mini backend.";
        btnReintentar.hidden = false;
        return;
    }

    await mostrarPasos(datos.pasos);

    if (!respuestaOk) {
        estadoGeneral.textContent = "✖ La aplicación no pudo iniciar sesión.";
        resumen.textContent = datos.detail || "Error desconocido.";
        resumen.hidden = false;
        btnReintentar.hidden = false;
        return;
    }

    const app = datos.aplicacion;
    const minutos = Math.floor(app.expira_en / 60);
    estadoGeneral.textContent = "✔ Aplicación autenticada";
    resumen.textContent =
        `Aplicación ${app.id_aplicacion} · sesión activa por ${minutos} minutos · ` +
        `canal cifrado ${app.canal_verificado ? "verificado" : "sin verificar"}.`;
    resumen.hidden = false;
    btnContinuar.hidden = false;

    // Continúa sola después de unos segundos (o al dar clic en "Continuar").
    for (let s = SEGUNDOS_PARA_CONTINUAR; s > 0; s--) {
        btnContinuar.textContent = `Continuar (${s})`;
        await esperar(1000);
    }
    continuar();
}

btnContinuar.addEventListener("click", continuar);
btnReintentar.addEventListener("click", loginAplicacion);

loginAplicacion();
