"use strict";

const TOTAL_MAZMORRAS = 20;
const NUM = new Intl.NumberFormat("es-ES");

const DIFICULTADES = {
  facil: { nombre: "Fácil", clase: "facil" },
  normal: { nombre: "Normal", clase: "normal" },
  dificil: { nombre: "Difícil", clase: "dificil" },
  pesadilla: { nombre: "Pesadilla", clase: "pesadilla" },
};

const COLORES_CLASE = {
  Guerrera: "#ffd166",
  Maga: "#78a0ff",
  Arquera: "#6ff2a8",
  Tanque: "#d8b47a",
  Asesina: "#c084ff",
  Vampira: "#ff5f8f",
};

const RANKINGS = {
  puntaje: {
    insignia: "PUNTAJE",
    nota: "Top 10 por puntaje de una sola partida.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "dificultad", t: "DIFICULTAD", tipo: "dificultad" },
      { k: "valor", t: "PUNTOS", tipo: "valor" },
      { k: "oleada", t: "MAZMORRA", tipo: "mazmorra" },
      { k: "nivel", t: "NIVEL", tipo: "numero" },
      { k: "fecha", t: "FECHA", tipo: "fecha" },
    ],
  },
  oro: {
    insignia: "ORO",
    nota: "Oro acumulado sumando todas las partidas subidas.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "valor", t: "ORO TOTAL", tipo: "oro" },
      { k: "partidas", t: "PARTIDAS", tipo: "numero" },
      { k: "victorias", t: "VICTORIAS", tipo: "numero" },
    ],
  },
  oro_max: {
    insignia: "ORO MÁX.",
    nota: "Mayor cantidad de oro reunida en una sola partida.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "valor", t: "ORO EN PARTIDA", tipo: "oro" },
      { k: "puntaje", t: "PUNTOS", tipo: "valor" },
      { k: "fecha", t: "FECHA", tipo: "fecha" },
    ],
  },
  enemigos: {
    insignia: "ENEMIGOS",
    nota: "Total de enemigos eliminados en todas las partidas.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "valor", t: "ENEMIGOS", tipo: "valor" },
      { k: "partidas", t: "PARTIDAS", tipo: "numero" },
      { k: "victorias", t: "VICTORIAS", tipo: "numero" },
    ],
  },
  victorias: {
    insignia: "VICTORIAS",
    nota: "Cantidad de veces que completaron las 20 mazmorras.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "valor", t: "VICTORIAS", tipo: "valor" },
      { k: "partidas", t: "PARTIDAS", tipo: "numero" },
      { k: "puntaje", t: "MEJOR PUNTAJE", tipo: "valor" },
      { k: "oleada", t: "MAZMORRA MÁX.", tipo: "mazmorra" },
    ],
  },
  pesadillas: {
    insignia: "PESADILLAS",
    nota: "Victorias conseguidas en la dificultad Pesadilla.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "valor", t: "PESADILLAS", tipo: "valor" },
      { k: "partidas", t: "PARTIDAS", tipo: "numero" },
      { k: "puntaje", t: "MEJOR PUNTAJE", tipo: "valor" },
    ],
  },
  mazmorra: {
    insignia: "MAZMORRAS",
    nota: "Mayor mazmorra alcanzada en una partida.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "dificultad", t: "DIFICULTAD", tipo: "dificultad" },
      { k: "valor", t: "MAZMORRA", tipo: "mazmorra" },
      { k: "puntaje", t: "PUNTOS", tipo: "valor" },
      { k: "fecha", t: "FECHA", tipo: "fecha" },
    ],
  },
  nivel: {
    insignia: "NIVEL",
    nota: "Nivel más alto alcanzado en una partida.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "dificultad", t: "DIFICULTAD", tipo: "dificultad" },
      { k: "valor", t: "NIVEL", tipo: "valor" },
      { k: "puntaje", t: "PUNTOS", tipo: "valor" },
      { k: "fecha", t: "FECHA", tipo: "fecha" },
    ],
  },
  tiempo: {
    insignia: "TIEMPO",
    nota: "Menor tiempo empleado en completar las 20 mazmorras.",
    columnas: [
      { k: "nombre", t: "JUGADOR", tipo: "nombre" },
      { k: "clase", t: "CLASE", tipo: "clase" },
      { k: "dificultad", t: "DIFICULTAD", tipo: "dificultad" },
      { k: "valor", t: "TIEMPO", tipo: "tiempo" },
      { k: "puntaje", t: "PUNTOS", tipo: "valor" },
      { k: "fecha", t: "FECHA", tipo: "fecha" },
    ],
  },
};

const estado = {
  tipo: "puntaje",
  vistaCuenta: "login",
  sesion: null,
};

const $ = (id) => document.getElementById(id);

function crear(tag, clase, texto) {
  const el = document.createElement(tag);
  if (clase) el.className = clase;
  if (texto !== undefined && texto !== null) el.textContent = String(texto);
  return el;
}

function numero(valor) {
  const n = Number(valor);
  return Number.isFinite(n) ? NUM.format(n) : "—";
}

function tiempo(segundos) {
  const s = Math.max(0, Number(segundos) || 0);
  const min = Math.floor(s / 60);
  const seg = Math.floor(s % 60);
  return `${String(min).padStart(2, "0")}:${String(seg).padStart(2, "0")}`;
}

function dificultadInfo(clave) {
  return DIFICULTADES[String(clave || "normal").toLowerCase()] ||
    { nombre: String(clave || "Normal"), clase: "normal" };
}

function fechaCorta(fecha) {
  if (!fecha) return "—";
  return String(fecha).replace("T", " ").slice(0, 16);
}

function insigniaDificultad(clave) {
  const info = dificultadInfo(clave);
  const el = crear("span", `dificultad ${info.clase}`, info.nombre);
  return el;
}

function mostrarToast(texto, tipo = "") {
  const toast = $("toast");
  toast.textContent = texto;
  toast.className = `toast visible ${tipo}`.trim();
  window.clearTimeout(mostrarToast._timer);
  mostrarToast._timer = window.setTimeout(() => {
    toast.className = "toast";
  }, 3800);
}

async function api(ruta, opciones = {}) {
  const config = {
    method: opciones.method || "GET",
    credentials: "same-origin",
    headers: { Accept: "application/json" },
    ...opciones,
  };
  if (opciones.body !== undefined) {
    config.headers = {
      ...config.headers,
      "Content-Type": "application/json",
    };
  }
  const respuesta = await fetch(ruta, config);
  let datos = null;
  try {
    datos = await respuesta.json();
  } catch (error) {
    datos = null;
  }
  if (!respuesta.ok || (datos && datos.ok === false)) {
    const err = new Error(
      (datos && datos.error) || `Error del servidor (${respuesta.status}).`
    );
    err.status = respuesta.status;
    err.datos = datos;
    throw err;
  }
  return datos || { ok: true };
}

function marcarServidor(texto, estadoClase = "") {
  const el = $("estadoServidor");
  el.className = `estado-servidor ${estadoClase}`.trim();
  el.innerHTML = "";
  el.appendChild(crear("span", "punto"));
  el.appendChild(document.createTextNode(` ${texto}`));
}

/* ============================================================
   RESUMEN GLOBAL
   ============================================================ */
async function cargarResumen() {
  try {
    const datos = await api("/api/resumen");
    const r = datos.resumen || {};
    $("statJugadores").textContent = numero(r.jugadores);
    $("statPartidas").textContent = numero(r.partidas);
    $("statVictorias").textContent = numero(r.victorias);
    $("statPesadillas").textContent = numero(r.pesadillas);
    $("statOro").textContent = `$${numero(r.oro_total)}`;
    $("statMejor").textContent = numero(r.mejor_puntaje);
    marcarServidor("Servidor local conectado", "ok");
  } catch (error) {
    marcarServidor("Servidor local no disponible", "error");
    mostrarToast("No se pudo conectar con el servidor local.", "error");
  }
}

/* ============================================================
   VERSIONES, DESCARGA Y ACTUALIZACIONES
   ============================================================ */
function formatearBytes(bytes) {
  const valor = Number(bytes);
  if (!Number.isFinite(valor) || valor <= 0) return "—";
  const unidades = ["B", "KB", "MB", "GB"];
  let v = valor;
  let i = 0;
  while (v >= 1024 && i < unidades.length - 1) {
    v /= 1024;
    i += 1;
  }
  const decimales = i === 0 ? 0 : 1;
  return `${v.toFixed(decimales)} ${unidades[i]}`;
}

function fechaVersion(fecha) {
  if (!fecha) return "—";
  return String(fecha).replace("T", " ").slice(0, 10);
}

function renderHistorial(versiones, actual) {
  const lista = $("listaVersiones");
  lista.innerHTML = "";
  if (!Array.isArray(versiones) || versiones.length === 0) {
    lista.appendChild(crear("li", "cargando",
      "Todavía no hay versiones publicadas."));
    return;
  }
  for (const item of versiones) {
    const li = crear("li", "version-item");
    const cabecera = crear("div", "version-cabecera");
    const nombre = crear("strong", "", `v${item.version || "?"}`);
    cabecera.appendChild(nombre);
    if (String(item.version) === String(actual)) {
      cabecera.appendChild(crear("span", "insignia verde", "ACTUAL"));
    }
    cabecera.appendChild(crear("span", "version-fecha",
      fechaVersion(item.fecha)));
    li.appendChild(cabecera);

    if (item.notas) {
      li.appendChild(crear("p", "version-notas", item.notas));
    }

    const meta = crear("div", "version-meta");
    const partes = [];
    if (item.canal) partes.push(`Canal ${item.canal}`);
    const paquete = item.paquete || {};
    if (paquete.tam) partes.push(formatearBytes(paquete.tam));
    if (partes.length) {
      meta.appendChild(crear("span", "", partes.join(" · ")));
    }
    if (paquete.url) {
      const enlace = crear("a", "version-descarga", "DESCARGAR");
      enlace.href = paquete.url;
      if (paquete.nombre) enlace.download = paquete.nombre;
      meta.appendChild(enlace);
    }
    if (meta.childNodes.length) li.appendChild(meta);
    lista.appendChild(li);
  }
}

async function cargarVersion() {
  try {
    const datos = await api("/api/version");
    const manifiesto = datos.manifiesto || {};
    const versionPublicada = datos.version || manifiesto.version || "—";
    const paquete = manifiesto.paquete || null;
    const notas = manifiesto.notas || "Sin notas de cambio.";
    const canal = manifiesto.canal || "—";

    $("versionActual").textContent = `v${versionPublicada}`;
    $("metaVersion").textContent = `v${versionPublicada}`;
    $("metaFecha").textContent = fechaVersion(manifiesto.fecha);
    $("metaCanal").textContent = canal;
    $("versionNotas").textContent = notas;

    const boton = $("botonDescarga");
    if (paquete && paquete.url) {
      boton.href = paquete.url;
      if (paquete.nombre) boton.download = paquete.nombre;
      boton.textContent = `DESCARGAR v${versionPublicada} (ZIP)`;
      boton.removeAttribute("aria-disabled");
      boton.classList.remove("deshabilitado");
      $("metaTamano").textContent = formatearBytes(paquete.tam);
      $("metaHash").textContent = paquete.sha256 || "—";
      $("metaHash").title = paquete.sha256 || "";
      $("ayudaDescarga").innerHTML =
        "Descomprime el ZIP y abre <strong>RescatenAlFemboy.exe</strong>. " +
        "También puedes actualizar desde el juego: menú principal → " +
        "<strong>Actualizaciones</strong>.";
    } else {
      boton.href = "#";
      boton.removeAttribute("download");
      boton.textContent = "DESCARGA NO DISPONIBLE AÚN";
      boton.setAttribute("aria-disabled", "true");
      boton.classList.add("deshabilitado");
      $("metaTamano").textContent = "—";
      $("metaHash").textContent = "—";
      $("ayudaDescarga").innerHTML =
        "El ejecutable todavía no se ha compilado en este servidor. " +
        "Ejecuta <code>python compilar.py</code> para generarlo.";
    }

    const android = manifiesto.android || null;
    const botonA = $("botonDescargaAndroid");
    if (botonA) {
      if (android && android.url) {
        botonA.href = android.url;
        const esExterno = /^https?:\/\//i.test(android.url);
        if (esExterno) {
          botonA.target = "_blank";
          botonA.rel = "noopener noreferrer";
          botonA.removeAttribute("download");
          botonA.textContent = `DESCARGAR APK (GitHub) v${android.version || versionPublicada}`;
          $("ayudaAndroid").innerHTML =
            "Te llevar&aacute; a GitHub para descargar el APK. " +
            "Si el repo es privado, debes iniciar sesi&oacute;n en GitHub.";
        } else {
          botonA.removeAttribute("target");
          botonA.removeAttribute("rel");
          if (android.nombre) botonA.download = android.nombre;
          botonA.textContent = `DESCARGAR APK v${android.version || versionPublicada}`;
          $("ayudaAndroid").innerHTML =
            "Descarga el APK, &aacute;brelo en tu tel&eacute;fono y permite " +
            "<strong>Instalar apps desconocidas</strong> si Android lo pide.";
        }
        botonA.removeAttribute("aria-disabled");
        botonA.classList.remove("deshabilitado");
        $("androidVersion").textContent = `v${android.version || versionPublicada}`;
        $("androidTamano").textContent = formatearBytes(android.tam);
        $("androidNombre").textContent = android.nombre || "-";
      } else {
        botonA.href = "#";
        botonA.removeAttribute("download");
        botonA.textContent = "APK NO DISPONIBLE A?N";
        botonA.setAttribute("aria-disabled", "true");
        botonA.classList.add("deshabilitado");
        $("androidVersion").textContent = "-";
        $("androidTamano").textContent = "-";
        $("androidNombre").textContent = "-";
        $("ayudaAndroid").textContent =
          "El APK todav\u00eda no est\u00e1 publicado en este servidor.";
      }
    }

    renderHistorial(datos.historial || [], versionPublicada);
  } catch (error) {
    $("versionActual").textContent = "v—";
    $("versionNotas").textContent =
      "No se pudo cargar la información de la versión.";
    $("metaVersion").textContent = "—";
    $("metaFecha").textContent = "—";
    $("metaTamano").textContent = "—";
    $("metaCanal").textContent = "—";
    $("metaHash").textContent = "—";
    const boton = $("botonDescarga");
    boton.href = "#";
    boton.removeAttribute("download");
    boton.textContent = "DESCARGA NO DISPONIBLE";
    boton.setAttribute("aria-disabled", "true");
    boton.classList.add("deshabilitado");
    $("ayudaDescarga").textContent =
      "No se pudo conectar con el servidor de versiones.";
    const botonA = $("botonDescargaAndroid");
    if (botonA) {
      botonA.href = "#";
      botonA.removeAttribute("download");
      botonA.textContent = "APK NO DISPONIBLE";
      botonA.setAttribute("aria-disabled", "true");
      botonA.classList.add("deshabilitado");
      const av=$("androidVersion"), at=$("androidTamano"), an=$("androidNombre"), aa=$("ayudaAndroid");
      if (av) av.textContent = "-";
      if (at) at.textContent = "-";
      if (an) an.textContent = "-";
      if (aa) aa.textContent = "No se pudo conectar con el servidor de versiones.";
    }
    renderHistorial([], "");
  }
}

/* ============================================================
   RANKINGS
   ============================================================ */
function valorCelda(fila, columna, tipoRanking) {
  const raw = fila[columna.k];
  switch (columna.tipo) {
    case "nombre":
      return crear("span", "nombre-jugador", raw || "Jugador");
    case "clase": {
      const el = crear("span", "", raw || "—");
      el.style.color = COLORES_CLASE[raw] || "#cbd5f5";
      el.style.fontWeight = "700";
      return el;
    }
    case "dificultad":
      return insigniaDificultad(raw);
    case "fecha":
      return crear("span", "", fechaCorta(raw));
    case "tiempo":
      return crear("span", "valor-destacado", tiempo(raw));
    case "mazmorra":
      return crear("span", "", `${Number(raw) || 0}/${TOTAL_MAZMORRAS}`);
    case "oro":
      return crear("span", "valor-destacado", `$${numero(raw)}`);
    case "numero":
      return crear("span", "", numero(raw));
    case "victoria":
      return crear("span", raw ? "valor-destacado" : "",
        raw ? "Sí" : "No");
    default:
      if (columna.k === "valor" || columna.k === "puntaje") {
        return crear("span", "valor-destacado", numero(raw));
      }
      return crear("span", "", raw === null || raw === undefined ? "—" : String(raw));
  }
}

function renderRanking(filas) {
  const config = RANKINGS[estado.tipo] || RANKINGS.puntaje;
  const cabecera = $("tablaCabecera");
  const cuerpo = $("tablaCuerpo");
  cabecera.innerHTML = "";
  cuerpo.innerHTML = "";
  $("insigniaRanking").textContent = config.insignia;
  $("notaRanking").textContent = config.nota;

  const filaCab = document.createElement("tr");
  filaCab.appendChild(crear("th", "", "#"));
  for (const columna of config.columnas) {
    filaCab.appendChild(crear("th", "", columna.t));
  }
  cabecera.appendChild(filaCab);

  if (!Array.isArray(filas) || filas.length === 0) {
    const fila = document.createElement("tr");
    const celda = crear("td", "vacio",
      "Todavía no hay resultados. Juega una partida y sube tu record.");
    celda.colSpan = config.columnas.length + 1;
    fila.appendChild(celda);
    cuerpo.appendChild(fila);
    return;
  }

  filas.forEach((fila, indice) => {
    const tr = document.createElement("tr");
    if (indice < 3) tr.classList.add(`podio-${indice + 1}`);
    const puesto = crear("td", "");
    puesto.appendChild(crear("span", "puesto", indice + 1));
    tr.appendChild(puesto);
    for (const columna of config.columnas) {
      const td = crear("td", "");
      td.appendChild(valorCelda(fila, columna, estado.tipo));
      tr.appendChild(td);
    }
    cuerpo.appendChild(tr);
  });
}

async function cargarRanking(tipo = estado.tipo) {
  estado.tipo = tipo;
  document.querySelectorAll("#pestanasRanking .pestana").forEach((boton) => {
    boton.classList.toggle("activa", boton.dataset.tipo === estado.tipo);
  });
  try {
    const datos = await api(
      `/api/leaderboard?tipo=${encodeURIComponent(tipo)}&limite=10`
    );
    renderRanking(datos.filas || []);
  } catch (error) {
    renderRanking([]);
    $("notaRanking").textContent = "No se pudieron cargar los rankings.";
    mostrarToast(error.message, "error");
  }
}

/* ============================================================
   PARTIDAS RECIENTES
   ============================================================ */
function crearItemPartida(partida) {
  const li = document.createElement("li");
  const punto = crear("span", "punto-clase");
  punto.style.color = COLORES_CLASE[partida.clase] || "#a77bff";
  punto.style.background = COLORES_CLASE[partida.clase] || "#a77bff";
  li.appendChild(punto);

  const detalle = crear("div", "detalle");
  const titulo = crear("strong", "", partida.nombre || "Jugador");
  const info = dificultadInfo(partida.dificultad).nombre;
  const extras = [
    partida.clase || "?",
    info,
    `Mazmorra ${Number(partida.oleada) || 0}/${TOTAL_MAZMORRAS}`,
    partida.victoria ? "Victoria" : fechaCorta(partida.fecha),
  ];
  detalle.appendChild(titulo);
  detalle.appendChild(crear("small", "", extras.join(" · ")));
  li.appendChild(detalle);
  li.appendChild(crear("span", "puntaje", numero(partida.puntaje)));
  return li;
}

async function cargarRecientes() {
  const lista = $("listaRecientes");
  try {
    const datos = await api("/api/partidas?limite=8");
    lista.innerHTML = "";
    const filas = datos.filas || [];
    if (filas.length === 0) {
      const li = crear("li", "cargando",
        "Aún no hay partidas subidas desde el juego.");
      lista.appendChild(li);
      return;
    }
    for (const partida of filas) {
      lista.appendChild(crearItemPartida(partida));
    }
  } catch (error) {
    lista.innerHTML = "";
    lista.appendChild(crear("li", "cargando",
      "No se pudo cargar la actividad reciente."));
  }
}

/* ============================================================
   CUENTA
   ============================================================ */
function mostrarAviso(texto, tipo = "") {
  const aviso = $("avisoCuenta");
  aviso.textContent = texto;
  aviso.className = `aviso ${tipo}`.trim();
}

function alternarVistaCuenta(vista) {
  estado.vistaCuenta = vista;
  document.querySelectorAll("#pestanasCuenta .pestana").forEach((boton) => {
    boton.classList.toggle("activa", boton.dataset.vista === vista);
  });
  const esRegistro = vista === "registro";
  $("campoNombreContenedor").hidden = !esRegistro;
  $("botonCuenta").textContent = esRegistro ? "Crear cuenta" : "Entrar";
  mostrarAviso(
    esRegistro
      ? "Crea la cuenta desde la web o desde el juego. Si la creas aquí, deberás iniciar sesión una vez en el juego para activarla."
      : "Para entrar en la web, la cuenta debe haberse creado o activado iniciando sesión una vez desde el juego."
  );
}

function mostrarInvitado() {
  estado.sesion = null;
  $("zonaInvitado").hidden = false;
  $("zonaPerfil").hidden = true;
  $("cuentaSubtitulo").textContent = "Inicia sesión para ver tu perfil.";
}

function crearItemPerfil(partida) {
  const li = document.createElement("li");
  const punto = crear("span", "punto-clase");
  punto.style.color = COLORES_CLASE[partida.clase] || "#a77bff";
  punto.style.background = COLORES_CLASE[partida.clase] || "#a77bff";
  li.appendChild(punto);
  const detalle = crear("div", "detalle");
  detalle.appendChild(crear("strong", "",
    `${partida.clase || "?"} · ${dificultadInfo(partida.dificultad).nombre}`));
  detalle.appendChild(crear("small", "",
    `Nivel ${partida.nivel || 1} · Mazmorra ${partida.oleada || 0}/${TOTAL_MAZMORRAS} · ${fechaCorta(partida.fecha)}`));
  li.appendChild(detalle);
  li.appendChild(crear("span", "puntaje", numero(partida.puntaje)));
  return li;
}

function mostrarPerfil(usuario) {
  estado.sesion = usuario;
  $("zonaInvitado").hidden = true;
  $("zonaPerfil").hidden = false;
  $("cuentaSubtitulo").textContent = "Tu progreso compartido con el juego.";
  $("perfilNombre").textContent = usuario.nombre || "Jugador";
  $("perfilEmail").textContent = usuario.email || "";
  $("perfilAvatar").textContent = (usuario.nombre || "J").trim().charAt(0);
  const verificada = Boolean(usuario.verificado);
  $("perfilEstado").textContent = verificada ? "VERIFICADA" : "PENDIENTE";
  $("perfilEstado").className = `insignia ${verificada ? "verde" : "roja"}`;
  $("perfilPartidas").textContent = numero(usuario.partidas);
  $("perfilMejor").textContent = numero(usuario.mejor_puntaje);
  $("perfilOro").textContent = `$${numero(usuario.oro_total)}`;
  $("perfilEnemigos").textContent = numero(usuario.enemigos_totales);
  $("perfilMazmorra").textContent =
    `${Number(usuario.mazmorra_max) || 0}/${TOTAL_MAZMORRAS}`;
  $("perfilNivel").textContent = numero(usuario.nivel_max);
  $("perfilVictorias").textContent = numero(usuario.victorias);
  $("perfilPesadillas").textContent = numero(usuario.pesadillas);

  const lista = $("perfilPartidasLista");
  lista.innerHTML = "";
  const partidas = usuario.ultimas_partidas || [];
  if (partidas.length === 0) {
    lista.appendChild(crear("li", "cargando",
      "Todavía no subiste partidas desde el juego."));
  } else {
    for (const partida of partidas) {
      lista.appendChild(crearItemPerfil(partida));
    }
  }
}

async function cargarSesion() {
  try {
    const datos = await api("/api/yo");
    if (datos.usuario) {
      mostrarPerfil(datos.usuario);
    } else {
      mostrarInvitado();
    }
  } catch (error) {
    if (error.status !== 401) {
      mostrarToast(error.message, "error");
    }
    mostrarInvitado();
  }
}

async function enviarFormulario(evento) {
  evento.preventDefault();
  const email = $("campoEmail").value.trim();
  const password = $("campoPassword").value;
  const nombre = $("campoNombre").value.trim();
  const boton = $("botonCuenta");
  const eraRegistro = estado.vistaCuenta === "registro";
  boton.disabled = true;
  boton.textContent = "Procesando…";
  try {
    if (eraRegistro) {
      const datos = await api("/api/registro", {
        method: "POST",
        body: JSON.stringify({ email, password, nombre }),
      });
      mostrarAviso(
        (datos.mensaje || "Cuenta creada.") +
        " Inicia sesión una vez desde el juego para activarla.",
        "ok"
      );
      mostrarToast("Cuenta creada. Actívala desde el juego.", "ok");
      alternarVistaCuenta("login");
      $("campoEmail").value = email;
      $("campoPassword").value = "";
      mostrarAviso(
        "Cuenta creada. Inicia sesión una vez desde el juego para activarla; después podrás entrar aquí.",
        "ok"
      );
    } else {
      const datos = await api("/api/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      const usuario = datos.usuario || {};
      mostrarPerfil(usuario);
      mostrarToast("Sesión iniciada. ¡Bienvenido!", "ok");
      $("campoPassword").value = "";
      await Promise.all([cargarRecientes(), cargarResumen()]);
    }
  } catch (error) {
    mostrarAviso(error.message, "error");
    mostrarToast(error.message, "error");
  } finally {
    boton.disabled = false;
    boton.textContent = estado.vistaCuenta === "registro"
      ? "Crear cuenta"
      : "Entrar";
  }
}

async function cerrarSesion() {
  try {
    await api("/api/logout", { method: "POST", body: "{}" });
  } catch (error) {
    // La sesión local se limpia igualmente en la interfaz.
  }
  mostrarInvitado();
  alternarVistaCuenta("login");
  mostrarAviso(
    "Sesión cerrada. Para volver a entrar, usa la cuenta verificada en el juego.",
    "ok"
  );
  mostrarToast("Sesión cerrada.", "ok");
}

/* ============================================================
   EVENTOS E INICIO
   ============================================================ */
function conectarEventos() {
  document.querySelectorAll("#pestanasRanking .pestana").forEach((boton) => {
    boton.addEventListener("click", () => cargarRanking(boton.dataset.tipo));
  });

  document.querySelectorAll("#pestanasCuenta .pestana").forEach((boton) => {
    boton.addEventListener("click", () => alternarVistaCuenta(boton.dataset.vista));
  });

  $("formCuenta").addEventListener("submit", enviarFormulario);
  $("botonSalir").addEventListener("click", cerrarSesion);

  $("botonDescarga").addEventListener("click", (evento) => {
    if (evento.currentTarget.getAttribute("aria-disabled") === "true") {
      evento.preventDefault();
      mostrarToast(
        "La descarga no está disponible todavía. Compila el juego con compilar.py.",
        "error"
      );
    }
  });

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      cargarResumen();
      cargarRanking();
      cargarRecientes();
      cargarVersion();
    }
  });
}

async function iniciar() {
  conectarEventos();
  alternarVistaCuenta("login");
  await Promise.allSettled([
    cargarResumen(),
    cargarRanking("puntaje"),
    cargarRecientes(),
    cargarSesion(),
    cargarVersion(),
  ]);
}

iniciar();
