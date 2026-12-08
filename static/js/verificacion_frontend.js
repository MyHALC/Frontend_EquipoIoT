/**
 * Cliente Frontend (Web Crypto API) para armar, cifrar y firmar peticiones hacia FastAPI.
 * Repositorio: Frontend_EquipoIoT (rama Frontend_Raul).
 */
(function (root, factory) {
    if (typeof module === "object" && module.exports) {
        module.exports = factory();
    } else {
        root.VerificacionFrontend = factory();
    }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    const encoder = new TextEncoder();

    function bytesABase64Url(bytes) {
        const arr = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
        let bin = "";
        for (let i = 0; i < arr.length; i++) bin += String.fromCharCode(arr[i]);
        return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
    }

    function aBytes(valor) {
        if (valor instanceof Uint8Array) return valor;
        const limpio = String(valor).trim();
        if (/^[0-9a-fA-F]{64}$/.test(limpio)) {
            const out = new Uint8Array(32);
            for (let i = 0; i < 32; i++) out[i] = parseInt(limpio.slice(i * 2, i * 2 + 2), 16);
            return out;
        }
        const bin = atob(limpio);
        const out = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
        return out;
    }

    function generarSal(tamanoBytes = 16) {
        const buf = new Uint8Array(tamanoBytes);
        globalThis.crypto.getRandomValues(buf);
        return bytesABase64Url(buf);
    }

    function normalizarOperacion(metodo, ruta) {
        let m = metodo;
        let r = ruta;
        if (r === undefined || r === null) {
            const p = String(metodo).trim().split(/\s+/, 2);
            m = p[0];
            r = p[1];
        }
        let rutaNorm = String(r).split("?")[0].trim();
        if (rutaNorm.length > 1) rutaNorm = rutaNorm.replace(/\/+$/, "");
        return `${String(m).trim().toUpperCase()} ${rutaNorm}`;
    }

    /** Cifra un objeto JSON con AES-256-GCM en formato `s1.<iv>.<ct>`. */
    async function cifrarPayloadAesGcm(llaveApp, payloadObj) {
        const iv = new Uint8Array(12);
        globalThis.crypto.getRandomValues(iv);
        const key = await globalThis.crypto.subtle.importKey(
            "raw", aBytes(llaveApp), { name: "AES-GCM" }, false, ["encrypt"]
        );
        const ct = await globalThis.crypto.subtle.encrypt(
            { name: "AES-GCM", iv },
            key,
            encoder.encode(JSON.stringify(payloadObj))
        );
        return `s1.${bytesABase64Url(iv)}.${bytesABase64Url(new Uint8Array(ct))}`;
    }

    /** Calcula HMAC-SHA256 sobre v2|id_ses_app|tipo_app|operacion|id_c|pl_c|sal. */
    async function calcularCodigoHmacApp({ llaveApp, idSesApp, tipoApp, operacion, idC, plC, sal }) {
        const opNorm = normalizarOperacion(operacion);
        const msg = `v2|${String(idSesApp).trim().toLowerCase()}|${String(tipoApp).trim().toLowerCase()}|${opNorm}|${String(idC).trim().toLowerCase()}|${String(plC).trim()}|${String(sal).trim()}`;

        const hmacKey = await globalThis.crypto.subtle.importKey(
            "raw", aBytes(llaveApp), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]
        );
        const firma = new Uint8Array(await globalThis.crypto.subtle.sign("HMAC", hmacKey, encoder.encode(msg)));
        return Array.from(firma, (b) => b.toString(16).padStart(2, "0")).join("");
    }

    function construirCabecerasApp({ idSesApp, origenApp = null, incluirJson = true, cabecerasExtra = {} }) {
        const headers = Object.assign({}, cabecerasExtra);
        if (incluirJson) headers["Content-Type"] = "application/json";
        if (idSesApp) headers["X-App-Session-Id"] = String(idSesApp).trim().toLowerCase();
        const origen = origenApp || (typeof window !== "undefined" && window.location ? window.location.origin : null);
        if (origen) headers["X-App-Origin"] = String(origen).trim().replace(/\/+$/, "").toLowerCase();
        return headers;
    }

    async function construirPaqueteVerificado({ llaveApp, idSesApp, tipoApp, metodo, ruta, idC, payload, plC = null, sal = null, origenApp = null }) {
        const salFinal = sal || generarSal();
        const operacion = normalizarOperacion(metodo, ruta);
        const plFinal = plC || await cifrarPayloadAesGcm(llaveApp, payload);
        const codigo = await calcularCodigoHmacApp({ llaveApp, idSesApp, tipoApp, operacion, idC, plC: plFinal, sal: salFinal });
        const body = {
            Id_c: idC,
            PL_c: plFinal,
            sal: salFinal,
            codigo,
            operacion,
            tipo_app_esperado: String(tipoApp).trim().toLowerCase(),
        };
        return { body, headers: construirCabecerasApp({ idSesApp, origenApp }), sal: salFinal };
    }

    async function enviarPeticionVerificada(urlBase, ruta, { metodo = "GET", cuerpo = undefined, idSesApp = null, origenApp = null, cabecerasExtra = {} } = {}) {
        const esFormData = typeof FormData !== "undefined" && cuerpo instanceof FormData;
        const tieneCuerpo = cuerpo !== undefined && cuerpo !== null;
        const headers = construirCabecerasApp({ idSesApp, origenApp, incluirJson: tieneCuerpo && !esFormData, cabecerasExtra });
        if (esFormData) headers["X-Requested-With"] = "XMLHttpRequest";

        const resp = await fetch(`${String(urlBase).replace(/\/+$/, "")}${ruta}`, {
            method: metodo.toUpperCase(),
            credentials: "include",
            headers,
            body: tieneCuerpo ? (esFormData ? cuerpo : JSON.stringify(cuerpo)) : undefined,
        });

        const datos = await resp.json().catch(() => null);
        if (!resp.ok) {
            const detalle = datos && datos.detail;
            const err = new Error((Array.isArray(detalle) ? detalle.map((e) => e.msg).join(", ") : detalle) || `Error HTTP ${resp.status}`);
            err.status = resp.status;
            throw err;
        }
        return datos;
    }

    return {
        generarSal,
        normalizarOperacion,
        cifrarPayloadAesGcm,
        calcularCodigoHmacApp,
        construirCabecerasApp,
        construirPaqueteVerificado,
        enviarPeticionVerificada,
    };
});
