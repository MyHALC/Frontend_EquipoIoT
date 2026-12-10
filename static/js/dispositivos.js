(function () {
    const porId = id => document.getElementById(id);

    const modal = porId("modalRegistro");
    const formulario = porId("formDispositivo");
    const tabla = porId("tablaDispositivos");

    let dispositivos = [];
    // Cuentas a las que se puede asignar un dispositivo ("usuario-77" -> nombre).
    let cuentas = new Map();
    // Dispositivo abierto en la ventana "Asignar".
    let enAsignacion = null;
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

    function grupo(etiqueta, lista, tipo) {
        const optgroup = document.createElement("optgroup");
        optgroup.label = etiqueta;
        lista.forEach(c => {
            const clave = `${tipo}-${c.id_pub}`;
            cuentas.set(clave, c.nombre_completo || c.correo);
            const opcion = document.createElement("option");
            opcion.value = clave;
            opcion.textContent = `${c.nombre_completo || c.usuario} · ${c.correo}`;
            optgroup.appendChild(opcion);
        });
        return optgroup;
    }

    async function cargarCuentas() {
        // GET /api/cuentas-asignables -> /api/usuarios/listar_usuarios y, para el máster,
        // /api/administradores/listar_administradores.
        try {
            const datos = await api("/api/cuentas-asignables");
            document.querySelectorAll(".selector-cuentas").forEach(selector => {
                if (datos.usuarios.length) selector.appendChild(grupo("Usuarios", datos.usuarios, "usuario"));
                if (datos.administradores.length) {
                    selector.appendChild(grupo("Administradores", datos.administradores, "administrador"));
                }
            });
            if (cuentas.size === 0) {
                porId("avisoAsignacion").textContent = "No hay cuentas activas para asignar.";
            }
        } catch (error) {
            porId("avisoAsignacion").textContent = `No se pudieron cargar las cuentas: ${error.message}`;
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
            acciones.appendChild(botonTabla("Asignar", () => abrirAsignar(dispositivo)));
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
                // Asignación opcional al registrar ("usuario-77" o "administrador-103").
                const asignarA = porId("cuentaAsignada").value;
                if (asignarA) {
                    cuerpo.asignar_a = asignarA;
                }
                const nuevo = await api("/api/dispositivos", {
                    metodo: "POST",
                    cuerpo
                });
                dispositivos.push(nuevo);
                const destino = nuevo.asignacion
                    ? ` y se asignó a ${cuentas.get(asignarA) || asignarA}`
                    : "";
                alert(`Dispositivo registrado${destino}.\n` +
                      (nuevo.aviso ? `${nuevo.aviso}\n` : "") +
                      `ID público para iniciar sesión como dispositivo: ${nuevo.id}`);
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
        // La asignación solo se hace al registrar (el backend no tiene endpoint para reasignar).
        porId("bloqueAsignacion").hidden = Boolean(dispositivo);
        porId("cuentaAsignada").value = "";
        modal.style.display = "flex";
    }

    // Asignar un dispositivo ya registrado
    // GET  /api/dispositivos/<id>/asignaciones -> POST /api/dispositivos/{id_pub}/asignaciones
    // POST /api/dispositivos/<id>/asignar      -> POST /api/dispositivos/{id_pub}/asignar

    function lineaAsignacion(cuenta, tipo) {
        const li = document.createElement("li");
        const texto = document.createElement("span");
        texto.textContent = `${cuenta.nombre_completo || cuenta.usuario} · ${cuenta.correo}`;
        const detalle = document.createElement("small");
        detalle.textContent = tipo === "usuario" ? "  Usuario"
            : (cuenta.registro ? "  Administrador (lo registró)" : "  Administrador");
        texto.appendChild(detalle);
        li.appendChild(texto);
        // Quien lo registró no se puede quitar: es parte de la identidad del dispositivo.
        if (!cuenta.registro) {
            li.appendChild(botonTabla("Quitar", () => cambiarAsignacion(`${tipo}-${cuenta.id_pub}`, false)));
        }
        return li;
    }

    async function cargarAsignaciones() {
        const lista = porId("listaAsignaciones");
        try {
            const datos = await api(`/api/dispositivos/${enAsignacion.id}/asignaciones`);
            lista.replaceChildren(
                ...datos.administradores.map(c => lineaAsignacion(c, "administrador")),
                ...datos.usuarios.map(c => lineaAsignacion(c, "usuario"))
            );
            if (!lista.children.length) {
                const li = document.createElement("li");
                li.textContent = "Sin asignaciones.";
                lista.appendChild(li);
            }
        } catch (error) {
            const li = document.createElement("li");
            li.textContent = error.message;
            lista.replaceChildren(li);
        }
    }

    async function cambiarAsignacion(asignarA, activo) {
        try {
            await api(`/api/dispositivos/${enAsignacion.id}/asignar`, {
                metodo: "POST",
                cuerpo: { asignar_a: asignarA, activo }
            });
            await cargarAsignaciones();
        } catch (error) {
            alert(error.message);
        }
    }

    function abrirAsignar(dispositivo) {
        enAsignacion = dispositivo;
        porId("descripcionAsignar").textContent =
            `${dispositivo.identificador} · ID público ${dispositivo.id}`;
        porId("cuentaAsignar").value = "";
        porId("modalAsignar").style.display = "flex";
        cargarAsignaciones();
    }

    function cerrarAsignar() {
        porId("modalAsignar").style.display = "none";
        enAsignacion = null;
    }

    porId("formAsignar").addEventListener("submit", async evento => {
        evento.preventDefault();
        const asignarA = porId("cuentaAsignar").value;
        if (!asignarA) return;
        const boton = evento.target.querySelector("button[type='submit']");
        boton.disabled = true;
        await cambiarAsignacion(asignarA, true);
        porId("cuentaAsignar").value = "";
        boton.disabled = false;
    });

    porId("cerrarAsignar").onclick = cerrarAsignar;
    porId("cancelarAsignar").onclick = cerrarAsignar;

    porId("abrirFormulario").onclick = () => abrirFormulario();
    porId("cerrarFormulario").onclick = cerrarFormulario;
    porId("cancelarFormulario").onclick = cerrarFormulario;

    filtrarTabla(porId("buscarDispositivo"), tabla);
    cargarCuentas().then(cargar);
})();
