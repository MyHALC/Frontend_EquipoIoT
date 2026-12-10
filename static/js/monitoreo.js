// Vista de monitoreo y mediciones.
// Solo consume endpoints del mini backend (Flask), que a su vez consume el backend general:
//   GET  /api/monitoreo                      -> última lectura de cada dispositivo
//   POST /api/mediciones/<id>/historial      -> historial de lecturas
//   POST /api/mediciones/<id>/resumen        -> mínimo, máximo, promedio y último valor
//   POST /api/mediciones/<id>/alertas        -> lecturas fuera de los límites
//   POST /api/mediciones/<id>/consumo        -> consumo en kWh
// Todo se escribe con textContent para que nada de lo recibido se interprete como HTML.
(function () {
    const porId = id => document.getElementById(id);
    const tabla = porId("tablaMonitoreo");
    const texto = porId("textoMonitoreo");
    const formulario = porId("formMediciones");
    const resultado = porId("resultadoMediciones");
    const botonConsultar = porId("botonConsultar");

    let consulta = "historial";

    //utilidades
    function fecha(iso) {
        if (!iso) return "—";
        const d = new Date(iso);
        return isNaN(d) ? iso : d.toLocaleString("es-MX");
    }

    function numero(valor, decimales = 2) {
        return typeof valor === "number" ? valor.toLocaleString("es-MX", { maximumFractionDigits: decimales }) : "—";
    }

    function valores(payload) {
        return Object.entries(payload || {}).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" · ");
    }

    function elemento(etiqueta, clase, contenido) {
        const el = document.createElement(etiqueta);
        if (clase) el.className = clase;
        if (contenido !== undefined) el.textContent = contenido;
        return el;
    }

    function mensaje(textoMensaje, esError = false) {
        resultado.replaceChildren(elemento("p", "mediciones-mensaje" + (esError ? " error" : ""), textoMensaje));
    }

    function tarjetas(lista) {
        const contenedor = elemento("div", "mediciones-resumen");
        lista.forEach(([etiqueta, valor]) => {
            const caja = document.createElement("div");
            caja.appendChild(elemento("span", null, etiqueta));
            caja.appendChild(elemento("strong", null, valor));
            contenedor.appendChild(caja);
        });
        return contenedor;
    }

    function tablaDatos(encabezados, filas) {
        const contenedor = elemento("div", "table-container");
        const t = elemento("table", "data-table");
        const thead = document.createElement("thead");
        const tr = document.createElement("tr");
        encabezados.forEach(h => tr.appendChild(elemento("th", null, h)));
        thead.appendChild(tr);
        const tbody = document.createElement("tbody");
        if (filas.length === 0) {
            tbody.appendChild(filaVacia(encabezados.length, "No hay lecturas en el periodo."));
        }
        filas.forEach(fila => {
            const r = document.createElement("tr");
            fila.forEach((valor, i) => {
                const td = celda(valor);
                if (encabezados[i] === "Valores") td.className = "valores-lectura";
                r.appendChild(td);
            });
            tbody.appendChild(r);
        });
        t.append(thead, tbody);
        contenedor.appendChild(t);
        return contenedor;
    }

    //última lectura por dispositivo
    async function cargarMonitoreo() {
        texto.textContent = "Cargando lecturas…";
        try {
            const datos = await api("/api/monitoreo");
            pintarMonitoreo(datos.datos || []);
        } catch (error) {
            texto.textContent = "No se pudieron cargar las lecturas.";
            tabla.replaceChildren(filaVacia(6, error.message));
        }
    }

    function pintarMonitoreo(lecturas) {
        tabla.replaceChildren();
        const lista = porId("listaDispositivos");
        lista.replaceChildren();
        texto.textContent = lecturas.length === 1
            ? "1 dispositivo con lecturas."
            : `${lecturas.length} dispositivos con lecturas.`;

        if (lecturas.length === 0) {
            tabla.appendChild(filaVacia(6, "Todavía no hay lecturas de tus dispositivos."));
            return;
        }

        lecturas.forEach(l => {
            const fila = document.createElement("tr");
            fila.appendChild(celda(l.nombre));
            fila.appendChild(celda(l.tipo_disp));
            fila.appendChild(celda(l.id_pub_dispositivo));
            fila.appendChild(celda(fecha(l.fecha_generacion)));
            const tdValores = celda(valores(l.payload));
            tdValores.className = "valores-lectura";
            fila.appendChild(tdValores);

            const tdAccion = document.createElement("td");
            const boton = elemento("button", "table-button", "Ver mediciones");
            boton.type = "button";
            boton.onclick = () => elegirDispositivo(l.id_pub_dispositivo, l.payload);
            tdAccion.appendChild(boton);
            fila.appendChild(tdAccion);
            tabla.appendChild(fila);

            const opcion = document.createElement("option");
            opcion.value = l.id_pub_dispositivo;
            opcion.label = `${l.nombre} (${l.tipo_disp})`;
            lista.appendChild(opcion);
        });

        // Precargar solo el primer ID de dispositivo si aún no se eligió uno (sin autorrellenar Campo)
        if (!porId("dispositivoId").value && lecturas.length > 0) {
            porId("dispositivoId").value = lecturas[0].id_pub_dispositivo;
            if (consulta === "alertas") {
                mostrarGuiaAlertas();
            }
        }
    }

    function mostrarGuiaAlertas() {
        const id = porId("dispositivoId").value;
        mensaje(
            id
                ? `Dispositivo ${id} listo. Escribe el campo del payload (ej. temperatura) y un Mínimo y/o Máximo, luego pulsa Consultar.`
                : "Elige un dispositivo, escribe el campo (ej. temperatura) y un Mínimo y/o Máximo, luego pulsa Consultar."
        );
    }

    function elegirDispositivo(id) {
        porId("dispositivoId").value = id;
        porId("mediciones").scrollIntoView({ behavior: "smooth" });
        if (consulta === "alertas") {
            mostrarGuiaAlertas();
        } else {
            mensaje(`Dispositivo ${id} seleccionado. Elige la pestaña, llena los filtros y pulsa Consultar.`);
        }
    }

    //pestañas de consulta
    function elegirConsulta(nueva) {
        const anterior = consulta;
        consulta = nueva;
        document.querySelectorAll(".tab-consulta").forEach(b => {
            b.classList.toggle("activa", b.dataset.consulta === nueva);
            b.setAttribute("aria-selected", b.dataset.consulta === nueva ? "true" : "false");
        });
        document.querySelectorAll("[data-para]").forEach(el => {
            el.hidden = !el.dataset.para.split(" ").includes(nueva);
        });
        const campoInput = porId("campo");
        if (nueva === "consumo" && anterior !== "consumo") {
            campoInput.value = "";
        } else if (anterior === "consumo" && nueva !== "consumo") {
            campoInput.value = "";
        }
        if (nueva === "consumo") {
            campoInput.placeholder = "consumo_kwh (por defecto)";
        } else {
            campoInput.placeholder = "Ej. temperatura";
        }
        resultado.replaceChildren();
        if (nueva === "alertas") {
            mostrarGuiaAlertas();
        }
    }

    document.querySelectorAll(".tab-consulta").forEach(b => {
        b.addEventListener("click", () => elegirConsulta(b.dataset.consulta));
    });

    //armar la consulta
    function cuerpoConsulta() {
        const cuerpo = {};
        // datetime-local no trae zona: se convierte a ISO en UTC, como pide el backend.
        ["desde", "hasta"].forEach(id => {
            const valor = porId(id).value;
            if (valor) cuerpo[id] = new Date(valor).toISOString();
        });
        const limite = porId("limite").value;
        if (limite) cuerpo.limite = Number(limite);

        if (consulta !== "historial") {
            const campo = porId("campo").value.trim();
            if (campo) cuerpo.campo = campo;
        }
        if (consulta === "alertas") {
            ["minimo", "maximo"].forEach(id => {
                const valor = porId(id).value;
                if (valor !== "") cuerpo[id] = Number(valor);
            });
        }
        if (consulta === "consumo") {
            cuerpo.modo = porId("modo").value;
            const factor = porId("factor").value;
            if (factor !== "") cuerpo.factor = Number(factor);
        }
        return cuerpo;
    }

    async function consultarMediciones() {
        const id = porId("dispositivoId").value;
        if (!id) {
            mensaje("Escribe el ID público del dispositivo.", true);
            return;
        }
        botonConsultar.disabled = true;
        mensaje("Consultando…");
        try {
            const datos = await api(`/api/mediciones/${encodeURIComponent(id)}/${consulta}`, {
                metodo: "POST",
                cuerpo: cuerpoConsulta()
            });
            pintarResultado(datos);
        } catch (error) {
            mensaje(error.message, true);
        } finally {
            botonConsultar.disabled = false;
        }
    }

    formulario.addEventListener("submit", async evento => {
        evento.preventDefault();
        await consultarMediciones();
    });

    //mostrar resultados
    function pintarResultado(datos) {
        resultado.replaceChildren();

        if (consulta === "historial") {
            resultado.appendChild(tarjetas([
                ["Lecturas", numero(datos.total, 0)],
                ["Dispositivo", datos.id_cliente],
            ]));
            resultado.appendChild(tablaDatos(
                ["Generada", "Recibida", "Valores"],
                (datos.datos || []).map(l => [fecha(l.fecha_generacion), fecha(l.fecha_recepcion), valores(l.payload)])
            ));
            if (datos.hay_mas) {
                resultado.appendChild(elemento("p", "mediciones-mensaje",
                    "Hay más lecturas en el periodo: reduce el rango de fechas o aumenta el máximo (hasta 1000)."));
            }
            return;
        }

        if (consulta === "resumen") {
            resultado.appendChild(tarjetas([
                ["Campo", datos.campo],
                ["Mínimo", numero(datos.minimo)],
                ["Máximo", numero(datos.maximo)],
                ["Promedio", numero(datos.promedio)],
                ["Último valor", numero(datos.ultimo)],
                ["Lecturas (válidas / total)", `${datos.valores_validos} / ${datos.total_lecturas}`],
            ]));
            if (datos.valores_validos === 0) {
                resultado.appendChild(elemento("p", "mediciones-mensaje",
                    `Ninguna lectura del periodo tiene un valor numérico en "${datos.campo}".`));
            }
            return;
        }

        if (consulta === "alertas") {
            resultado.appendChild(tarjetas([
                ["Campo", datos.campo],
                ["Mínimo permitido", numero(datos.minimo)],
                ["Máximo permitido", numero(datos.maximo)],
                ["Alertas", numero(datos.total_alertas, 0)],
            ]));
            const tipos = { bajo_minimo: "Bajo el mínimo", sobre_maximo: "Sobre el máximo" };
            resultado.appendChild(tablaDatos(
                ["Generada", "Valor", "Tipo"],
                (datos.datos || []).map(a => [fecha(a.fecha_generacion), numero(a.valor), tipos[a.tipo] || a.tipo])
            ));
            return;
        }

        if (consulta === "consumo") {
            const lista = [
                ["Campo", datos.campo],
                ["Modo", datos.modo === "contador" ? "Contador" : "Intervalos"],
                ["Consumo", `${numero(datos.consumo_kwh, 3)} kWh`],
                ["Lecturas (válidas / total)", `${datos.valores_validos} / ${datos.total_lecturas}`],
            ];
            if (datos.factor !== null && datos.factor !== undefined) {
                lista.push(["Valor calculado", `${numero(datos.valor_calculado)} (× ${numero(datos.factor, 4)})`]);
            }
            resultado.appendChild(tarjetas(lista));
        }
    }

    // arranque
    porId("recargarMonitoreo").onclick = cargarMonitoreo;

    function actualizarMenuLateral(esAlertas) {
        const linkMonitoreo = document.querySelector('.sidebar a.nav-link[href$="/monitoreo"]');
        const linkAlertas = document.querySelector('.sidebar a.nav-link[href$="/monitoreo#alertas"]');
        if (linkMonitoreo) linkMonitoreo.classList.toggle("active", !esAlertas);
        if (linkAlertas) linkAlertas.classList.toggle("active", esAlertas);
    }

    function abrirSeccionAlertas() {
        actualizarMenuLateral(true);
        elegirConsulta("alertas");
        porId("mediciones").scrollIntoView({ behavior: "smooth" });
        const minInput = porId("minimo");
        if (minInput) minInput.focus({ preventScroll: true });
    }

    function abrirSeccionMonitoreo() {
        actualizarMenuLateral(false);
        elegirConsulta("historial");
        window.scrollTo({ top: 0, behavior: "smooth" });
    }

    function aplicarHash() {
        if (window.location.hash === "#alertas") {
            abrirSeccionAlertas();
        } else {
            actualizarMenuLateral(false);
        }
    }

    window.addEventListener("hashchange", aplicarHash);

    const linkAlertasNav = document.querySelector('.sidebar a.nav-link[href$="/monitoreo#alertas"]');
    if (linkAlertasNav) {
        linkAlertasNav.addEventListener("click", evento => {
            evento.preventDefault();
            if (window.location.hash !== "#alertas") {
                history.replaceState(null, "", "/monitoreo#alertas");
            }
            abrirSeccionAlertas();
        });
    }

    const linkMonitoreoNav = document.querySelector('.sidebar a.nav-link[href$="/monitoreo"]');
    if (linkMonitoreoNav) {
        linkMonitoreoNav.addEventListener("click", evento => {
            evento.preventDefault();
            if (window.location.hash) {
                history.replaceState(null, "", "/monitoreo");
            }
            abrirSeccionMonitoreo();
        });
    }

    const parametros = new URLSearchParams(window.location.search);
    if (parametros.get("dispositivo")) {
        porId("dispositivoId").value = parametros.get("dispositivo");
    }
    if (window.location.hash === "#alertas") {
        abrirSeccionAlertas();
    } else {
        actualizarMenuLateral(false);
        elegirConsulta("historial");
    }
    cargarMonitoreo();
})();
