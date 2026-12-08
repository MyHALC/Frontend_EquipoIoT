(function () {
    const porId = id => document.getElementById(id);

    const modal = porId("modalRegistro");
    const formulario = porId("formDispositivo");
    const tabla = porId("tablaDispositivos");

    let dispositivos = [];
    // null = el formulario registra uno nuevo; un dispositivo = el formulario lo edita.
    let enEdicion = null;

    async function cargar() {
        try {
            dispositivos = await api("/api/dispositivos");
            pintar();
        } catch (error) {
            tabla.replaceChildren(filaVacia(5, error.message));
        }
    }

    function pintar() {
        tabla.replaceChildren();

        if (dispositivos.length === 0) {
            tabla.appendChild(filaVacia(5, "Todavía no hay registros."));
        }

        dispositivos.forEach(dispositivo => {
            const fila = document.createElement("tr");

            fila.appendChild(celda(dispositivo.identificador));
            fila.appendChild(celda(dispositivo.zona));
            fila.appendChild(celda(dispositivo.descripcion));
            fila.appendChild(celdaEstado(dispositivo.estado));

            // Acciones: activar/desactivar, editar y ver sus mediciones.
            const acciones = celdaAccion(dispositivo.estado, () => cambiarEstado(dispositivo));
            acciones.appendChild(botonTabla("Editar", () => abrirFormulario(dispositivo)));
            acciones.appendChild(botonTabla("Mediciones", () => {
                window.location.href = `/monitoreo?dispositivo=${encodeURIComponent(dispositivo.id)}#mediciones`;
            }));
            fila.appendChild(acciones);

            tabla.appendChild(fila);
        });

        actualizarContadores();
    }

    function actualizarContadores() {
        const activos = dispositivos.filter(d => d.estado === "activo").length;
        const zonas = new Set(dispositivos.map(d => d.zona.toLowerCase()));

        porId("totalDispositivos").textContent = pad(dispositivos.length);
        porId("totalActivos").textContent = pad(activos);
        porId("totalInactivos").textContent = pad(dispositivos.length - activos);
        porId("totalZonas").textContent = pad(zonas.size);
    }

    function botonTabla(texto, alHacerClic) {
        const boton = document.createElement("button");
        boton.type = "button";
        boton.className = "table-button";
        boton.style.marginLeft = "6px";
        boton.textContent = texto;
        boton.onclick = alHacerClic;
        return boton;
    }

    async function cambiarEstado(dispositivo) {
        const nuevo = dispositivo.estado === "activo" ? "inactivo" : "activo";

        await api(`/api/dispositivos/${dispositivo.id}/estado`, {
            metodo: "PATCH",
            cuerpo: { estado: nuevo }
        });

        dispositivo.estado = nuevo;
        pintar();
    }

    formulario.addEventListener("submit", async evento => {
        evento.preventDefault();

        const enviar = formulario.querySelector("button[type='submit']");
        enviar.disabled = true;

        const cuerpo = {
            identificador: porId("identificador").value.trim(),
            zona: porId("zona").value.trim()
        };

        try {
            if (enEdicion) {
                // PATCH /api/dispositivos/<id>: el mini backend consume PATCH /api/dispositivos/{id_pub}.
                const actualizado = await api(`/api/dispositivos/${enEdicion.id}`, {
                    metodo: "PATCH",
                    cuerpo
                });
                Object.assign(enEdicion, actualizado);
            } else {
                const nuevo = await api("/api/dispositivos", {
                    metodo: "POST",
                    cuerpo
                });
                dispositivos.push(nuevo);
            }
            pintar();
            formulario.reset();
            cerrarFormulario();
        } catch (error) {
            alert(error.message);
        } finally {
            enviar.disabled = false;
        }
    });

    function cerrarFormulario() {
        modal.style.display = "none";
        enEdicion = null;
    }

    function abrirFormulario(dispositivo = null) {
        enEdicion = dispositivo;
        porId("tituloFormulario").textContent = dispositivo ? "Editar dispositivo" : "Registrar dispositivo";
        porId("descripcionFormulario").textContent = dispositivo
            ? `Cambia el nombre o el tipo del dispositivo ${dispositivo.id}.`
            : "Introduce la información del dispositivo.";
        porId("botonGuardar").textContent = dispositivo ? "Guardar cambios" : "Registrar";
        porId("identificador").value = dispositivo ? dispositivo.identificador : "";
        porId("zona").value = dispositivo ? dispositivo.zona : "";
        modal.style.display = "flex";
    }

    porId("abrirFormulario").onclick = () => abrirFormulario();
    porId("cerrarFormulario").onclick = cerrarFormulario;
    porId("cancelarFormulario").onclick = cerrarFormulario;

    filtrarTabla(porId("buscarDispositivo"), tabla);
    cargar();
})();
