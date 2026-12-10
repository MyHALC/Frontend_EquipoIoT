// Alta de aplicaciones (solo máster).
// POST /api/aplicaciones -> el mini backend consume POST /api/aplicaciones/registro/ cifrado.
(function () {
    const porId = id => document.getElementById(id);

    const modal = porId("modalRegistro");
    const formulario = porId("formAplicacion");
    const tabla = porId("tablaAplicaciones");

    // El backend no tiene un endpoint para listar aplicaciones: se muestran las de esta sesión.
    const aplicaciones = [];

    function pintar() {
        tabla.replaceChildren();

        if (aplicaciones.length === 0) {
            tabla.appendChild(filaVacia(5, "Todavía no registras aplicaciones en esta sesión."));
            return;
        }

        aplicaciones.forEach(app => {
            const fila = document.createElement("tr");
            fila.appendChild(celda(app.nombre));
            fila.appendChild(celda(app.tipo_app));
            fila.appendChild(celda(app.origen_cors));
            fila.appendChild(celda(String(app.id)));
            fila.appendChild(celdaEstado(app.estado));
            tabla.appendChild(fila);
        });
    }

    function abrirFormulario() {
        formulario.reset();
        modal.style.display = "flex";
    }

    function cerrarFormulario() {
        modal.style.display = "none";
    }

    formulario.addEventListener("submit", async evento => {
        evento.preventDefault();

        const enviar = formulario.querySelector("button[type='submit']");
        enviar.disabled = true;

        try {
            const nueva = await api("/api/aplicaciones", {
                metodo: "POST",
                cuerpo: {
                    nombre: porId("nombreAplicacion").value.trim(),
                    tipo_app: porId("tipoAplicacion").value,
                    origen_cors: porId("origenAplicacion").value.trim()
                }
            });
            aplicaciones.push(nueva);
            pintar();
            cerrarFormulario();
            alert(`Aplicación registrada.\nAPLICACION_ID=${nueva.id}`);
        } catch (error) {
            alert(error.message);
        } finally {
            enviar.disabled = false;
        }
    });

    porId("abrirFormulario").onclick = abrirFormulario;
    porId("cerrarFormulario").onclick = cerrarFormulario;
    porId("cancelarFormulario").onclick = cerrarFormulario;

    pintar();
})();
