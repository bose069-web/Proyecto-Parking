/* Tarraco Parkings · lector de matrículas con la cámara.
   Sin dependencias. El recorte que se manda a /ocr.php es solo el recuadro
   que se ve en pantalla; no se guarda ninguna imagen ni se sale de la web.
   Funciona en Chrome y Firefox de escritorio y de móvil, siempre por HTTPS. */
(function () {
    'use strict';

    var raiz = document.querySelector('[data-camara]');
    var video = document.getElementById('camara-video');
    if (!raiz || !video) {
        return;
    }

    var guia = document.getElementById('camara-guia');
    var placeholder = document.getElementById('camara-placeholder');
    var estadoEl = document.getElementById('camara-estado');
    var botonActivar = document.getElementById('btn-activar');
    var botonCambiar = document.getElementById('btn-cambiar');
    var botonApagar = document.getElementById('btn-apagar');
    var selectParking = document.getElementById('id_parking');
    var resultadoEl = document.getElementById('camara-resultado');
    var panel = document.getElementById('camara-panel');

    var csrf = raiz.getAttribute('data-csrf') || '';
    var PATRON = /^[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$/;
    var VENTANA_LECTURAS = 5000; // ms que vale una lectura para confirmar la matrícula

    var stream = null;
    var camaras = [];
    var indiceCamara = 0;
    var estado = 'apagada';       // apagada | buscando | enviando | resultado
    var generacion = 0;           // corta el bucle viejo cuando se reinicia
    var lecturas = [];            // [{matricula, t}]
    var ultimaCandidata = '';
    var canvas = document.createElement('canvas');
    var ctx = canvas.getContext('2d');

    function esperar(ms) {
        return new Promise(function (resolve) { window.setTimeout(resolve, ms); });
    }

    function crear(etiqueta, clase, texto) {
        var el = document.createElement(etiqueta);
        if (clase) { el.className = clase; }
        if (texto !== undefined && texto !== null) { el.textContent = String(texto); }
        return el;
    }

    function mostrarEstado(texto, tipo) {
        var clase = 'camara-estado' + (tipo ? ' camara-estado-' + tipo : '');
        if (estadoEl.textContent === texto && estadoEl.className === clase) {
            return;
        }
        estadoEl.textContent = texto;
        estadoEl.className = clase;
    }

    function vaciarPanel() {
        while (resultadoEl.firstChild) {
            resultadoEl.removeChild(resultadoEl.firstChild);
        }
    }

    function panelBuscando() {
        vaciarPanel();
        resultadoEl.appendChild(crear('div', 'empty camara-escaneando', 'Buscando una matrícula…'));
    }

    function panelEnviando(matricula) {
        vaciarPanel();
        resultadoEl.appendChild(crear('p', 'camara-placa', matricula));
        resultadoEl.appendChild(crear('p', 'hint', 'Matrícula leída. Registrando el movimiento…'));
    }

    function panelError(texto) {
        vaciarPanel();
        var aviso = crear('div', 'alert alert-danger', '');
        aviso.setAttribute('role', 'alert');
        aviso.appendChild(crear('strong', '', 'Sin resultado. '));
        aviso.appendChild(document.createTextNode(texto));
        resultadoEl.appendChild(aviso);
        resultadoEl.appendChild(botonNuevaLectura());
    }

    function botonNuevaLectura() {
        var boton = crear('button', 'btn btn-primary btn-block', 'Leer otra matrícula');
        boton.type = 'button';
        boton.addEventListener('click', function () {
            if (stream) {
                empezarBuscando();
            } else {
                activarCamara();
            }
        });
        return boton;
    }

    function mostrarResultado(datos, matriculaLeida, movimiento) {
        vaciarPanel();

        var ok = datos.ok === true;
        var matricula = datos.matricula || matriculaLeida;
        var titulo = ok
            ? (movimiento === 'SALIDA' ? 'Salida registrada' : 'Acceso autorizado')
            : 'Acceso denegado';

        resultadoEl.appendChild(crear('p', 'camara-placa', matricula));

        var alerta = crear('div', 'alert alert-' + (ok ? 'success' : 'danger'), '');
        alerta.setAttribute('role', ok ? 'status' : 'alert');
        alerta.appendChild(crear('strong', '', titulo + '. '));
        alerta.appendChild(document.createTextNode(datos.mensaje || ''));
        resultadoEl.appendChild(alerta);

        if (ok && datos.barrera) {
            var aviso = null;
            if (datos.barrera.enviada) {
                aviso = crear('div', 'alert alert-info', '');
                aviso.setAttribute('role', 'status');
                aviso.appendChild(crear('strong', '', 'Barrera. '));
                aviso.appendChild(document.createTextNode(datos.barrera.aviso || 'Orden de apertura enviada al puente MQTT.'));
            } else if (datos.barrera.configurada) {
                aviso = crear('div', 'alert alert-warning', '');
                aviso.setAttribute('role', 'status');
                aviso.appendChild(crear('strong', '', 'Barrera. '));
                aviso.appendChild(document.createTextNode(
                    datos.barrera.aviso || 'El movimiento se ha registrado, pero el puente no ha confirmado la orden de apertura.'
                ));
            } else {
                aviso = crear('div', 'note', '');
                aviso.appendChild(crear('strong', '', 'Barrera no configurada. '));
                aviso.appendChild(document.createTextNode(
                    'El movimiento se ha registrado; no hay puente MQTT al que avisar.'
                ));
            }
            resultadoEl.appendChild(aviso);
        }

        if (datos.reserva) {
            var dl = crear('dl', 'dl camara-datos', '');
            var filas = [
                ['Reserva', datos.reserva.codigo, 'mono'],
                ['Estado', datos.reserva.estado_texto || datos.reserva.estado, ''],
                ['Plaza', datos.reserva.plaza || 'Sin asignar', 'mono'],
                ['Entrada prevista', datos.reserva.entrada_prevista, ''],
                ['Salida prevista', datos.reserva.salida_prevista, '']
            ];
            filas.forEach(function (fila) {
                if (!fila[1]) { return; }
                var div = crear('div', '', '');
                div.appendChild(crear('dt', '', fila[0]));
                div.appendChild(crear('dd', fila[2], fila[1]));
                dl.appendChild(div);
            });
            resultadoEl.appendChild(dl);
        }

        if (datos.exceso) {
            var caja = crear('div', 'total-box camara-exceso', '');
            var lineas = [
                ['Exceso', datos.exceso.minutos + ' min'],
                ['Horas cobradas', datos.exceso.horas + ' h']
            ];
            lineas.forEach(function (linea) {
                var fila = crear('div', 'line', '');
                fila.appendChild(crear('span', '', linea[0]));
                fila.appendChild(crear('span', '', linea[1]));
                caja.appendChild(fila);
            });
            var grande = crear('div', 'grand', '');
            grande.appendChild(crear('span', '', 'Importe'));
            grande.appendChild(crear('span', '', datos.exceso.importe));
            caja.appendChild(grande);
            resultadoEl.appendChild(caja);
        }

        resultadoEl.appendChild(botonNuevaLectura());
    }

    function mensajeErrorCamara(err) {
        var nombre = err && err.name ? err.name : '';
        if (nombre === 'NotAllowedError' || nombre === 'PermissionDeniedError' || nombre === 'SecurityError') {
            return 'No se ha dado permiso para usar la cámara. En el navegador, pulsa el candado o el icono de la cámara junto a la dirección, permite la cámara y vuelve a pulsar «Activar cámara».';
        }
        if (nombre === 'NotFoundError' || nombre === 'DevicesNotFoundError') {
            return 'No se ha encontrado ninguna cámara en este dispositivo.';
        }
        if (nombre === 'NotReadableError' || nombre === 'TrackStartError' || nombre === 'AbortError') {
            return 'La cámara está ocupada por otra aplicación o no se puede abrir. Ciérrala y vuelve a intentarlo.';
        }
        if (nombre === 'OverconstrainedError' || nombre === 'ConstraintNotSatisfiedError') {
            return 'La cámara no acepta la configuración pedida. Prueba con «Cambiar cámara» o con otro navegador.';
        }
        return 'No se ha podido activar la cámara' + (err && err.message ? ': ' + err.message : '.');
    }

    function apagarPistas() {
        if (stream) {
            stream.getTracks().forEach(function (pista) { pista.stop(); });
        }
        stream = null;
        if (video.srcObject) {
            video.srcObject = null;
        }
    }

    async function refrescarCamaras() {
        try {
            var dispositivos = await navigator.mediaDevices.enumerateDevices();
            camaras = dispositivos.filter(function (d) { return d.kind === 'videoinput'; });
            if (camaras.length > 1) {
                botonCambiar.hidden = false;
                var pista = stream && stream.getVideoTracks()[0];
                var ajustes = pista && pista.getSettings ? pista.getSettings() : {};
                var actual = camaras.findIndex(function (c) { return c.deviceId === ajustes.deviceId; });
                if (actual >= 0) { indiceCamara = actual; }
            } else {
                botonCambiar.hidden = true;
            }
        } catch (e) {
            botonCambiar.hidden = true;
        }
    }

    async function activarCamara() {
        if (estado !== 'apagada' && estado !== 'resultado' && estado !== 'error') {
            return;
        }
        if (window.isSecureContext === false) {
            mostrarEstado('La cámara solo funciona en una página HTTPS. Entra con https:// y vuelve a intentarlo.', 'error');
            return;
        }
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            mostrarEstado('Este navegador no puede usar la cámara en esta página. Prueba con Chrome o Firefox actuales.', 'error');
            return;
        }

        botonActivar.disabled = true;
        mostrarEstado('Pidiendo permiso para la cámara…', 'info');
        try {
            var nuevo = null;
            try {
                nuevo = await navigator.mediaDevices.getUserMedia({
                    audio: false,
                    video: {
                        facingMode: { ideal: 'environment' },
                        width: { ideal: 1280 },
                        height: { ideal: 720 }
                    }
                });
            } catch (err) {
                // navegadores antiguos o webcams que no aceptan las restricciones ideal
                if (err && (err.name === 'OverconstrainedError' || err.name === 'ConstraintNotSatisfiedError')) {
                    nuevo = await navigator.mediaDevices.getUserMedia({ audio: false, video: true });
                } else {
                    throw err;
                }
            }
            stream = nuevo;
            video.srcObject = stream;
            video.hidden = false;
            placeholder.hidden = true;
            guia.hidden = false;
            botonActivar.hidden = true;
            botonApagar.hidden = false;
            try {
                await video.play();
            } catch (e) {
                // muted + playsinline + autoplay debería reproducir solo; si no,
                // la primera captura saldrá vacía y el bucle lo reintenta.
            }
            await refrescarCamaras();
            empezarBuscando();
        } catch (err) {
            apagarPistas();
            video.hidden = true;
            guia.hidden = true;
            placeholder.hidden = false;
            botonActivar.hidden = false;
            botonApagar.hidden = true;
            botonCambiar.hidden = true;
            mostrarEstado(mensajeErrorCamara(err), 'error');
        } finally {
            botonActivar.disabled = false;
        }
    }

    async function cambiarCamara() {
        if (!stream || camaras.length < 2) {
            return;
        }
        var siguiente = (indiceCamara + 1) % camaras.length;
        var dispositivo = camaras[siguiente];
        botonCambiar.disabled = true;
        // Se corta el bucle actual mientras se abre la otra cámara: si no,
        // seguiría mandando capturas de la cámara vieja durante el cambio.
        generacion += 1;
        estado = 'cambiando';
        mostrarEstado('Cambiando de cámara…', 'info');
        try {
            var nuevo = await navigator.mediaDevices.getUserMedia({
                audio: false,
                video: {
                    deviceId: { exact: dispositivo.deviceId },
                    width: { ideal: 1280 },
                    height: { ideal: 720 }
                }
            });
            apagarPistas();
            stream = nuevo;
            video.srcObject = stream;
            video.hidden = false;
            try {
                await video.play();
            } catch (e) {
                // igual que arriba
            }
            indiceCamara = siguiente;
            empezarBuscando();
        } catch (err) {
            mostrarEstado(mensajeErrorCamara(err), 'error');
            // La cámara anterior sigue viva: se reanuda la búsqueda con ella.
            if (stream) {
                estado = 'buscando';
                generacion += 1;
                bucle(generacion);
            }
        } finally {
            botonCambiar.disabled = false;
        }
    }

    function apagarCamara() {
        generacion += 1;
        estado = 'apagada';
        apagarPistas();
        video.hidden = true;
        guia.hidden = true;
        placeholder.hidden = false;
        botonActivar.hidden = false;
        botonActivar.textContent = 'Activar cámara';
        botonCambiar.hidden = true;
        botonApagar.hidden = true;
        mostrarEstado('Cámara apagada.', 'apagada');
    }

    function rectContenidoVideo() {
        var r = video.getBoundingClientRect();
        var vw = video.videoWidth;
        var vh = video.videoHeight;
        if (!vw || !vh) {
            return r;
        }
        // El vídeo se muestra con object-fit: contain (también si algún día se
        // le pone un max-height). Se calcula el rectángulo real de la imagen.
        var escala = Math.min(r.width / vw, r.height / vh);
        var w = vw * escala;
        var h = vh * escala;
        return {
            left: r.left + (r.width - w) / 2,
            top: r.top + (r.height - h) / 2,
            width: w,
            height: h
        };
    }

    function capturar() {
        if (!video.videoWidth || !video.videoHeight) {
            return Promise.resolve(null);
        }
        var rVideo = rectContenidoVideo();
        var rGuia = guia.getBoundingClientRect();
        if (rVideo.width <= 0 || rVideo.height <= 0 || rGuia.width <= 0 || rGuia.height <= 0) {
            return Promise.resolve(null);
        }

        var escalaX = video.videoWidth / rVideo.width;
        var escalaY = video.videoHeight / rVideo.height;
        var sx = (rGuia.left - rVideo.left) * escalaX;
        var sy = (rGuia.top - rVideo.top) * escalaY;
        var sw = rGuia.width * escalaX;
        var sh = rGuia.height * escalaY;

        sx = Math.max(0, Math.min(video.videoWidth - 1, sx));
        sy = Math.max(0, Math.min(video.videoHeight - 1, sy));
        sw = Math.max(8, Math.min(video.videoWidth - sx, sw));
        sh = Math.max(8, Math.min(video.videoHeight - sy, sh));

        // El lector reduce a 1200 px de ancho: más de 1000 en el recorte no aporta.
        var maxAncho = 1000;
        var factor = sw > maxAncho ? maxAncho / sw : 1;
        canvas.width = Math.max(1, Math.round(sw * factor));
        canvas.height = Math.max(1, Math.round(sh * factor));
        ctx.drawImage(video, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);

        return new Promise(function (resolve) {
            if (canvas.toBlob) {
                canvas.toBlob(function (blob) { resolve(blob); }, 'image/jpeg', 0.9);
                return;
            }
            // Navegadores muy antiguos sin canvas.toBlob.
            try {
                var datos = canvas.toDataURL('image/jpeg', 0.9);
                var bin = atob(datos.split(',')[1]);
                var bytes = new Uint8Array(bin.length);
                for (var i = 0; i < bin.length; i += 1) {
                    bytes[i] = bin.charCodeAt(i);
                }
                resolve(new Blob([bytes], { type: 'image/jpeg' }));
            } catch (e) {
                resolve(null);
            }
        });
    }

    async function leerJson(respuesta) {
        try {
            var tipo = respuesta.headers.get('Content-Type') || '';
            if (tipo.indexOf('application/json') === -1) {
                if (respuesta.redirected || respuesta.status === 401) {
                    return { ok: false, motivo: 'sin_sesion', mensaje: 'La sesión ha caducado. Recarga la página.' };
                }
                if (respuesta.status === 403) {
                    return { ok: false, motivo: 'csrf', mensaje: 'La sesión ha caducado. Recarga la página.' };
                }
                return null;
            }
            return await respuesta.json();
        } catch (e) {
            return null;
        }
    }

    function pararPorError(mensaje) {
        estado = 'error';
        mostrarEstado(mensaje, 'error');
        botonActivar.hidden = false;
        botonActivar.textContent = 'Reintentar';
    }

    function empezarBuscando() {
        if (!stream) {
            activarCamara();
            return;
        }
        generacion += 1;
        estado = 'buscando';
        lecturas = [];
        ultimaCandidata = '';
        botonActivar.hidden = true;
        botonApagar.hidden = false;
        mostrarEstado('Buscando una matrícula…', 'info');
        panelBuscando();
        bucle(generacion);
    }

    async function bucle(gen) {
        await esperar(300);
        while (estado === 'buscando' && gen === generacion) {
            if (document.hidden) {
                await esperar(800);
                continue;
            }

            var blob = await capturar();
            if (estado !== 'buscando' || gen !== generacion) {
                return;
            }
            if (!blob) {
                await esperar(300);
                continue;
            }

            var respuesta = null;
            try {
                var datos = new FormData();
                datos.append('_csrf', csrf);
                datos.append('foto', blob, 'captura.jpg');
                var r = await fetch('/ocr.php', {
                    method: 'POST',
                    body: datos,
                    credentials: 'same-origin',
                    headers: { 'Accept': 'application/json' }
                });
                respuesta = await leerJson(r);
            } catch (err) {
                if (gen !== generacion) { return; }
                mostrarEstado('No se ha podido conectar con el lector. Reintentando…', 'error');
                await esperar(1500);
                continue;
            }

            if (estado !== 'buscando' || gen !== generacion) {
                return;
            }

            if (!respuesta || respuesta.ok !== true) {
                var motivo = respuesta && respuesta.motivo ? respuesta.motivo : '';
                if (motivo === 'csrf' || motivo === 'sin_sesion' || motivo === 'sin_permiso') {
                    pararPorError((respuesta && respuesta.mensaje) || 'La sesión ha caducado. Recarga la página.');
                    return;
                }
                if (motivo === 'no_configurado' || motivo === 'servicio' || motivo === 'sin_curl') {
                    pararPorError((respuesta && respuesta.mensaje) || 'El lector no está disponible.');
                    return;
                }
                if (motivo === 'demasiadas') {
                    mostrarEstado((respuesta && respuesta.mensaje) || 'Demasiadas lecturas seguidas.', 'error');
                    await esperar(2500);
                    continue;
                }
                // Sin lectura: es lo normal mientras no hay matrícula delante.
                ultimaCandidata = '';
                mostrarEstado('Buscando una matrícula…', 'info');
                await esperar(200);
                continue;
            }

            var matricula = String(respuesta.matricula || '').toUpperCase();
            if (!PATRON.test(matricula)) {
                await esperar(150);
                continue;
            }

            if (matricula !== ultimaCandidata) {
                ultimaCandidata = matricula;
                mostrarEstado('Posible matrícula: ' + matricula + '…', 'info');
            }

            var ahora = Date.now();
            lecturas = lecturas.filter(function (l) { return ahora - l.t <= VENTANA_LECTURAS; });
            lecturas.push({ matricula: matricula, t: ahora });
            var veces = lecturas.filter(function (l) { return l.matricula === matricula; }).length;
            if (veces >= 2) {
                await registrar(matricula, gen);
                return;
            }

            await esperar(150);
        }
    }

    async function registrar(matricula, gen) {
        estado = 'enviando';
        generacion += 1; // el bucle viejo ya no hace falta

        var parking = selectParking ? selectParking.value : '';
        var marcado = document.querySelector('input[name="movimiento"]:checked');
        var movimiento = marcado ? marcado.value : 'ENTRADA';
        var esSalida = movimiento === 'SALIDA';

        mostrarEstado(
            'Matrícula ' + matricula + ' leída. Registrando ' + (esSalida ? 'la salida' : 'la entrada') + '…',
            'info'
        );
        panelEnviando(matricula);

        try {
            var cuerpo = new URLSearchParams();
            cuerpo.append('_csrf', csrf);
            cuerpo.append('id_parking', parking);
            cuerpo.append('matricula', matricula);
            cuerpo.append('movimiento', movimiento);

            var r = await fetch('/api/acceso.php', {
                method: 'POST',
                body: cuerpo.toString(),
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                    'Accept': 'application/json'
                }
            });
            var datos = await leerJson(r);

            estado = 'resultado';
            botonActivar.hidden = false;
            botonActivar.textContent = 'Nueva lectura';

            if (!datos) {
                mostrarEstado('No se ha podido registrar el movimiento.', 'error');
                panelError('El servidor ha devuelto una respuesta que no se entiende.');
                return;
            }

            var ok = datos.ok === true;
            mostrarResultado(datos, matricula, movimiento);
            mostrarEstado(
                ok
                    ? 'Matrícula ' + matricula + (esSalida ? ': salida registrada.' : ': acceso autorizado.')
                    : 'Matrícula ' + matricula + ': ' + (datos.mensaje || 'acceso denegado.'),
                ok ? 'ok' : 'error'
            );

            // En el móvil el resultado queda debajo de la cámara: se lleva a la
            // vista si no se ve entero.
            if (panel && panel.scrollIntoView) {
                var rect = panel.getBoundingClientRect();
                if (rect.top < 0 || rect.bottom > window.innerHeight) {
                    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                }
            }
        } catch (err) {
            estado = 'resultado';
            botonActivar.hidden = false;
            botonActivar.textContent = 'Nueva lectura';
            mostrarEstado('Error de red al registrar el movimiento.', 'error');
            panelError('No se ha podido conectar con la aplicación. Comprueba la red e inténtalo otra vez.');
        }
    }

    botonActivar.addEventListener('click', function () {
        if (stream) {
            empezarBuscando();
        } else {
            activarCamara();
        }
    });
    botonApagar.addEventListener('click', apagarCamara);
    botonCambiar.addEventListener('click', cambiarCamara);

    window.addEventListener('pagehide', apagarPistas);
})();
